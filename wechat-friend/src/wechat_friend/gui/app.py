"""PySide6 应用入口与日志桥接。"""

from __future__ import annotations

import contextlib
import logging
import sys

from PySide6.QtCore import QObject, QSettings, Qt, Signal
from PySide6.QtWidgets import QApplication, QDialog

from .. import win32
from .license_dialog import LicenseDialog
from .main_window import APP_TITLE, MainWindow, build_app_icon
from .theme import apply_theme, ui_font

LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
LOG_DATE_FORMAT = "%H:%M:%S"
logger = logging.getLogger(__name__)


class LogEmitter(QObject):
    """把 logging 记录转发到 Qt 线程。"""

    message = Signal(str)


class QtLogHandler(logging.Handler):
    def __init__(self, emitter: LogEmitter) -> None:
        super().__init__()
        self._emitter = emitter
        self.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        with contextlib.suppress(RuntimeError):  # 窗口已销毁
            self._emitter.message.emit(self.format(record))


def install_logging(emitter: LogEmitter) -> None:
    logger = logging.getLogger("wechat_friend")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.addHandler(QtLogHandler(emitter))
    logger.propagate = False


def run(argv: list[str] | None = None) -> int:
    """启动 GUI，返回进程退出码。"""
    win32.enable_dpi_awareness()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setApplicationDisplayName(APP_TITLE)
    app.setStyle("Fusion")
    app.setFont(ui_font("label"))
    app.setWindowIcon(build_app_icon())

    emitter = LogEmitter()
    install_logging(emitter)

    settings = QSettings("wechat-friend", "wechat-friend")
    apply_theme(bool(settings.value("ui/dark", False, type=bool)), app)

    license_dialog = LicenseDialog()
    if license_dialog.exec() != QDialog.DialogCode.Accepted:
        return 0
    if license_dialog.session is not None:
        logger.info(
            "客户端授权校验通过：%s（设备 %s）",
            license_dialog.session.machine_name,
            license_dialog.session.machine_id,
        )

    window = MainWindow(emitter)
    window.show()
    return app.exec()
