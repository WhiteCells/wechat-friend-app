"""十步流程执行器的集成测试（假的屏幕与输入）。"""

from __future__ import annotations

import json
import random
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np

from wechat_friend.flow import (
    EVENT_FLOW_FINISHED,
    EVENT_FLOW_STARTED,
    EVENT_STEP_FINISHED,
    AutomationRunner,
    RunOptions,
    format_duration,
    normalize_interval,
    options_for_phone,
    pick_interval_minutes,
    render_custom_text,
)
from wechat_friend.geometry import Point, Rect
from wechat_friend.screen import ScreenMetrics, Snapshot
from wechat_friend.vision import Match
from wechat_friend.window import WindowInfo

PHONE = "13800138000"
WINDOW = WindowInfo(
    hwnd=0x1234,
    title="微信",
    class_name="Qt51514QWindowIcon",
    rect=Rect(0, 0, 300, 200),
    process_name="weixin.exe",
)
METRICS = ScreenMetrics(primary_width=1920, primary_height=1080, virtual_rect=Rect(0, 0, 1920, 1080), dpi=96)


class FakeScreen:
    """当前界面只认一个模板；点击后切换到序列中的下一个。"""

    def __init__(self, sequence: list[str]) -> None:
        self.sequence = sequence
        self.state = 0

    @property
    def current(self) -> str:
        return self.sequence[min(self.state, len(self.sequence) - 1)]

    def capture(self) -> Snapshot:
        return Snapshot(
            image=np.zeros((200, 300, 3), dtype=np.uint8),
            origin=Point(0, 0),
            regions=(Rect(0, 0, 300, 200),),
            windows=(WINDOW,),
            metrics=METRICS,
        )

    def advance(self) -> None:
        self.state = min(self.state + 1, len(self.sequence) - 1)


class FakeLocator:
    threshold = 0.8

    def __init__(self, screen: FakeScreen | None = None, always: bool = False) -> None:
        self._screen = screen
        self._always = always

    def locate(self, snapshot: Snapshot, template: Path | str) -> Match | None:
        name = Path(template).name
        matched = self._always or (self._screen is not None and name == self._screen.current)
        return Match(template=name, score=1.0 if matched else 0.3, scale=1.0, rect=Rect(10, 10, 20, 20))


class FakeInput:
    def __init__(self, screen: FakeScreen | None = None) -> None:
        self._screen = screen
        self.activations: list[int] = []
        self.clicks: list[Point] = []
        self.pastes: list[str] = []
        self.escapes = 0

    def activate(self, hwnd: int) -> bool:
        self.activations.append(hwnd)
        return True

    def foreground(self) -> int:
        return WINDOW.hwnd

    def click(self, point: Point) -> None:
        self.clicks.append(point)
        if self._screen is not None:
            self._screen.advance()

    def paste(self, text: str) -> None:
        self.pastes.append(text)

    def press_escape(self) -> None:
        self.escapes += 1


class FakeWindows:
    def __init__(self, windows: list[WindowInfo] | None = None) -> None:
        self.windows = list(windows) if windows is not None else [WINDOW]

    def list(self) -> list[WindowInfo]:
        return [window for window in self.windows if window.visible]

    def discover(self) -> list[WindowInfo]:
        return list(self.windows)

    def show_all(self, windows: list[WindowInfo] | None = None) -> int:
        return 0

    def restore_all(self) -> bool:
        return True


class RecordingTopmost:
    def __init__(self) -> None:
        self.ensure_calls: list[list[int]] = []
        self.remember_calls: list[list[int]] = []
        self.restore_calls = 0

    def remember(self, windows) -> None:
        self.remember_calls.append([window.hwnd for window in windows])

    def ensure(self, windows) -> int:
        self.ensure_calls.append([window.hwnd for window in windows])
        return 0

    def restore(self) -> int:
        self.restore_calls += 1
        return 0


def make_runner(
    tmp_path: Path,
    *,
    screen: FakeScreen | None = None,
    locator: FakeLocator | None = None,
) -> tuple[AutomationRunner, list, FakeInput]:
    events: list = []
    controller = FakeInput(screen)
    runner = AutomationRunner(
        capturer=screen,
        locator=locator or FakeLocator(screen),
        controller=controller,
        windows=FakeWindows(),
        screenshot_root=tmp_path,
        on_event=events.append,
    )
    return runner, events, controller


def test_three_step_flow(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png", "2.png", "3.png"])
    runner, events, controller = make_runner(tmp_path, screen=screen)
    result = runner.run(PHONE, RunOptions(end_step=3, settle_scale=0.0))

    assert result.ok, result.error
    assert result.clicked == 3
    assert len(result.steps) == 3
    assert controller.clicks == [Point(20, 20)] * 3
    assert result.directory is not None
    for index in (1, 2, 3):
        assert (result.directory / f"{index}.png").is_file()
    manifest = json.loads((result.directory / "flow.json").read_text(encoding="utf-8"))
    assert manifest["ok"] is True
    assert manifest["phone"] == PHONE
    assert len(manifest["steps"]) == 3
    assert manifest["steps"][0]["clicked_at"] == {"x": 20, "y": 20}
    assert events[0].kind == EVENT_FLOW_STARTED
    assert [event.kind for event in events].count(EVENT_STEP_FINISHED) == 3
    assert events[-1].kind == EVENT_FLOW_FINISHED


def test_step_four_pastes_phone(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png", "2.png", "3.png", "4.png"])
    runner, _, controller = make_runner(tmp_path, screen=screen)
    result = runner.run(PHONE, RunOptions(end_step=4, settle_scale=0.0))

    assert result.ok, result.error
    assert controller.pastes == [PHONE]


def test_custom_message_remark_and_tags(tmp_path: Path) -> None:
    sequence = [f"{index}.png" for index in range(1, 10)]
    screen = FakeScreen(sequence)

    def fake_tag_locator(snapshot, tag: str) -> list[Rect]:
        # 模拟下拉建议出现在输入框下方
        return [Rect(120, 220, 60, 20)]

    controller = FakeInput(screen)
    runner = AutomationRunner(
        capturer=screen,
        locator=FakeLocator(screen),
        controller=controller,
        windows=FakeWindows(),
        screenshot_root=tmp_path,
        topmost=RecordingTopmost(),
        tag_locator=fake_tag_locator,
    )
    options = RunOptions(
        end_step=9,
        settle_scale=0.0,
        request_message="你好，我是{phone}",
        remark="客户-{phone}",
        tags=("重点客户", "待跟进"),
    )
    result = runner.run(PHONE, options)

    assert result.ok, result.error
    assert controller.pastes == [PHONE, "你好，我是13800138000", "客户-13800138000", "重点客户", "待跟进"]
    # 备注/标签输入额外点击：1 次备注框 + 每个标签 1 次输入框 + 1 次下拉建议
    assert Point(20, 48) in controller.clicks
    assert Point(150, 230) in controller.clicks
    assert controller.escapes == 2


def test_custom_content_empty_skips_inputs(tmp_path: Path) -> None:
    sequence = [f"{index}.png" for index in range(1, 10)]
    screen = FakeScreen(sequence)
    runner, _, controller = make_runner(tmp_path, screen=screen)
    result = runner.run(PHONE, RunOptions(end_step=9, settle_scale=0.0))

    assert result.ok, result.error
    assert controller.pastes == [PHONE]  # 第 4 步仍会粘贴号码，但没有自定义内容
    assert controller.escapes == 0


def test_custom_message_renders_date_placeholder(tmp_path: Path, monkeypatch) -> None:
    class FixedDateTime:
        @classmethod
        def now(cls) -> datetime:
            return datetime(2026, 12, 8, 9, 30)

    import wechat_friend.flow as flow_module

    monkeypatch.setattr(flow_module, "datetime", FixedDateTime)
    screen = FakeScreen([f"{index}.png" for index in range(1, 8)])
    runner, _, controller = make_runner(tmp_path, screen=screen)
    result = runner.run(
        PHONE,
        RunOptions(end_step=7, settle_scale=0.0, request_message="加入日期{date}"),
    )

    assert result.ok, result.error
    assert controller.pastes == [PHONE, "加入日期261208"]


def test_render_custom_text_placeholders() -> None:
    moment = datetime(2026, 12, 8, 9, 30, 15)
    assert render_custom_text("客户{date}：{phone}", PHONE, moment) == f"客户261208：{PHONE}"
    assert render_custom_text("｛date｝-｛phone｝", PHONE, moment) == f"261208-{PHONE}"
    assert render_custom_text("  无占位符  ", PHONE, moment) == "无占位符"
    assert render_custom_text("", PHONE, moment) == ""
    assert render_custom_text("{other}", PHONE, moment) == "{other}"


def test_render_custom_text_is_strict() -> None:
    moment = datetime(2026, 12, 8, 9, 30, 15)
    assert render_custom_text("{DATE}", PHONE, moment) == "{DATE}"
    assert render_custom_text("{data}", PHONE, moment) == "{data}"
    assert render_custom_text("{ date }", PHONE, moment) == "{ date }"
    assert render_custom_text("汇总{date}：{date}", PHONE, moment) == "汇总261208：261208"


def test_missing_template_reports_failure(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png", "9.png"])
    runner, _, _ = make_runner(tmp_path, screen=screen)
    result = runner.run(
        PHONE,
        RunOptions(end_step=3, settle_scale=0.0, step_timeout=0.0, retry_interval=0.0),
    )

    assert not result.ok
    assert "第 2 步" in result.error
    assert len(result.steps) == 2
    assert result.steps[-1].status == "failed"
    assert result.directory is not None
    assert (result.directory / "2.png").is_file()
    manifest = json.loads((result.directory / "flow.json").read_text(encoding="utf-8"))
    assert manifest["ok"] is False
    assert manifest["steps"][-1]["status"] == "failed"


def test_dry_run_never_clicks(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png"])
    runner, _, controller = make_runner(tmp_path, screen=screen, locator=FakeLocator(always=True))
    result = runner.run(PHONE, RunOptions(end_step=3, dry_run=True, settle_scale=0.0))

    assert result.ok, result.error
    assert controller.clicks == []
    assert [item.status for item in result.steps] == ["dry_run"] * 3
    assert result.directory is not None
    assert result.directory.name.endswith("_dryrun")


def test_invalid_phone_returns_error(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png"])
    runner, _, _ = make_runner(tmp_path, screen=screen)
    result = runner.run("not-a-phone")

    assert not result.ok
    assert "号码格式" in result.error
    assert result.directory is None


def test_directories_are_unique(tmp_path: Path, monkeypatch) -> None:
    class FixedDateTime:
        @classmethod
        def now(cls) -> datetime:
            return datetime(2026, 12, 8, 9, 36, 10)

    import wechat_friend.flow as flow_module

    monkeypatch.setattr(flow_module, "datetime", FixedDateTime)
    screen = FakeScreen(["1.png"])
    runner, _, _ = make_runner(tmp_path, screen=screen)
    first = runner.run(PHONE, RunOptions(end_step=1, settle_scale=0.0))
    second = runner.run(PHONE, RunOptions(end_step=1, settle_scale=0.0))

    assert first.directory is not None and second.directory is not None
    assert first.directory.name == "2026_12_08_09_36_10"
    assert second.directory.name == "2026_12_08_09_36_10_2"


def test_runner_respects_start_step(tmp_path: Path) -> None:
    screen = FakeScreen(["4.png", "5.png"])
    runner, _, _ = make_runner(tmp_path, screen=screen)
    result = runner.run(PHONE, RunOptions(start_step=4, end_step=5, settle_scale=0.0))

    assert result.ok, result.error
    assert [item.step.index for item in result.steps] == [4, 5]


def test_topmost_applied_per_step_and_restored(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png", "2.png"])
    topmost = RecordingTopmost()
    runner = AutomationRunner(
        capturer=screen,
        locator=FakeLocator(screen),
        controller=FakeInput(screen),
        windows=FakeWindows(),
        screenshot_root=tmp_path,
        topmost=topmost,
    )
    result = runner.run(PHONE, RunOptions(end_step=2, settle_scale=0.0))

    assert result.ok, result.error
    # 流程开始 + 每一步都会确保新增窗口（例如“添加朋友”弹窗）也被置顶。
    assert len(topmost.ensure_calls) == 3
    assert topmost.remember_calls  # 置顶前先记录基线
    assert topmost.restore_calls == 1


def test_topmost_can_be_disabled(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png"])
    topmost = RecordingTopmost()
    runner = AutomationRunner(
        capturer=screen,
        locator=FakeLocator(screen),
        controller=FakeInput(screen),
        windows=FakeWindows(),
        screenshot_root=tmp_path,
        topmost=topmost,
    )
    result = runner.run(PHONE, RunOptions(end_step=1, settle_scale=0.0, keep_wechat_topmost=False))

    assert result.ok, result.error
    assert topmost.ensure_calls == []
    assert topmost.restore_calls == 1


def test_no_wechat_window(tmp_path: Path) -> None:
    class EmptyWindows:
        def list(self) -> list[WindowInfo]:
            return []

        def discover(self) -> list[WindowInfo]:
            return []

        def show_all(self, windows: list[WindowInfo] | None = None) -> int:
            return 0

        def restore_all(self) -> bool:
            return False

    runner = AutomationRunner(
        capturer=FakeScreen(["1.png"]),
        locator=FakeLocator(always=True),
        controller=FakeInput(),
        windows=EmptyWindows(),
        screenshot_root=tmp_path,
    )
    result = runner.run(PHONE)

    assert not result.ok
    assert "未检测到微信窗口" in result.error
    assert result.directory is None


def test_hidden_wechat_window_is_restored(tmp_path: Path) -> None:
    class HiddenWindows(FakeWindows):
        def __init__(self) -> None:
            super().__init__([replace(WINDOW, visible=False)])
            self.show_calls = 0

        def show_all(self, windows: list[WindowInfo] | None = None) -> int:
            self.show_calls += 1
            return 0

        def restore_all(self) -> bool:
            self.show_calls += 1
            self.windows = [replace(WINDOW, visible=True)]
            return True

    screen = FakeScreen(["1.png"])
    windows = HiddenWindows()
    runner = AutomationRunner(
        capturer=screen,
        locator=FakeLocator(screen),
        controller=FakeInput(screen),
        windows=windows,
        screenshot_root=tmp_path,
        topmost=RecordingTopmost(),
    )
    result = runner.run(PHONE, RunOptions(end_step=1, settle_scale=0.0))

    assert result.ok, result.error
    assert windows.show_calls == 1


def test_cancel_stops_flow(tmp_path: Path) -> None:
    screen = FakeScreen(["1.png", "2.png"])
    runner, _, controller = make_runner(tmp_path, screen=screen)

    def on_event(event) -> None:
        if event.kind == EVENT_FLOW_STARTED:
            runner.request_cancel()

    runner._on_event = on_event  # 模拟流程刚开始用户点击“停止”
    result = runner.run(PHONE, RunOptions(end_step=2, settle_scale=0.0))

    assert not result.ok
    assert result.error == "已取消"
    assert controller.clicks == []
    assert result.steps == ()


# ---------------------------------------------------------------------------
# 号码之间的间隔（分钟，支持随机区间）
# ---------------------------------------------------------------------------


def test_normalize_interval_swaps_and_clamps() -> None:
    assert normalize_interval(1, 3) == (1, 3)
    assert normalize_interval(5, 2) == (2, 5)
    assert normalize_interval(-1, 4) == (0, 4)
    assert normalize_interval(0, 0) == (0, 0)


def test_fixed_interval_returns_same_minutes() -> None:
    assert pick_interval_minutes(7, 7) == 7
    assert pick_interval_minutes(0, 0) == 0
    assert 0 <= pick_interval_minutes(3, 0) <= 3  # 上下限写反时自动交换


def test_random_interval_stays_in_range() -> None:
    rng = random.Random(2026)
    values = {pick_interval_minutes(2, 5, rng=rng) for _ in range(60)}

    assert values <= {2, 3, 4, 5}
    assert len(values) >= 3, f"随机区间应能取到多个值：{sorted(values)}"


def test_format_duration() -> None:
    assert format_duration(0) == "0:00"
    assert format_duration(65) == "1:05"
    assert format_duration(3599) == "59:59"
    assert format_duration(3661) == "1:01:01"


def test_run_options_interval_defaults_to_disabled() -> None:
    options = RunOptions()
    assert (options.interval_min, options.interval_max) == (0, 0)

    replaced = replace(options, start_step=4)
    assert (replaced.interval_min, replaced.interval_max) == (0, 0)


def test_skip_first_three_applies_to_first_phone_too() -> None:
    options = RunOptions(start_step=1)

    assert options_for_phone(options, 0, True).start_step == 4
    assert options_for_phone(options, 2, True).start_step == 4
    assert options_for_phone(options, 0, False).start_step == 1
    assert options_for_phone(RunOptions(start_step=6), 0, True).start_step == 6


def test_step1_falls_back_to_fixed_nav_position(tmp_path: Path) -> None:
    """微信窄窗口/新版本换掉「消息」图标时，第 1 步用固定导航位置兜底。"""
    screen = FakeScreen(["1.png"])
    runner, events, controller = make_runner(tmp_path, screen=screen, locator=FakeLocator(None))

    result = runner.run(
        PHONE,
        RunOptions(start_step=1, end_step=1, settle_scale=0.0, retry_interval=0.0),
    )

    assert result.ok, result.error
    assert result.steps[0].status == "clicked"
    assert controller.clicks == [Point(31, 112)]
    assert "固定位置" in result.steps[0].message
    assert result.steps[0].match is not None and result.steps[0].match.score < 0.85


def test_step1_prefers_red_dot_alternate(tmp_path: Path) -> None:
    """有未读红点时 1.png 只是近似匹配，应改用 1_1.png 的红点外观。"""

    class RedDotLocator:
        threshold = 0.85

        def locate(self, snapshot: Snapshot, template: Path | str) -> Match:
            name = Path(template).name
            score = 1.0 if name == "1_1.png" else 0.9
            return Match(template=name, score=score, scale=1.0, rect=Rect(10, 10, 20, 20))

    screen = FakeScreen(["1.png"])
    controller = FakeInput(screen)
    runner = AutomationRunner(
        capturer=screen,
        locator=RedDotLocator(),
        controller=controller,
        windows=FakeWindows(),
        screenshot_root=tmp_path,
    )

    result = runner.run(
        PHONE,
        RunOptions(start_step=1, end_step=1, settle_scale=0.0, retry_interval=0.0),
    )

    assert result.ok, result.error
    assert result.steps[0].match is not None
    assert result.steps[0].match.template == "1_1.png"
    assert controller.clicks == [Point(20, 20)]


def test_step1_uses_inactive_alternate(tmp_path: Path) -> None:
    """当前不在「消息」标签时图标是灰色的，应改用 1_2.png。"""

    class InactiveLocator:
        threshold = 0.85

        def locate(self, snapshot: Snapshot, template: Path | str) -> Match:
            name = Path(template).name
            score = 1.0 if name == "1_2.png" else 0.5
            return Match(template=name, score=score, scale=1.0, rect=Rect(10, 10, 20, 20))

    screen = FakeScreen(["1.png"])
    controller = FakeInput(screen)
    runner = AutomationRunner(
        capturer=screen,
        locator=InactiveLocator(),
        controller=controller,
        windows=FakeWindows(),
        screenshot_root=tmp_path,
    )

    result = runner.run(
        PHONE,
        RunOptions(start_step=1, end_step=1, settle_scale=0.0, retry_interval=0.0),
    )

    assert result.ok, result.error
    assert result.steps[0].match is not None
    assert result.steps[0].match.template == "1_2.png"
    assert controller.clicks == [Point(20, 20)]


def test_step4_uses_focused_input_alternate(tmp_path: Path) -> None:
    """连续添加时搜索框保持聚焦，主模板不匹配时应改用 4_2.png。"""

    class FocusedLocator:
        threshold = 0.85

        def locate(self, snapshot: Snapshot, template: Path | str) -> Match:
            name = Path(template).name
            score = 1.0 if name == "4_2.png" else 0.5
            return Match(template=name, score=score, scale=1.0, rect=Rect(10, 10, 20, 20))

    screen = FakeScreen(["4.png"])
    controller = FakeInput(screen)
    runner = AutomationRunner(
        capturer=screen,
        locator=FocusedLocator(),
        controller=controller,
        windows=FakeWindows(),
        screenshot_root=tmp_path,
    )

    result = runner.run(
        PHONE,
        RunOptions(start_step=4, end_step=4, settle_scale=0.0, retry_interval=0.0),
    )

    assert result.ok, result.error
    assert result.steps[0].status == "clicked"
    assert result.steps[0].match is not None
    assert result.steps[0].match.template == "4_2.png"
    assert controller.pastes == [PHONE]
