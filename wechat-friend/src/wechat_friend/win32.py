"""Windows 原生能力封装：窗口枚举、DPI、截屏辅助、鼠标键盘、剪贴板。

只依赖 ctypes，不引入额外的运行时依赖。所有坐标均为物理像素。
"""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from .geometry import Point, Rect

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:  # pragma: no cover - 仅在 Windows 下有意义
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    try:
        dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
    except OSError:  # pragma: no cover - 极老系统
        dwmapi = None
else:  # pragma: no cover
    user32 = kernel32 = dwmapi = None


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise RuntimeError("该功能仅支持 Windows 系统")


# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
LOGPIXELSX = 88

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
DWMWA_EXTENDED_FRAME_BOUNDS = 9
SW_RESTORE = 9
SW_SHOW = 5
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_V = 0x56
VK_A = 0x41
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B


class MOUSEINPUT(ctypes.Structure):
    _fields_ = (
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    )


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    )


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    )


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = (
        ("length", wintypes.UINT),
        ("flags", wintypes.UINT),
        ("showCmd", wintypes.UINT),
        ("ptMinPosition", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("rcNormalPosition", wintypes.RECT),
    )


class INPUTUNION(ctypes.Union):
    _fields_ = (("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT))


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = (("type", wintypes.DWORD), ("u", INPUTUNION))


if IS_WINDOWS:  # pragma: no cover - 仅在 Windows 下有意义
    user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user32.GetClassNameW.restype = ctypes.c_int
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsWindow.argtypes = (wintypes.HWND,)
    user32.IsWindow.restype = wintypes.BOOL
    user32.SetProcessDPIAware.restype = wintypes.BOOL
    user32.IsIconic.argtypes = (wintypes.HWND,)
    user32.IsIconic.restype = wintypes.BOOL
    user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.SetWindowPos.argtypes = (
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    )
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.GetWindowPlacement.argtypes = (wintypes.HWND, ctypes.POINTER(WINDOWPLACEMENT))
    user32.GetWindowPlacement.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.BringWindowToTop.argtypes = (wintypes.HWND,)
    user32.BringWindowToTop.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.ShowWindow.restype = wintypes.BOOL
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = (wintypes.DWORD, wintypes.DWORD, wintypes.BOOL)
    user32.AttachThreadInput.restype = wintypes.BOOL
    user32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
    user32.SetCursorPos.restype = wintypes.BOOL
    user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT
    user32.OpenClipboard.argtypes = (wintypes.HWND,)
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.GetClipboardData.argtypes = (wintypes.UINT,)
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
    user32.GetDpiForSystem.restype = wintypes.UINT

    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    )
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.GetProcessTimes.argtypes = (
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    )
    kernel32.GetProcessTimes.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    if dwmapi is not None:
        dwmapi.DwmGetWindowAttribute.argtypes = (
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        )
        dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    gdi32.GetDeviceCaps.argtypes = (wintypes.HDC, ctypes.c_int)
    gdi32.GetDeviceCaps.restype = ctypes.c_int


# ---------------------------------------------------------------------------
# DPI 与屏幕
# ---------------------------------------------------------------------------


_dpi_awareness_set = False


def enable_dpi_awareness() -> None:
    """争取让进程使用物理像素坐标（PER_MONITOR_AWARE_V2）。"""
    global _dpi_awareness_set
    _require_windows()
    if _dpi_awareness_set:
        return
    _dpi_awareness_set = True
    # SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4)
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except (AttributeError, OSError):
        pass
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        shcore.SetProcessDpiAwareness(2)
        return
    except (AttributeError, OSError):
        pass
    user32.SetProcessDPIAware()


def virtual_screen_rect() -> Rect:
    """整个虚拟桌面的矩形（多显示器时为包围盒，可能含负坐标）。"""
    _require_windows()
    return Rect.from_ltrb(
        user32.GetSystemMetrics(SM_XVIRTUALSCREEN),
        user32.GetSystemMetrics(SM_YVIRTUALSCREEN),
        user32.GetSystemMetrics(SM_XVIRTUALSCREEN) + user32.GetSystemMetrics(SM_CXVIRTUALSCREEN),
        user32.GetSystemMetrics(SM_YVIRTUALSCREEN) + user32.GetSystemMetrics(SM_CYVIRTUALSCREEN),
    )


def system_dpi() -> int:
    """主显示器 DPI（96 表示 100% 缩放）。"""
    _require_windows()
    try:
        dpi = int(user32.GetDpiForSystem())
        if dpi > 0:
            return dpi
    except (AttributeError, OSError):
        pass
    dc = user32.GetDC(None)
    if not dc:
        return 96
    try:
        dpi = int(gdi32.GetDeviceCaps(dc, LOGPIXELSX))  # type: ignore[name-defined]
    finally:
        user32.ReleaseDC(None, dc)
    return dpi or 96


def foreground_window() -> int:
    _require_windows()
    return int(user32.GetForegroundWindow() or 0)


def cursor_position() -> Point:
    _require_windows()
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return Point(point.x, point.y)


# ---------------------------------------------------------------------------
# 窗口
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RawWindow:
    hwnd: int
    title: str
    class_name: str
    process_id: int
    process_name: str
    rect: Rect
    minimized: bool
    visible: bool = True
    process_started: float = 0.0


_process_name_cache: dict[int, str] = {}
_process_start_cache: dict[int, float] = {}


def process_start_time(pid: int) -> float:
    """返回进程创建时间（FILETIME 数值，越大越新）；失败返回 0.0。"""
    if pid in _process_start_cache:
        return _process_start_cache[pid]
    started = 0.0
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if handle:
        try:
            creation = wintypes.FILETIME()
            exit_time = wintypes.FILETIME()
            kernel_time = wintypes.FILETIME()
            user_time = wintypes.FILETIME()
            if kernel32.GetProcessTimes(
                handle,
                ctypes.byref(creation),
                ctypes.byref(exit_time),
                ctypes.byref(kernel_time),
                ctypes.byref(user_time),
            ):
                started = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
        finally:
            kernel32.CloseHandle(handle)
    _process_start_cache[pid] = started
    return started


def process_name(pid: int) -> str:
    """通过 PID 取可执行文件名（小写），失败返回空串。"""
    if pid in _process_name_cache:
        return _process_name_cache[pid]
    name = ""
    path = process_image_path(pid)
    if path:
        name = path.name.lower()
    _process_name_cache[pid] = name
    return name


def process_image_path(pid: int) -> Path | None:
    """通过 PID 取可执行文件完整路径。"""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buffer))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return Path(buffer.value)
        return None
    finally:
        kernel32.CloseHandle(handle)


def window_process_id(hwnd: int) -> int:
    _require_windows()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(int(hwnd)), ctypes.byref(pid))
    return int(pid.value)


def window_rect(hwnd: int) -> Rect:
    """窗口可见边界；最小化时回退到“正常位置”。

    最小化窗口的 GetWindowRect 会返回 (-32000, -32000) 之类的占位坐标，
    直接使用会导致窗口被误判为在屏幕外。
    """
    rect = wintypes.RECT()
    if dwmapi is not None:
        result = dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            DWMWA_EXTENDED_FRAME_BOUNDS,
            ctypes.byref(rect),
            ctypes.sizeof(rect),
        )
        if result == 0 and _rect_is_plausible(rect):
            return Rect.from_ltrb(rect.left, rect.top, rect.right, rect.bottom)
    if user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)) and _rect_is_plausible(rect):
        return Rect.from_ltrb(rect.left, rect.top, rect.right, rect.bottom)
    placement = WINDOWPLACEMENT()
    placement.length = ctypes.sizeof(WINDOWPLACEMENT)
    if user32.GetWindowPlacement(wintypes.HWND(hwnd), ctypes.byref(placement)):
        normal = placement.rcNormalPosition
        if _rect_is_plausible(normal):
            return Rect.from_ltrb(normal.left, normal.top, normal.right, normal.bottom)
    return Rect(0, 0, 0, 0)


def _rect_is_plausible(rect: wintypes.RECT) -> bool:
    if rect.right <= rect.left or rect.bottom <= rect.top:
        return False
    # Windows 会把最小化窗口放在 -32000 附近。
    return rect.left > -30_000 and rect.top > -30_000


def enumerate_windows(*, visible_only: bool = True) -> list[RawWindow]:
    """枚举顶层窗口；``visible_only=False`` 时包含隐藏/最小化到托盘的窗口。"""
    _require_windows()
    windows: list[RawWindow] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _callback(hwnd: int, _lparam: int) -> bool:
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        title_length = user32.GetWindowTextLengthW(hwnd)
        title_buffer = ctypes.create_unicode_buffer(title_length + 1)
        user32.GetWindowTextW(hwnd, title_buffer, title_length + 1)
        class_buffer = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, class_buffer, 256)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        rect = window_rect(hwnd)
        if rect.is_empty:
            return True
        windows.append(
            RawWindow(
                hwnd=int(hwnd),
                title=title_buffer.value,
                class_name=class_buffer.value,
                process_id=int(pid.value),
                process_name=process_name(int(pid.value)),
                rect=rect,
                minimized=bool(user32.IsIconic(hwnd)),
                visible=bool(user32.IsWindowVisible(hwnd)),
                process_started=process_start_time(int(pid.value)),
            )
        )
        return True

    user32.EnumWindows(_callback, 0)
    return windows


def is_window(hwnd: int) -> bool:
    _require_windows()
    return bool(hwnd) and bool(user32.IsWindow(wintypes.HWND(int(hwnd))))


def is_topmost(hwnd: int) -> bool:
    """窗口是否处于“总在最前”（置顶）状态。"""
    _require_windows()
    if not is_window(hwnd):
        return False
    ex_style = user32.GetWindowLongW(wintypes.HWND(int(hwnd)), GWL_EXSTYLE)
    return bool(ex_style & WS_EX_TOPMOST)


def set_topmost(hwnd: int, topmost: bool = True) -> bool:
    """切换窗口置顶状态：不移动、不缩放、不抢焦点。"""
    _require_windows()
    if not is_window(hwnd):
        return False
    insert_after = HWND_TOPMOST if topmost else HWND_NOTOPMOST
    return bool(
        user32.SetWindowPos(
            wintypes.HWND(int(hwnd)),
            wintypes.HWND(insert_after),
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
        )
    )


def show_window(hwnd: int) -> bool:
    """把隐藏（托盘）或最小化的窗口显示出来；不改变大小位置。"""
    _require_windows()
    if not is_window(hwnd):
        return False
    hwnd_handle = wintypes.HWND(int(hwnd))
    if not user32.IsWindowVisible(hwnd_handle):
        user32.ShowWindow(hwnd_handle, SW_SHOW)
    if user32.IsIconic(hwnd_handle):
        user32.ShowWindow(hwnd_handle, SW_RESTORE)
    user32.BringWindowToTop(hwnd_handle)
    return bool(user32.IsWindowVisible(hwnd_handle))


def activate_window(hwnd: int) -> bool:
    """把窗口置前；返回是否成功成为前台窗口。"""
    _require_windows()
    hwnd = int(hwnd)
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    if user32.IsIconic(wintypes.HWND(hwnd)):
        show_window(hwnd)
    if not user32.IsWindowVisible(wintypes.HWND(hwnd)):
        # 隐藏到托盘的窗口不能直接 ShowWindow（会得到空白窗口），需由调用方走托盘恢复。
        return False
    # 即使已经是前台窗口，也可能被其它窗口遮挡；先显式提升 Z 序。
    user32.BringWindowToTop(wintypes.HWND(hwnd))
    if foreground_window() == hwnd:
        return True
    user32.BringWindowToTop(hwnd)
    if user32.SetForegroundWindow(hwnd) and foreground_window() == hwnd:
        return True
    # 前台窗口限制时，临时把输入队列附加到当前前台线程再尝试一次。
    target_thread = user32.GetWindowThreadProcessId(hwnd, None)
    current_thread = kernel32.GetCurrentThreadId()
    foreground = foreground_window()
    foreground_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached_target = bool(target_thread) and user32.AttachThreadInput(current_thread, target_thread, True)
    attached_foreground = bool(foreground_thread) and user32.AttachThreadInput(
        current_thread, foreground_thread, True
    )
    try:
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.05)
        return foreground_window() == hwnd
    finally:
        if attached_foreground:
            user32.AttachThreadInput(current_thread, foreground_thread, False)
        if attached_target:
            user32.AttachThreadInput(current_thread, target_thread, False)


# ---------------------------------------------------------------------------
# 鼠标 / 键盘
# ---------------------------------------------------------------------------


def _send_inputs(inputs: list[INPUT]) -> None:
    array = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise OSError(ctypes.get_last_error(), "SendInput 失败")


def _key_input(vk: int, up: bool) -> INPUT:
    return INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP if up else 0, time=0, dwExtraInfo=0),
    )


def _mouse_input(flags: int) -> INPUT:
    return INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, 0, flags, 0, 0))


def move_cursor(x: int, y: int) -> None:
    _require_windows()
    if not user32.SetCursorPos(int(x), int(y)):
        raise OSError(ctypes.get_last_error(), f"无法移动鼠标到 {x}, {y}")


def left_click(x: int, y: int, *, delay: float = 0.05) -> None:
    """移动到坐标并单击左键。"""
    _require_windows()
    move_cursor(x, y)
    time.sleep(delay)
    _send_inputs([_mouse_input(MOUSEEVENTF_LEFTDOWN), _mouse_input(MOUSEEVENTF_LEFTUP)])


def press_hotkey(*vks: int, delay: float = 0.02) -> None:
    """按下组合键（例如 Ctrl+V）。"""
    _require_windows()
    _send_inputs([_key_input(vk, False) for vk in vks])
    time.sleep(delay)
    _send_inputs([_key_input(vk, True) for vk in reversed(vks)])


def press_enter(delay: float = 0.02) -> None:
    _require_windows()
    _send_inputs([_key_input(VK_RETURN, False)])
    time.sleep(delay)
    _send_inputs([_key_input(VK_RETURN, True)])


def press_escape(delay: float = 0.02) -> None:
    _require_windows()
    _send_inputs([_key_input(VK_ESCAPE, False)])
    time.sleep(delay)
    _send_inputs([_key_input(VK_ESCAPE, True)])


def paste_shortcut() -> None:
    press_hotkey(VK_CONTROL, VK_V)


def select_all_shortcut() -> None:
    press_hotkey(VK_CONTROL, VK_A)


# ---------------------------------------------------------------------------
# 剪贴板
# ---------------------------------------------------------------------------


class ClipboardError(RuntimeError):
    """剪贴板被占用或写入失败。"""


def set_clipboard_text(text: str, *, retries: int = 8, retry_delay: float = 0.08) -> None:
    _require_windows()
    for attempt in range(retries):
        if user32.OpenClipboard(None):
            break
        if attempt == retries - 1:
            raise ClipboardError("无法打开剪贴板（可能被其它程序占用）")
        time.sleep(retry_delay)
    try:
        if not user32.EmptyClipboard():
            raise ClipboardError("清空剪贴板失败")
        data = text.encode("utf-16-le") + b"\x00\x00"
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not handle:
            raise ClipboardError("剪贴板内存分配失败")
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            kernel32.GlobalFree(handle)
            raise ClipboardError("剪贴板内存锁定失败")
        try:
            ctypes.memmove(pointer, data, len(data))
        finally:
            kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(CF_UNICODETEXT, handle):
            kernel32.GlobalFree(handle)
            raise ClipboardError("写入剪贴板失败")
    finally:
        user32.CloseClipboard()


def get_clipboard_text() -> str:
    """读取剪贴板文本，主要用于自检。"""
    _require_windows()
    for attempt in range(8):
        if user32.OpenClipboard(None):
            break
        if attempt == 7:
            raise ClipboardError("无法打开剪贴板")
        time.sleep(0.08)
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return ""
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()
