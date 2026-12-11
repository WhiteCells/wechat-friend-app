"""微信窗口发现、挑选与置顶管理。"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from . import win32
from .config import (
    WINDOW_HINT_ADD_FRIEND,
    WINDOW_HINT_DIALOG,
    WINDOW_HINT_MAIN,
    WINDOW_HINT_REQUEST,
)
from .geometry import Rect
from .wechat_tray import click_wechat_tray_icon

logger = logging.getLogger(__name__)

# 微信 4.x 的进程名是 Weixin.exe，旧版本是 WeChat.exe。
WECHAT_EXECUTABLES: frozenset[str] = frozenset({"weixin.exe", "wechat.exe"})
MIN_WINDOW_AREA = 4_000
MAIN_TITLES: frozenset[str] = frozenset({"微信", "wechat", "weixin"})
DIALOG_TITLES: tuple[str, ...] = ("添加朋友", "Add Contacts", "添加联系人")
# 「添加朋友」搜索窗口（第 3～6 步）与「申请添加朋友」窗口（第 7～10 步）标题很相近，
# 必须区分开：否则旧的好友申请窗口会被误当成搜索窗口，第二步开始就找不到输入框。
ADD_FRIEND_TITLES: frozenset[str] = frozenset({"添加朋友", "add contacts", "add contact", "添加联系人"})
REQUEST_TITLE_MARKERS: tuple[str, ...] = ("申请添加朋友", "添加朋友申请", "friend request")
# 微信进程内的托盘/输入法/消息辅助窗口，不属于可操作的界面窗口。
HELPER_CLASS_MARKERS: tuple[str, ...] = (
    "TrayIcon",
    "ToolSaveBits",
    "SystemMessageWindow",
    "EventWatcher",
    "IME",
    "LoginWindow",
    "mmui::",
)


@dataclass(frozen=True, slots=True)
class WindowInfo:
    hwnd: int
    title: str
    class_name: str
    rect: Rect
    process_name: str
    minimized: bool = False
    visible: bool = True
    process_started: float = 0.0

    def __str__(self) -> str:
        title = self.title or "(无标题)"
        state = " [已隐藏]" if not self.visible else (" [最小化]" if self.minimized else "")
        return f"{title} [{self.hwnd:#x}] {self.rect}{state}"

    @property
    def usable(self) -> bool:
        """当前是否可以直接截图/点击。"""
        return self.visible and not self.minimized


class WindowService:
    """枚举微信窗口，并按用途（主窗口 / 添加朋友弹窗）挑选。"""

    def __init__(self, executables: frozenset[str] = WECHAT_EXECUTABLES) -> None:
        self._executables = executables

    def _is_app_window(self, raw: win32.RawWindow) -> bool:
        if raw.process_name not in self._executables:
            return False
        if any(marker in raw.class_name for marker in HELPER_CLASS_MARKERS):
            return False
        title = raw.title.strip()
        if not title:
            return False
        if "QWindowIcon" in raw.class_name:
            return True
        return title.lower() in MAIN_TITLES or any(keyword in title for keyword in DIALOG_TITLES)

    def _to_window_info(self, raw: win32.RawWindow, bounds: Rect) -> WindowInfo | None:
        if raw.rect.area < MIN_WINDOW_AREA:
            return None
        rect = raw.rect.clamp(bounds)
        if rect.area < MIN_WINDOW_AREA:
            return None
        return WindowInfo(
            hwnd=raw.hwnd,
            title=raw.title,
            class_name=raw.class_name,
            rect=rect,
            process_name=raw.process_name,
            minimized=raw.minimized,
            visible=raw.visible,
            process_started=raw.process_started,
        )

    def discover(self) -> list[WindowInfo]:
        """列出所有微信顶层窗口，包含最小化以及隐藏在托盘的窗口。"""
        bounds = win32.virtual_screen_rect()
        windows: list[WindowInfo] = []
        for raw in win32.enumerate_windows(visible_only=False):
            if not self._is_app_window(raw):
                continue
            window = self._to_window_info(raw, bounds)
            if window is not None:
                windows.append(window)
        # 同时存在多个微信实例（例如误启动的登录实例）时，只使用启动最早的那一个。
        known = [window for window in windows if window.process_started > 0]
        if known:
            oldest = min(window.process_started for window in known)
            windows = [window for window in windows if window.process_started == oldest]
        # 可操作的窗口在前，其次按面积从大到小，便于“取最大窗口”这类决策。
        windows.sort(key=lambda window: (not window.usable, -window.rect.area))
        return windows

    def list(self) -> list[WindowInfo]:
        """当前可见的微信窗口（最小化的窗口也包含，由调用方决定是否使用）。"""
        return [window for window in self.discover() if window.visible]

    def show_all(self, windows: Sequence[WindowInfo] | None = None) -> int:
        """唤起最小化的窗口，返回实际恢复显示的窗口数。

        隐藏到托盘的窗口不能用 ShowWindow 直接显示（会得到空白壳窗口），
        需要走 :meth:`restore_all` 由微信自身的单实例逻辑恢复。
        """
        candidates = list(windows if windows is not None else self.discover())
        shown = 0
        for window in candidates:
            if window.usable or not window.visible:
                continue
            if win32.show_window(window.hwnd):
                shown += 1
        return shown

    def restore_all(self) -> bool:
        """把微信窗口恢复到可用状态。

        隐藏到托盘的窗口不能用 ShowWindow 直接显示（会得到空白壳窗口），
        也不能启动微信可执行文件（会开新的登录实例）；正确做法是触发
        已在运行实例的托盘图标，让微信自己恢复主窗口。
        """
        windows = self.discover()
        if not windows:
            return False
        if any(window.usable for window in windows):
            return True

        if any(not window.visible for window in windows):
            if not click_wechat_tray_icon():
                return False
            for _ in range(8):
                time.sleep(0.3)
                windows = self.discover()
                if any(window.usable for window in windows):
                    return True
                minimized = [window for window in windows if window.minimized]
                if minimized and self.show_all(minimized) > 0:
                    time.sleep(0.3)

        minimized = [window for window in windows if window.minimized]
        if minimized:
            self.show_all(minimized)
            time.sleep(0.4)
            windows = self.discover()
        return any(window.usable for window in windows)

    def main_window(self, windows: list[WindowInfo] | None = None) -> WindowInfo | None:
        candidates = [w for w in (windows if windows is not None else self.list()) if w.usable]
        if not candidates:
            return None
        for window in candidates:
            if window.title.strip().lower() in MAIN_TITLES:
                return window
        return candidates[0]

    def dialog_window(self, windows: list[WindowInfo] | None = None) -> WindowInfo | None:
        candidates = [w for w in (windows if windows is not None else self.list()) if w.usable]
        return select_window(candidates, WINDOW_HINT_DIALOG)

    def resolve(self, hint: str, windows: list[WindowInfo] | None = None) -> WindowInfo | None:
        return select_window(windows if windows is not None else self.list(), hint)

    @staticmethod
    def activate(window: WindowInfo | None) -> bool:
        if window is None:
            return False
        return win32.activate_window(window.hwnd)


def _is_add_friend_window(window: WindowInfo) -> bool:
    """「添加朋友」搜索窗口；排除标题里带「申请」的好友申请窗口。"""
    title = window.title.strip()
    if title.lower() in ADD_FRIEND_TITLES:
        return True
    return "添加朋友" in title and "申请" not in title


def _is_request_window(window: WindowInfo) -> bool:
    """「申请添加朋友」好友申请窗口。"""
    title = window.title.strip().lower()
    return any(marker in title for marker in REQUEST_TITLE_MARKERS)


def select_window(windows: list[WindowInfo], hint: str) -> WindowInfo | None:
    """按用途挑选窗口：主窗口 / 添加朋友搜索窗口 / 好友申请窗口。"""
    candidates = [window for window in windows if window.usable]
    if not candidates:
        return None
    main = next(
        (window for window in candidates if window.title.strip().lower() in MAIN_TITLES),
        candidates[0],
    )
    if hint == WINDOW_HINT_MAIN:
        return main
    if hint == WINDOW_HINT_ADD_FRIEND:
        for window in candidates:
            if _is_add_friend_window(window):
                return window
        # 找不到时返回 None，让该步骤继续重试，避免把主窗口激活后盖住弹窗。
        return None
    if hint == WINDOW_HINT_REQUEST:
        for window in candidates:
            if _is_request_window(window):
                return window
        return None
    if hint == WINDOW_HINT_DIALOG:
        for window in candidates:
            if _is_add_friend_window(window):
                return window
        for window in candidates:
            if _is_request_window(window):
                return window
        others = [window for window in candidates if window is not main]
        return others[0] if others else main
    return main


class TopmostManager:
    """把微信窗口临时置顶，并在流程结束时恢复原本的状态。

    ``remember`` 会在唤起窗口之前记录“基线”置顶状态，因此即使窗口在显示过程中
    被系统/微信临时设为置顶，流程结束后也会恢复；用户原本手动置顶的窗口保持置顶。
    """

    def __init__(self) -> None:
        self._baseline: dict[int, bool] = {}
        self._enforced: set[int] = set()

    @property
    def changed(self) -> tuple[int, ...]:
        return tuple(self._enforced)

    def remember(self, windows: Iterable[WindowInfo]) -> None:
        """记录窗口当前的置顶状态（作为流程结束时的恢复目标）。"""
        for window in windows:
            self._baseline.setdefault(window.hwnd, win32.is_topmost(window.hwnd))

    def ensure(self, windows: Iterable[WindowInfo]) -> int:
        """确保给定窗口置顶，返回本次需要接管的窗口数量。"""
        applied = 0
        for window in windows:
            if not window.usable:
                continue
            baseline = self._baseline.setdefault(window.hwnd, win32.is_topmost(window.hwnd))
            if baseline or window.hwnd in self._enforced:
                continue
            if win32.set_topmost(window.hwnd, True):
                self._enforced.add(window.hwnd)
                applied += 1
        return applied

    def restore(self) -> int:
        """把本管理器接管过的窗口恢复到基线状态，返回恢复数量。"""
        restored = 0
        for hwnd in list(self._enforced):
            if self._baseline.get(hwnd, False):
                continue
            if win32.set_topmost(hwnd, False):
                restored += 1
        self._enforced.clear()
        self._baseline.clear()
        return restored
