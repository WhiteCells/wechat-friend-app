"""后台线程：OCR 识别、环境自检、流程执行。"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .. import win32
from ..config import PREVIEW_PATH
from ..flow import (
    EVENT_INTERVAL,
    AutomationRunner,
    FlowEvent,
    FlowResult,
    RunOptions,
    format_duration,
    options_for_phone,
    pick_interval_minutes,
)
from ..input_control import WindowsInput
from ..ocr_batch import DEFAULT_MAX_WORKERS, ImageOutcome, recognize_images
from ..screen import ScreenCapturer, read_metrics
from ..vision import TemplateMatcher, draw_matches, locate_all
from ..window import WindowService

logger = logging.getLogger(__name__)


class EnvironmentWorker(QThread):
    """后台读取显示器信息与微信窗口，避免 UI Automation 卡住界面。"""

    loaded = Signal(object, object)  # ScreenMetrics, list[WindowInfo]
    failed = Signal(str)

    def run(self) -> None:  # pragma: no cover - 依赖真实桌面
        try:
            metrics = read_metrics()
            windows = WindowService().discover()
        except Exception as error:  # noqa: BLE001
            logger.exception("读取环境信息失败")
            self.failed.emit(f"读取环境信息失败：{error}")
            return
        self.loaded.emit(metrics, windows)


class TopmostWorker(QThread):
    """后台切换微信窗口置顶状态（必要时先通过托盘恢复窗口）。"""

    done = Signal(bool, object, str)  # ok, list[WindowInfo], message

    def run(self) -> None:  # pragma: no cover - 依赖真实桌面
        try:
            service = WindowService()
            windows = service.discover()
            if not windows:
                self.done.emit(False, [], "未检测到微信窗口，请先启动并登录微信")
                return
            if not any(window.usable for window in windows):
                if service.restore_all():
                    for _ in range(16):
                        time.sleep(0.3)
                        windows = service.discover()
                        if any(window.usable for window in windows):
                            break
                windows = service.discover()
            usable = [window for window in windows if window.usable]
            if not usable:
                self.done.emit(False, windows, "微信窗口无法显示，请手动打开微信窗口后重试")
                return
            target_state = not all(win32.is_topmost(window.hwnd) for window in usable)
            changed = sum(1 for window in usable if win32.set_topmost(window.hwnd, target_state))
            refreshed = service.discover()
            action = "置顶" if target_state else "取消置顶"
            self.done.emit(True, refreshed, f"已{action} {changed} 个微信窗口")
        except Exception as error:  # noqa: BLE001
            logger.exception("切换微信置顶失败")
            self.done.emit(False, [], f"切换微信置顶失败：{error}")


class OcrBatchWorker(QThread):
    """在后台并行识别多张图片的手机号，并把每张图归档到 upload 目录。

    引擎只读共享（见 :func:`wechat_friend.ocr.get_engine`），所以多张图
    "同时上传、同时识别"；每张完成就发一次 ``result_ready``，界面逐张刷新。
    """

    image_started = Signal(str)
    result_ready = Signal(object)  # ImageOutcome
    all_finished = Signal(list)  # list[ImageOutcome]
    failed = Signal(str)

    def __init__(
        self,
        paths: list[Path],
        parent=None,
        *,
        archive: bool = True,
        max_workers: int = DEFAULT_MAX_WORKERS,
    ) -> None:
        super().__init__(parent)
        self._paths = [Path(path) for path in paths]
        self._archive = archive
        self._max_workers = max_workers
        self.outcomes: list[ImageOutcome] = []

    def run(self) -> None:  # pragma: no cover - 依赖 OCR 模型
        try:
            self.outcomes = recognize_images(
                self._paths,
                archive=self._archive,
                max_workers=self._max_workers,
                on_start=lambda path: self.image_started.emit(str(path)),
                on_result=self.result_ready.emit,
            )
        except Exception as error:  # noqa: BLE001 - 保证界面不会卡在“识别中”
            logger.exception("批量识别线程异常")
            self.failed.emit(f"批量识别异常：{error}")
            self.all_finished.emit([])
            return
        self.all_finished.emit(self.outcomes)


class TemplateCheckWorker(QThread):
    """截屏并检查所有模板的匹配情况，保存 preview.png。"""

    checked = Signal(object, object)  # Snapshot, dict[str, Match | None]
    failed = Signal(str)

    def run(self) -> None:  # pragma: no cover - 依赖真实屏幕
        try:
            capturer = ScreenCapturer()
            snapshot = capturer.capture()
            matcher = TemplateMatcher()
            matches = locate_all(matcher, snapshot)
            draw_matches(snapshot, matches, PREVIEW_PATH)
        except Exception as error:  # noqa: BLE001
            logger.exception("模板自检失败")
            self.failed.emit(f"定位测试失败：{error}")
            return
        self.checked.emit(snapshot, matches)


class FlowWorker(QThread):
    """按号码列表依次执行十步流程。"""

    event = Signal(object)  # FlowEvent
    completed = Signal(str)

    def __init__(
        self,
        phones: list[str],
        options: RunOptions,
        *,
        skip_first_three: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._phones = list(phones)
        self._options = options
        self._skip_first_three = skip_first_three
        self._cancelled = False
        self._runner: AutomationRunner | None = None

    def run(self) -> None:  # pragma: no cover - 依赖真实微信
        runner = AutomationRunner(
            capturer=ScreenCapturer(),
            locator=TemplateMatcher(),
            controller=WindowsInput(),
            windows=WindowService(),
            on_event=self._on_event,
        )
        self._runner = runner
        summaries: list[str] = []
        try:
            for index, phone in enumerate(self._phones):
                if self._cancelled:
                    break
                if index > 0:
                    self._wait_between(phone)
                    if self._cancelled:
                        break
                options = options_for_phone(self._options, index, self._skip_first_three)
                result: FlowResult = runner.run(phone, options)
                summaries.append(result.summary())
        except Exception as error:  # noqa: BLE001 - 保证界面不会卡在“执行中”
            logger.exception("流程线程异常")
            summaries.append(f"执行异常：{error}")
        finally:
            runner.reset_cancel()
        if not summaries:
            self.completed.emit("已取消，未执行任何流程")
        else:
            self.completed.emit("\n".join(summaries))

    def _wait_between(self, next_phone: str) -> None:
        """两个号码之间按设置的分钟数等待，期间每秒回报一次剩余时间。"""
        minutes = pick_interval_minutes(self._options.interval_min, self._options.interval_max)
        if minutes <= 0:
            return
        logger.info("等待 %d 分钟后继续下一个号码：%s", minutes, next_phone)
        deadline = time.monotonic() + minutes * 60
        last_text = ""
        while not self._cancelled:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            text = f"等待中 · 下一个号码还有 {format_duration(remaining)}"
            if text != last_text:
                self.event.emit(FlowEvent(EVENT_INTERVAL, next_phone, message=text))
                last_text = text
            time.sleep(min(0.25, max(0.05, remaining)))
        if not self._cancelled:
            self.event.emit(FlowEvent(EVENT_INTERVAL, next_phone, message="间隔结束，继续下一个号码"))

    def _on_event(self, event: FlowEvent) -> None:
        self.event.emit(event)

    def cancel(self) -> None:
        self._cancelled = True
        runner = self._runner
        if runner is not None:
            runner.request_cancel()
