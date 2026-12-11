"""十步加好友流程的执行器（截图定位 + 点击 + 粘贴）。"""

from __future__ import annotations

import json
import logging
import random
import re
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

from .config import (
    ACTION_CLICK_AND_MESSAGE,
    ACTION_CLICK_AND_REMARK,
    ACTION_CLICK_AND_TAGS,
    DEFAULT_RETRY_INTERVAL,
    DEFAULT_STEP_TIMEOUT,
    HIGH_CONFIDENCE,
    REMARK_FIELD_OFFSET,
    SCREENSHOT_DIR,
    STEPS,
    TAG_FIELD_OFFSET,
    TAG_SUGGESTION_MIN_GAP,
    Step,
)
from .geometry import Point, Rect
from .ocr import find_text_boxes
from .screen import Snapshot
from .storage import timestamped_directory
from .vision import Match
from .window import TopmostManager, WindowInfo, select_window

logger = logging.getLogger(__name__)

STATUS_CLICKED = "clicked"
STATUS_DRY_RUN = "dry_run"
STATUS_SKIPPED = "skipped"
STATUS_FAILED = "failed"

EVENT_FLOW_STARTED = "flow_started"
EVENT_STEP_STARTED = "step_started"
EVENT_STEP_FINISHED = "step_finished"
EVENT_FLOW_FINISHED = "flow_finished"
# 号码之间的等待倒计时（批量执行时才有）。
EVENT_INTERVAL = "interval_wait"

# 模板连续失败几次后启用固定位置兜底（每轮之间默认间隔 0.5s）。
FALLBACK_ATTEMPTS = 3


class FlowError(RuntimeError):
    """流程无法继续执行的错误。"""


class FlowCancelled(FlowError):
    """用户主动中断流程。"""


class StepError(FlowError):
    """某一步骤定位失败。"""

    def __init__(self, result: StepResult) -> None:
        super().__init__(result.message or f"第 {result.step.index} 步失败")
        self.result = result


class ScreenProvider(Protocol):
    def capture(self) -> Snapshot: ...


class Locator(Protocol):
    threshold: float

    def locate(self, snapshot: Snapshot, template: Path | str) -> Match | None: ...


class InputController(Protocol):
    def activate(self, hwnd: int) -> bool: ...

    def foreground(self) -> int: ...

    def click(self, point: Point) -> None: ...

    def paste(self, text: str) -> None: ...

    def press_escape(self) -> None: ...


class WindowProvider(Protocol):
    def list(self) -> list[WindowInfo]: ...

    def discover(self) -> list[WindowInfo]: ...

    def show_all(self, windows: Sequence[WindowInfo] | None = None) -> int: ...

    def restore_all(self) -> bool: ...


@dataclass(frozen=True, slots=True)
class RunOptions:
    """一次流程的可调参数。"""

    start_step: int = 1
    end_step: int = len(STEPS)
    dry_run: bool = False
    step_timeout: float = DEFAULT_STEP_TIMEOUT
    retry_interval: float = DEFAULT_RETRY_INTERVAL
    save_screenshots: bool = True
    activate_before_step: bool = True
    # 执行期间把微信窗口临时置顶，结束后恢复（原本已置顶的窗口保持置顶）。
    keep_wechat_topmost: bool = True
    # 自定义内容：留空表示不修改（申请信息则保留微信默认文案）。
    request_message: str = ""
    remark: str = ""
    tags: tuple[str, ...] = ()
    # 等待时间的倍率：0 表示不做任何等待（测试用），1 表示按步骤定义等待。
    settle_scale: float = 1.0
    # 号码之间的间隔（分钟）：max > min 时每个间隔在区间内随机取值，0 表示不等待。
    interval_min: int = 0
    interval_max: int = 0

    def selected_steps(self) -> tuple[Step, ...]:
        return tuple(step for step in STEPS if self.start_step <= step.index <= self.end_step)


def options_for_phone(options: RunOptions, index: int, skip_first_three: bool) -> RunOptions:
    """勾选「连续添加」后，所有号码（包括第一个）都从第 4 步开始。"""
    if skip_first_three:
        return replace(options, start_step=max(4, options.start_step))
    return options


@dataclass(frozen=True, slots=True)
class StepResult:
    step: Step
    status: str
    screenshot: Path | None
    match: Match | None
    elapsed: float
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status in (STATUS_CLICKED, STATUS_DRY_RUN)


@dataclass(frozen=True, slots=True)
class FlowResult:
    phone: str
    directory: Path | None
    steps: tuple[StepResult, ...]
    ok: bool
    started_at: datetime
    finished_at: datetime
    error: str = ""

    @property
    def duration(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

    @property
    def clicked(self) -> int:
        return sum(1 for result in self.steps if result.status == STATUS_CLICKED)

    def summary(self) -> str:
        head = "成功" if self.ok else f"失败（{self.error}）"
        return (
            f"{self.phone}：{head}，完成 {len(self.steps)}/{len(STEPS)} 步，"
            f"耗时 {self.duration:.1f}s，截图目录 {self.directory}"
        )


@dataclass(frozen=True, slots=True)
class FlowEvent:
    """流程过程中的事件，供 GUI 实时展示。"""

    kind: str
    phone: str
    step: Step | None = None
    result: StepResult | None = None
    message: str = ""


EventCallback = Callable[[FlowEvent], None]
TagLocator = Callable[[Snapshot, str], list[Rect]]

# 支持的自定义占位符（全角花括号同样可用）：
#   {phone} -> 当前号码；{date} -> 当前日期 YYMMDD，例如 261208。
PLACEHOLDER_HINTS = "{phone}（当前号码）、{date}（当前日期，如 261208）"


def render_custom_text(text: str, phone: str, moment: datetime | None = None) -> str:
    """替换自定义内容中的占位符。"""
    moment = moment or datetime.now()
    date_text = moment.strftime("%y%m%d")
    renderings = (
        ("{phone}", phone),
        ("｛phone｝", phone),
        ("{date}", date_text),
        ("｛date｝", date_text),
    )
    result = text or ""
    for placeholder, value in renderings:
        result = result.replace(placeholder, value)
    return result.strip()


def normalize_interval(min_minutes: int, max_minutes: int) -> tuple[int, int]:
    """规整间隔区间：负数归零，上下限写反时自动交换。"""
    low = max(0, int(min_minutes))
    high = max(0, int(max_minutes))
    return (low, high) if low <= high else (high, low)


def pick_interval_minutes(
    min_minutes: int,
    max_minutes: int,
    *,
    rng: random.Random | None = None,
) -> int:
    """按分钟取一个间隔值；min == max 时是固定间隔，区间内随机时每个间隔独立取值。"""
    low, high = normalize_interval(min_minutes, max_minutes)
    if high <= 0:
        return 0
    return max(0, (rng or random).randint(low, high))


def format_duration(seconds: float) -> str:
    """把秒数格式化成 ``分:秒``（超过 1 小时用 ``时:分:秒``）。"""
    total = max(0, int(round(seconds)))
    minutes, second = divmod(total, 60)
    if minutes >= 60:
        hour, minutes = divmod(minutes, 60)
        return f"{hour}:{minutes:02d}:{second:02d}"
    return f"{minutes}:{second:02d}"


def locate_tag_suggestions(snapshot: Snapshot, tag: str) -> list[Rect]:
    """用 OCR 找标签下拉建议，返回绝对坐标；找不到返回空列表。"""
    boxes = find_text_boxes(snapshot.image, tag)
    return [box.translated(snapshot.origin.x, snapshot.origin.y) for box in boxes]


class AutomationRunner:
    """按 README 的十步流程操作微信。"""

    def __init__(
        self,
        capturer: ScreenProvider,
        locator: Locator,
        controller: InputController,
        windows: WindowProvider,
        *,
        screenshot_root: Path = SCREENSHOT_DIR,
        on_event: EventCallback | None = None,
        topmost: TopmostManager | None = None,
        tag_locator: TagLocator | None = None,
    ) -> None:
        self._capturer = capturer
        self._locator = locator
        self._controller = controller
        self._windows = windows
        self._screenshot_root = screenshot_root
        self._on_event = on_event
        self._topmost = topmost or TopmostManager()
        self._tag_locator = tag_locator or locate_tag_suggestions
        self._cancel = threading.Event()

    @property
    def screenshot_root(self) -> Path:
        return self._screenshot_root

    def request_cancel(self) -> None:
        self._cancel.set()

    def reset_cancel(self) -> None:
        self._cancel.clear()

    def run(self, phone: str, options: RunOptions | None = None) -> FlowResult:
        options = options or RunOptions()
        started_at = datetime.now()
        steps_result: list[StepResult] = []
        directory: Path | None = None
        self._cancel.clear()

        try:
            phone = self._validate_phone(phone)
            windows = self._ensure_windows_visible(options)
            logger.info("检测到 %d 个微信窗口：%s", len(windows), "；".join(str(w) for w in windows))
            self._apply_topmost(windows, options)
            directory = self._prepare_directory(started_at, options.dry_run, options.save_screenshots)
            self._emit(FlowEvent(EVENT_FLOW_STARTED, phone, message=f"开始流程：{phone}"))
            selected = options.selected_steps()
            for step in selected:
                self._raise_if_cancelled()
                self._emit(FlowEvent(EVENT_STEP_STARTED, phone, step=step, message=step.name))
                try:
                    result = self._run_step(step, phone, directory, options)
                except StepError as error:
                    steps_result.append(error.result)
                    self._emit(
                        FlowEvent(
                            EVENT_STEP_FINISHED,
                            phone,
                            step=step,
                            result=error.result,
                            message=error.result.message,
                        )
                    )
                    raise
                steps_result.append(result)
                self._emit(FlowEvent(EVENT_STEP_FINISHED, phone, step=step, result=result, message=result.message))
            finished_at = datetime.now()
            result = FlowResult(
                phone=phone,
                directory=directory,
                steps=tuple(steps_result),
                ok=True,
                started_at=started_at,
                finished_at=finished_at,
            )
            self._write_manifest(result)
            self._emit(FlowEvent(EVENT_FLOW_FINISHED, phone, message=result.summary()))
            logger.info(result.summary())
            return result
        except StepError as error:
            finished_at = datetime.now()
            result = FlowResult(
                phone=phone,
                directory=directory,
                steps=tuple(steps_result),
                ok=False,
                started_at=started_at,
                finished_at=finished_at,
                error=error.result.message,
            )
            self._write_manifest(result)
            self._emit(FlowEvent(EVENT_FLOW_FINISHED, phone, message=result.summary()))
            logger.error(result.summary())
            return result
        except FlowCancelled:
            finished_at = datetime.now()
            result = FlowResult(
                phone=phone,
                directory=directory,
                steps=tuple(steps_result),
                ok=False,
                started_at=started_at,
                finished_at=finished_at,
                error="已取消",
            )
            self._write_manifest(result)
            self._emit(FlowEvent(EVENT_FLOW_FINISHED, phone, message=result.summary()))
            logger.warning(result.summary())
            return result
        except FlowError as error:
            finished_at = datetime.now()
            result = FlowResult(
                phone=phone,
                directory=directory,
                steps=tuple(steps_result),
                ok=False,
                started_at=started_at,
                finished_at=finished_at,
                error=str(error),
            )
            self._write_manifest(result)
            self._emit(FlowEvent(EVENT_FLOW_FINISHED, phone, message=result.summary()))
            logger.error(result.summary())
            return result
        except Exception as error:  # noqa: BLE001 - 转成结果，避免后台线程静默退出
            logger.exception("流程执行出现未预期异常")
            finished_at = datetime.now()
            result = FlowResult(
                phone=phone,
                directory=directory,
                steps=tuple(steps_result),
                ok=False,
                started_at=started_at,
                finished_at=finished_at,
                error=f"运行异常：{error}",
            )
            self._write_manifest(result)
            self._emit(FlowEvent(EVENT_FLOW_FINISHED, phone, message=result.summary()))
            logger.error(result.summary())
            return result
        finally:
            restored = self._topmost.restore()
            if restored:
                logger.info("流程结束，已恢复 %d 个微信窗口的层级", restored)

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------

    def _apply_topmost(self, windows: Sequence[WindowInfo], options: RunOptions) -> None:
        if not options.keep_wechat_topmost:
            return
        applied = self._topmost.ensure(windows)
        if applied:
            logger.info("已临时置顶 %d 个微信窗口，流程结束后自动恢复", applied)

    def _ensure_windows_visible(self, options: RunOptions) -> list[WindowInfo]:
        """微信最小化或隐藏到托盘时自动唤起；完全没有窗口则给出明确错误。"""
        windows = self._windows.discover()
        if not windows:
            raise FlowError("未检测到微信窗口，请先启动并登录微信")
        # 先记录基线再唤起，避免“显示窗口时被系统置顶”影响流程结束后的恢复。
        self._topmost.remember(windows)
        hidden = [window for window in windows if not window.usable]
        if hidden:
            restored = self._windows.restore_all()
            if restored:
                logger.info("微信窗口未显示（最小化/托盘），正在自动唤起…")
                for _ in range(12):
                    windows = self._windows.discover()
                    if any(window.usable for window in windows):
                        break
                    time.sleep(0.35 * options.settle_scale)
            windows = self._windows.discover()
        if not any(window.usable for window in windows):
            raise FlowError("微信窗口处于最小化/隐藏状态且无法自动唤起，请手动打开微信窗口后重试")
        return windows

    def _run_step(
        self,
        step: Step,
        phone: str,
        directory: Path | None,
        options: RunOptions,
    ) -> StepResult:
        started = time.monotonic()
        # 每一步都重新枚举窗口：第 3 步之后会出现独立的“添加朋友”窗口。
        windows = self._ensure_windows_visible(options)
        self._apply_topmost(windows, options)
        target = select_window(windows, step.window)
        if options.activate_before_step and step.activate and target is not None:
            self._controller.activate(target.hwnd)
            time.sleep(0.25 * options.settle_scale)

        deadline = started + options.step_timeout
        attempts = 0
        last_snapshot: Snapshot | None = None
        last_match: Match | None = None
        while True:
            self._raise_if_cancelled()
            snapshot = self._capturer.capture()
            match = self._locate_step(snapshot, step)
            attempts += 1
            if match is not None and match.score >= self._locator.threshold:
                screenshot = self._save_screenshot(directory, step.index, snapshot, options)
                if options.dry_run:
                    message = f"演练：已定位 {match.describe()}，未点击"
                    logger.info("第 %d 步 %s：%s", step.index, step.name, message)
                    return StepResult(
                        step=step,
                        status=STATUS_DRY_RUN,
                        screenshot=screenshot,
                        match=match,
                        elapsed=time.monotonic() - started,
                        message=message,
                    )
                logger.info("第 %d 步 %s：%s", step.index, step.name, match.describe())
                self._controller.click(match.center)
                if step.requires_phone:
                    time.sleep(0.35 * options.settle_scale)
                    self._controller.paste(phone)
                    logger.info("第 %d 步：已粘贴号码 %s", step.index, phone)
                else:
                    self._apply_custom_content(step, match, phone, options)
                time.sleep(step.settle * options.settle_scale)
                return StepResult(
                    step=step,
                    status=STATUS_CLICKED,
                    screenshot=screenshot,
                    match=match,
                    elapsed=time.monotonic() - started,
                    message=f"已点击 {match.center}（置信度 {match.score:.3f}）",
                )
            last_snapshot, last_match = snapshot, match
            if step.fallback_offset is not None and target is not None and attempts >= FALLBACK_ATTEMPTS:
                point = self._fallback_point(step, target, snapshot)
                if point is not None:
                    return self._fallback_click(step, directory, options, point, snapshot, last_match, started)
            if time.monotonic() >= deadline:
                break
            time.sleep(options.retry_interval)

        screenshot = (
            self._save_screenshot(directory, step.index, last_snapshot, options) if last_snapshot else None
        )
        if last_match is not None:
            best = f"最高置信度 {last_match.score:.3f}（缩放 {last_match.scale:.2f}，位置 {last_match.rect}）"
        else:
            best = "未产生候选"
        message = (
            f"第 {step.index} 步 {step.name} 失败：{options.step_timeout:.0f}s 内未找到 {step.template}"
            f"（{best}，共尝试 {attempts} 次）"
        )
        logger.error(message)
        raise StepError(
            StepResult(
                step=step,
                status=STATUS_FAILED,
                screenshot=screenshot,
                match=last_match,
                elapsed=time.monotonic() - started,
                message=message,
            )
        )

    def _locate_step(self, snapshot: Snapshot, step: Step) -> Match | None:
        """优先匹配主模板；主模板不够高或失败时再尝试备用外观。

        备用外观用于同一控件的不同状态（如「消息」图标有无红点、搜索框是否聚焦）。
        主模板达到高置信度时直接采用，避免多花一次匹配时间。
        """
        best = self._locator.locate(snapshot, step.template)
        if best is not None and best.score >= HIGH_CONFIDENCE:
            return best
        for name in step.alternates:
            match = self._locator.locate(snapshot, name)
            if match is not None and (best is None or match.score > best.score):
                best = match
                if best.score >= HIGH_CONFIDENCE:
                    break
        return best

    @staticmethod
    def _fallback_point(step: Step, target: WindowInfo, snapshot: Snapshot) -> Point | None:
        """把步骤的固定偏移换算成屏幕坐标；窗口太小时返回 None。"""
        if step.fallback_offset is None:
            return None
        scale = snapshot.metrics.scale or 1.0
        offset_x, offset_y = step.fallback_offset
        point = Point(
            target.rect.left + round(offset_x * scale),
            target.rect.top + round(offset_y * scale),
        )
        return point if target.rect.contains(point) else None

    def _fallback_click(
        self,
        step: Step,
        directory: Path | None,
        options: RunOptions,
        point: Point,
        snapshot: Snapshot,
        last_match: Match | None,
        started: float,
    ) -> StepResult:
        """模板匹配不到时改用固定位置点击（仅用于样式会变化的固定图标）。"""
        screenshot = self._save_screenshot(directory, step.index, snapshot, options)
        score_text = f"{last_match.score:.3f}" if last_match is not None else "无候选"
        if options.dry_run:
            message = f"演练：模板未命中（最高 {score_text}），将使用固定位置 {point} 点击"
            logger.warning("第 %d 步 %s：%s", step.index, step.name, message)
            return StepResult(
                step=step,
                status=STATUS_DRY_RUN,
                screenshot=screenshot,
                match=last_match,
                elapsed=time.monotonic() - started,
                message=message,
            )
        logger.warning(
            "第 %d 步 %s：模板未命中（最高 %s），改用固定位置 %s 点击",
            step.index,
            step.name,
            score_text,
            point,
        )
        self._controller.click(point)
        time.sleep(step.settle * options.settle_scale)
        message = f"已点击固定位置 {point}（模板未命中，最高置信度 {score_text}）"
        return StepResult(
            step=step,
            status=STATUS_CLICKED,
            screenshot=screenshot,
            match=last_match,
            elapsed=time.monotonic() - started,
            message=message,
        )

    def _apply_custom_content(
        self,
        step: Step,
        match: Match,
        phone: str,
        options: RunOptions,
    ) -> None:
        if step.action == ACTION_CLICK_AND_MESSAGE:
            message = self._render(options.request_message, phone)
            if message:
                time.sleep(0.2 * options.settle_scale)
                self._controller.paste(message)
                logger.info("第 %d 步：已填写好友申请信息 %r", step.index, message)
        elif step.action == ACTION_CLICK_AND_REMARK:
            remark = self._render(options.remark, phone)
            if remark:
                self._fill_remark(match, remark, options)
        elif step.action == ACTION_CLICK_AND_TAGS and options.tags:
            self._fill_tags(match, options.tags, phone, options)

    def _fill_remark(self, match: Match, remark: str, options: RunOptions) -> None:
        # “备注”模板只覆盖标签文字，实际输入框在标签下方一行。
        scale = match.scale or 1.0
        field = Point(match.center.x, match.rect.bottom + round(REMARK_FIELD_OFFSET * scale))
        self._controller.click(field)
        time.sleep(0.25 * options.settle_scale)
        self._controller.paste(remark)
        logger.info("第 8 步：已填写备注 %r", remark)

    def _fill_tags(
        self,
        match: Match,
        tags: Sequence[str],
        phone: str,
        options: RunOptions,
    ) -> None:
        scale = match.scale or 1.0
        input_point = Point(match.center.x, match.rect.bottom + round(TAG_FIELD_OFFSET * scale))
        for raw_tag in tags:
            tag = self._render(raw_tag, phone)
            if not tag:
                continue
            self._controller.click(input_point)
            time.sleep(0.25 * options.settle_scale)
            self._controller.paste(tag)
            time.sleep(0.6 * options.settle_scale)
            # 输入后微信会弹出「搜索/创建标签」下拉；用 OCR 确认建议位置，避免误点权限选项。
            snapshot = self._capturer.capture()
            min_top = input_point.y + round(TAG_SUGGESTION_MIN_GAP * scale)
            candidates = [box for box in self._tag_locator(snapshot, tag) if box.top >= min_top]
            if candidates:
                target = min(candidates, key=lambda box: box.top)
                self._controller.click(target.center)
                time.sleep(0.4 * options.settle_scale)
                logger.info("第 9 步：已添加标签 %r", tag)
            else:
                logger.warning("第 9 步：未找到标签 %r 的下拉建议，已跳过", tag)
            self._controller.press_escape()
            time.sleep(0.3 * options.settle_scale)

    @staticmethod
    def _render(text: str, phone: str) -> str:
        return render_custom_text(text, phone)

    def _save_screenshot(
        self,
        directory: Path | None,
        index: int,
        snapshot: Snapshot,
        options: RunOptions,
    ) -> Path | None:
        if directory is None or not options.save_screenshots:
            return None
        path = directory / f"{index}.png"
        snapshot.save(path)
        return path

    def _prepare_directory(self, started_at: datetime, dry_run: bool, enabled: bool) -> Path | None:
        if not enabled:
            return None
        directory = timestamped_directory(
            self._screenshot_root,
            started_at,
            suffix="_dryrun" if dry_run else "",
        )
        logger.info("本次流程截图目录：%s", directory)
        return directory

    def _write_manifest(self, result: FlowResult) -> None:
        if result.directory is None:
            return
        manifest = {
            "phone": result.phone,
            "ok": result.ok,
            "error": result.error,
            "started_at": result.started_at.isoformat(timespec="seconds"),
            "finished_at": result.finished_at.isoformat(timespec="seconds"),
            "duration_seconds": round(result.duration, 2),
            "steps": [
                {
                    "index": item.step.index,
                    "name": item.step.name,
                    "template": item.step.template,
                    "status": item.status,
                    "screenshot": item.screenshot.name if item.screenshot else None,
                    "score": round(item.match.score, 4) if item.match else None,
                    "scale": item.match.scale if item.match else None,
                    "rect": (
                        {
                            "x": item.match.rect.x,
                            "y": item.match.rect.y,
                            "width": item.match.rect.width,
                            "height": item.match.rect.height,
                        }
                        if item.match
                        else None
                    ),
                    "clicked_at": (
                        {"x": item.match.center.x, "y": item.match.center.y}
                        if item.match and item.status == STATUS_CLICKED
                        else None
                    ),
                    "elapsed_seconds": round(item.elapsed, 2),
                    "message": item.message,
                }
                for item in result.steps
            ],
        }
        path = result.directory / "flow.json"
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    def _emit(self, event: FlowEvent) -> None:
        if self._on_event is not None:
            try:
                self._on_event(event)
            except Exception:  # pragma: no cover - 回调异常不应打断流程
                logger.exception("流程事件回调异常")

    def _raise_if_cancelled(self) -> None:
        if self._cancel.is_set():
            raise FlowCancelled("用户已取消流程")

    @staticmethod
    def _validate_phone(phone: str) -> str:
        value = re.sub(r"[\s\-]", "", phone or "")
        if not value.isdigit() or not (5 <= len(value) <= 20):
            raise FlowError(f"号码格式不正确：{phone!r}")
        return value
