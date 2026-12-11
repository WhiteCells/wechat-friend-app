"""鼠标 / 键盘 / 剪贴板的输入控制（可替换，便于测试）。"""

from __future__ import annotations

import logging
import time

from . import win32
from .geometry import Point

logger = logging.getLogger(__name__)


class WindowsInput:
    """真实输入控制：激活窗口、点击、替换粘贴文本。"""

    def activate(self, hwnd: int) -> bool:
        activated = win32.activate_window(hwnd)
        if not activated:
            logger.warning("无法激活窗口 %#x，继续尝试操作", hwnd)
        return activated

    def foreground(self) -> int:
        return win32.foreground_window()

    def click(self, point: Point) -> None:
        win32.left_click(point.x, point.y)

    def paste(self, text: str) -> None:
        """先全选（覆盖输入框旧内容），再用剪贴板粘贴。"""
        win32.set_clipboard_text(text)
        win32.select_all_shortcut()
        time.sleep(0.05)
        win32.paste_shortcut()

    def press_enter(self) -> None:
        win32.press_enter()

    def press_escape(self) -> None:
        win32.press_escape()
