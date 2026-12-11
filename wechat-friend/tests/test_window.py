"""微信窗口挑选逻辑的测试。"""

from __future__ import annotations

from wechat_friend.config import (
    WINDOW_HINT_ADD_FRIEND,
    WINDOW_HINT_DIALOG,
    WINDOW_HINT_MAIN,
    WINDOW_HINT_REQUEST,
)
from wechat_friend.geometry import Rect
from wechat_friend.window import TopmostManager, WindowInfo, WindowService, select_window


def _window(hwnd: int, title: str, rect: Rect, minimized: bool = False, visible: bool = True) -> WindowInfo:
    return WindowInfo(
        hwnd=hwnd,
        title=title,
        class_name="Qt51514QWindowIcon",
        rect=rect,
        process_name="weixin.exe",
        minimized=minimized,
        visible=visible,
    )


MAIN = _window(1, "微信", Rect(0, 0, 900, 600))
DIALOG = _window(2, "添加朋友", Rect(700, 100, 360, 560))
CHILD = _window(3, "", Rect(250, 30, 200, 300))


def test_select_main_window() -> None:
    assert select_window([DIALOG, MAIN, CHILD], WINDOW_HINT_MAIN) is MAIN


def test_select_dialog_by_title() -> None:
    assert select_window([MAIN, CHILD, DIALOG], WINDOW_HINT_DIALOG) is DIALOG


def test_select_dialog_falls_back_to_other_window() -> None:
    assert select_window([MAIN, CHILD], WINDOW_HINT_DIALOG) is CHILD


def test_select_add_friend_ignores_previous_request_window() -> None:
    """上一轮的「申请添加朋友」面积更大且排在前面，也不能被当成搜索窗口。"""
    request = _window(6, "申请添加朋友", Rect(700, 120, 362, 640))
    add_friend = _window(2, "添加朋友", Rect(700, 160, 362, 560))

    assert select_window([MAIN, request, add_friend], WINDOW_HINT_ADD_FRIEND) is add_friend
    assert select_window([MAIN, request, add_friend], WINDOW_HINT_REQUEST) is request
    assert select_window([MAIN, request, add_friend], WINDOW_HINT_DIALOG) is add_friend


def test_select_specific_dialog_returns_none_when_missing() -> None:
    request = _window(6, "申请添加朋友", Rect(700, 120, 362, 640))
    add_friend = _window(2, "添加朋友", Rect(700, 160, 362, 560))

    assert select_window([MAIN, request], WINDOW_HINT_ADD_FRIEND) is None
    assert select_window([MAIN, add_friend], WINDOW_HINT_REQUEST) is None


def test_select_ignores_minimized() -> None:
    minimized_main = _window(4, "微信", Rect(0, 0, 900, 600), minimized=True)
    hidden_main = _window(5, "微信", Rect(0, 0, 900, 600), visible=False)
    assert select_window([minimized_main], WINDOW_HINT_MAIN) is None
    assert select_window([hidden_main], WINDOW_HINT_MAIN) is None
    assert select_window([], WINDOW_HINT_MAIN) is None


def test_topmost_manager_restores_only_changed_windows(monkeypatch) -> None:
    import wechat_friend.window as window_module

    states = {MAIN.hwnd: False, DIALOG.hwnd: True}
    calls: list[tuple[int, bool]] = []

    def fake_set_topmost(hwnd: int, topmost: bool = True) -> bool:
        calls.append((hwnd, topmost))
        states[hwnd] = topmost
        return True

    monkeypatch.setattr(window_module.win32, "is_topmost", lambda hwnd: states.get(hwnd, False))
    monkeypatch.setattr(window_module.win32, "set_topmost", fake_set_topmost)

    manager = TopmostManager()
    assert manager.ensure([MAIN, DIALOG]) == 1
    assert states == {MAIN.hwnd: True, DIALOG.hwnd: True}
    assert manager.ensure([MAIN, DIALOG]) == 0  # 幂等
    assert manager.changed == (MAIN.hwnd,)

    assert manager.restore() == 1
    assert states == {MAIN.hwnd: False, DIALOG.hwnd: True}
    assert calls == [(MAIN.hwnd, True), (MAIN.hwnd, False)]
    assert manager.changed == ()


def test_topmost_manager_skips_minimized(monkeypatch) -> None:
    import wechat_friend.window as window_module

    monkeypatch.setattr(window_module.win32, "is_topmost", lambda hwnd: False)
    monkeypatch.setattr(window_module.win32, "set_topmost", lambda hwnd, topmost=True: True)
    minimized = _window(9, "微信", Rect(0, 0, 900, 600), minimized=True)
    assert TopmostManager().ensure([minimized]) == 0


def test_topmost_manager_restores_baseline(monkeypatch) -> None:
    """基线记录后，即使窗口在显示/唤起过程中被置顶，结束也要恢复。"""
    import wechat_friend.window as window_module

    states = {MAIN.hwnd: False}
    monkeypatch.setattr(window_module.win32, "is_topmost", lambda hwnd: states.get(hwnd, False))

    def fake_set_topmost(hwnd: int, topmost: bool = True) -> bool:
        states[hwnd] = topmost
        return True

    monkeypatch.setattr(window_module.win32, "set_topmost", fake_set_topmost)

    manager = TopmostManager()
    manager.remember([MAIN])  # 基线：未置顶
    states[MAIN.hwnd] = True  # 模拟唤起窗口时被系统临时置顶
    assert manager.ensure([MAIN]) == 1
    assert manager.restore() == 1
    assert states[MAIN.hwnd] is False


def test_topmost_manager_keeps_user_pinned_window(monkeypatch) -> None:
    import wechat_friend.window as window_module

    states = {DIALOG.hwnd: True}
    monkeypatch.setattr(window_module.win32, "is_topmost", lambda hwnd: states.get(hwnd, False))

    def fake_set_topmost(hwnd: int, topmost: bool = True) -> bool:
        states[hwnd] = topmost
        return True

    monkeypatch.setattr(window_module.win32, "set_topmost", fake_set_topmost)
    manager = TopmostManager()
    manager.remember([DIALOG])
    assert manager.ensure([DIALOG]) == 0
    assert manager.restore() == 0
    assert states[DIALOG.hwnd] is True


def _raw_window(
    hwnd: int,
    title: str,
    *,
    visible: bool,
    minimized: bool = False,
    class_name: str = "Qt51514QWindowIcon",
    rect: Rect | None = None,
    process_started: float = 0.0,
):
    from wechat_friend.win32 import RawWindow

    return RawWindow(
        hwnd=hwnd,
        title=title,
        class_name=class_name,
        process_id=4321,
        process_name="weixin.exe",
        rect=rect or Rect(10, 10, 800, 600),
        minimized=minimized,
        visible=visible,
        process_started=process_started,
    )


def test_discover_includes_hidden_windows(monkeypatch) -> None:
    import wechat_friend.window as window_module

    visible = _raw_window(1, "微信", visible=True)
    hidden = _raw_window(2, "微信", visible=False)
    tray_helper = _raw_window(
        3,
        "WxTrayIconMessageWindow",
        visible=False,
        class_name="Qt51514WxTrayIconMessageWindowClass",
        rect=Rect(0, 0, 1426, 646),
    )
    monkeypatch.setattr(window_module.win32, "virtual_screen_rect", lambda: Rect(0, 0, 1920, 1080))
    monkeypatch.setattr(
        window_module.win32,
        "enumerate_windows",
        lambda *, visible_only=True: [visible] if visible_only else [visible, hidden, tray_helper],
    )
    service = WindowService()
    assert [window.hwnd for window in service.list()] == [1]
    discovered = service.discover()
    assert {window.hwnd for window in discovered} == {1, 2}
    assert discovered[0].hwnd == 1  # 可操作的窗口排在前面


def test_show_all_only_handles_minimized_windows(monkeypatch) -> None:
    import wechat_friend.window as window_module

    minimized = _window(7, "微信", Rect(0, 0, 800, 600), minimized=True)
    hidden = _window(8, "微信", Rect(0, 0, 800, 600), visible=False)
    shown: list[int] = []
    monkeypatch.setattr(window_module.win32, "show_window", lambda hwnd: shown.append(hwnd) or True)
    service = WindowService()
    assert service.show_all([minimized]) == 1
    assert service.show_all([hidden]) == 0  # 隐藏窗口不能直接 Show，避免白屏
    assert shown == [7]


def test_restore_all_restores_minimized_window(monkeypatch) -> None:
    import wechat_friend.window as window_module

    state = {"minimized": True}
    service = WindowService()

    def discover():
        return [
            _window(
                7,
                "微信",
                Rect(0, 0, 800, 600),
                minimized=state["minimized"],
            )
        ]

    def show_window(hwnd: int) -> bool:
        state["minimized"] = False
        return True

    monkeypatch.setattr(service, "discover", discover)
    monkeypatch.setattr(window_module.win32, "show_window", show_window)
    assert service.restore_all() is True


def test_restore_all_clicks_tray_icon_for_hidden(tmp_path, monkeypatch) -> None:
    import wechat_friend.window as window_module

    state = {"visible": False}
    service = WindowService()

    def discover():
        return [
            _window(
                7,
                "微信",
                Rect(0, 0, 800, 600),
                visible=state["visible"],
            )
        ]

    def click_tray() -> bool:
        state["visible"] = True
        return True

    monkeypatch.setattr(service, "discover", discover)
    monkeypatch.setattr(window_module, "click_wechat_tray_icon", click_tray)

    assert service.restore_all() is True
    assert state["visible"] is True


def test_discover_prefers_oldest_wechat_process(monkeypatch) -> None:
    import wechat_friend.window as window_module

    original = _raw_window(1, "微信", visible=False, process_started=100.0)
    login = _raw_window(
        2,
        "微信",
        visible=True,
        class_name="Qt51514QWindowIcon",
        rect=Rect(820, 259, 280, 381),
        process_started=200.0,
    )
    monkeypatch.setattr(window_module.win32, "virtual_screen_rect", lambda: Rect(0, 0, 1920, 1080))
    monkeypatch.setattr(
        window_module.win32,
        "enumerate_windows",
        lambda *, visible_only=True: [login] if visible_only else [original, login],
    )
    service = WindowService()

    assert [window.hwnd for window in service.discover()] == [1]
