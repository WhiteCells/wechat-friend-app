"""通过系统托盘图标唤起已在运行的微信（不启动新实例）。

UI Automation 放在独立子进程中运行：COM/UIA 偶发卡死时只会影响子进程，
通过超时杀掉，不会冻结主界面。子进程用 InvokePattern 触发托盘图标，
不依赖鼠标坐标或输入桌面。
"""

from __future__ import annotations

import contextlib
import io
import logging
import subprocess
import sys
import time

logger = logging.getLogger(__name__)

WECHAT_TRAY_NAMES: tuple[str, ...] = ("微信", "weixin", "wechat")
OVERFLOW_BUTTON_NAMES: tuple[str, ...] = ("显示隐藏的图标", "Show hidden icons")
OVERFLOW_PANE_CLASS = "TopLevelWindowForOverflowXamlIsland"
SYSTEM_TRAY_CLASS = "SystemTray.NormalButton"
SEARCH_TIMEOUT_SECONDS = 3.0
HELPER_TIMEOUT_SECONDS = 8.0
CREATE_NO_WINDOW = 0x08000000


def _load_uia():
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            import uiautomation as auto

        auto.SetGlobalSearchTimeout(1.0)
        return auto
    except Exception as error:  # noqa: BLE001 - 缺少 UIA 时退化为手动提示
        logger.warning("加载 UI Automation 失败：%s", error)
        return None


def _find_overflow_pane(root):
    for child in root.GetChildren():
        try:
            if child.ClassName == OVERFLOW_PANE_CLASS:
                return child
        except Exception:  # noqa: BLE001
            continue
    return None


def _find_tray_icon(container, deadline: float | None = None):
    """在给定 UIA 容器内查找微信托盘图标（名称可能带前导空格）。"""
    deadline = deadline or (time.monotonic() + SEARCH_TIMEOUT_SECONDS)
    stack = [container]
    while stack:
        if time.monotonic() > deadline:
            logger.warning("查找微信托盘图标超时")
            return None
        control = stack.pop()
        try:
            if control.ControlTypeName == "ButtonControl" and control.ClassName == SYSTEM_TRAY_CLASS:
                name = (control.Name or "").lower()
                if any(keyword in name for keyword in WECHAT_TRAY_NAMES):
                    return control
            stack.extend(control.GetChildren())
        except Exception:  # noqa: BLE001
            continue
    return None


def _open_overflow(auto, root) -> bool:
    for name in OVERFLOW_BUTTON_NAMES:
        button = auto.ButtonControl(Name=name, searchFromControl=root)
        try:
            if button.Exists(0.5):
                button.GetInvokePattern().Invoke()
                time.sleep(0.8)
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _invoke_control(control) -> bool:
    try:
        pattern = control.GetInvokePattern()
        if pattern is None:
            return False
        pattern.Invoke()
        return True
    except Exception as error:  # noqa: BLE001
        logger.warning("调用托盘图标 Invoke 失败：%s", error)
        return False


def _invoke_wechat_tray_icon_inprocess() -> bool:
    """在独立进程内打开托盘并 Invoke 微信图标。"""
    auto = _load_uia()
    if auto is None:
        return False
    try:
        root = auto.GetRootControl()
    except Exception as error:  # noqa: BLE001
        logger.warning("读取 UI Automation 根节点失败：%s", error)
        return False
    deadline = time.monotonic() + SEARCH_TIMEOUT_SECONDS

    taskbar = None
    for child in root.GetChildren():
        try:
            if child.ClassName == "Shell_TrayWnd":
                taskbar = child
                break
        except Exception:  # noqa: BLE001
            continue
    if taskbar is not None:
        icon = _find_tray_icon(taskbar, deadline)
        if icon is not None and _invoke_control(icon):
            logger.info("已调用任务栏微信托盘图标")
            time.sleep(0.8)
            return True

    pane = _find_overflow_pane(root)
    if pane is None:
        if not _open_overflow(auto, root):
            logger.warning("无法打开系统托盘溢出区")
            return False
        pane = _find_overflow_pane(root)
    if pane is None:
        logger.warning("未找到系统托盘溢出区")
        return False
    icon = _find_tray_icon(pane, deadline)
    if icon is None:
        logger.warning("托盘溢出区中未找到微信图标")
        return False
    if not _invoke_control(icon):
        return False
    logger.info("已调用托盘溢出区的微信图标")
    time.sleep(0.8)
    return True


def click_wechat_tray_icon(timeout: float = HELPER_TIMEOUT_SECONDS) -> bool:
    """在带超时的子进程中 Invoke 已运行微信的托盘图标。"""
    command = [sys.executable, "-m", "wechat_friend.wechat_tray"]
    for attempt in range(2):
        try:
            completed = subprocess.run(
                command,
                close_fds=True,
                capture_output=True,
                timeout=timeout,
                creationflags=CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired:
            logger.warning("唤起微信托盘图标超时（%.0fs），已终止辅助进程", timeout)
            return False
        except OSError as error:
            logger.warning("启动托盘辅助进程失败：%s", error)
            return False
        if completed.returncode == 0:
            logger.info("托盘图标已触发，等待微信恢复窗口")
            return True
        logger.warning("托盘辅助进程返回 %d（第 %d 次）", completed.returncode, attempt + 1)
        time.sleep(0.4)
    return False


def main() -> int:
    """辅助进程入口：成功触发托盘图标返回 0。"""
    return 0 if _invoke_wechat_tray_icon_inprocess() else 1


if __name__ == "__main__":
    sys.exit(main())
