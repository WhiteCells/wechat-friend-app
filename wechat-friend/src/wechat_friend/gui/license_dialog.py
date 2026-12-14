"""客户端启动前的设备授权登录窗口。"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSettings, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QColor, QGuiApplication, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from ..config import APP_ICON_PATH
from ..licensing import LicenseSession, machine_fingerprint, resolve_server_url
from .license_worker import LicenseCheckWorker
from .theme.typography import apply_mono

BRAND_ICON_SIZE = 56


def _brand_pixmap(size: int) -> QPixmap | None:
    """把应用图标渲染成高清位图；SVG 不可用时返回 None 由文字兜底。"""

    renderer = QSvgRenderer(str(APP_ICON_PATH))
    if not renderer.isValid():
        return None
    ratio = 2
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        renderer.render(painter)
    finally:
        painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


class LicenseDialog(QDialog):
    """登录/启动前必须通过的服务端授权门禁。"""

    def __init__(self, parent=None, *, auto_check: bool = True) -> None:
        super().__init__(parent)
        self.session: LicenseSession | None = None
        self._worker: LicenseCheckWorker | None = None
        self._auto_check = auto_check
        self._auto_check_started = False
        self._centered = False
        self._drag_offset: QPoint | None = None
        self._settings = QSettings("wechat-friend", "wechat-friend")
        self._machine_id = machine_fingerprint()
        self._saved_code = ""
        self._last_checked_code = ""

        self.setObjectName("licenseDialog")
        self.setWindowTitle("wechat-friend · 设备授权")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedWidth(500)
        self.setSizeGripEnabled(False)
        self._build_ui()
        self._apply_shadow()
        self._load_settings()
        self.adjustSize()

    # ------------------------------------------------------------------
    # 界面
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.window_surface = QFrame()
        self.window_surface.setObjectName("licenseWindow")
        self.window_surface.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer.addWidget(self.window_surface)

        root = QVBoxLayout(self.window_surface)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(0)

        header = QVBoxLayout()
        header.setContentsMargins(0, 2, 0, 0)
        header.setSpacing(0)

        brand_icon = QLabel()
        brand_icon.setObjectName("licenseBrandIcon")
        brand_icon.setFixedSize(BRAND_ICON_SIZE, BRAND_ICON_SIZE)
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = _brand_pixmap(BRAND_ICON_SIZE)
        if pixmap is not None:
            brand_icon.setPixmap(pixmap)
        else:
            brand_icon.setObjectName("licenseBrandMark")
            brand_icon.setText("W")
        header.addWidget(brand_icon, 0, Qt.AlignmentFlag.AlignHCenter)
        header.addSpacing(10)

        brand_name = QLabel("wechat-friend")
        brand_name.setObjectName("licenseBrandName")
        brand_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(brand_name, 0, Qt.AlignmentFlag.AlignHCenter)

        brand_meta = QLabel("设备授权")
        brand_meta.setObjectName("licenseBrandMeta")
        brand_meta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(brand_meta, 0, Qt.AlignmentFlag.AlignHCenter)

        root.addLayout(header)
        root.addSpacing(18)

        self.card = QFrame()
        self.card.setObjectName("licenseCard")
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(20, 22, 20, 20)
        card_layout.setSpacing(12)

        heading = QLabel("激活此设备")
        heading.setObjectName("licenseHeading")
        card_layout.addWidget(heading)

        status_bar = QFrame()
        status_bar.setObjectName("licenseStatusBar")
        status_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(10, 8, 10, 8)
        status_layout.setSpacing(8)
        self.status_dot = QLabel()
        self.status_dot.setObjectName("licenseStatusDot")
        self.status_dot.setProperty("state", "idle")
        self.status_dot.setFixedSize(6, 6)
        self.status_label = QLabel()
        self.status_label.setObjectName("licenseStatus")
        self.status_label.setWordWrap(True)
        status_layout.addWidget(self.status_dot, 0, Qt.AlignmentFlag.AlignVCenter)
        status_layout.addWidget(self.status_label, 1)
        card_layout.addWidget(status_bar)

        code_group = QVBoxLayout()
        code_group.setSpacing(6)
        code_label = QLabel("激活码")
        code_label.setObjectName("licenseFieldLabel")
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("请输入管理员签发的激活码")
        self.code_input.setClearButtonEnabled(True)
        self.code_input.setMinimumHeight(38)
        self.code_input.setAccessibleName("激活码")
        self.code_input.returnPressed.connect(self._submit)
        code_group.addWidget(code_label)
        code_group.addWidget(self.code_input)
        card_layout.addLayout(code_group)

        device_card = QFrame()
        device_card.setObjectName("licenseDeviceCard")
        device_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        device_layout = QVBoxLayout(device_card)
        device_layout.setContentsMargins(12, 10, 12, 10)
        device_layout.setSpacing(6)

        device_head = QHBoxLayout()
        device_head.setSpacing(8)
        device_label = QLabel("设备指纹")
        device_label.setObjectName("licenseDeviceLabel")
        device_head.addWidget(device_label)
        device_head.addStretch(1)
        self._copy_button = QPushButton("复制")
        self._copy_button.setObjectName("licenseCopyButton")
        self._copy_button.setFixedHeight(24)
        self._copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_button.setToolTip("复制设备指纹")
        self._copy_button.clicked.connect(self._copy_machine_id)
        device_head.addWidget(self._copy_button)
        device_layout.addLayout(device_head)

        self.machine_input = QLineEdit(self._machine_id)
        self.machine_input.setObjectName("licenseDeviceValue")
        self.machine_input.setReadOnly(True)
        self.machine_input.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.machine_input.setAccessibleName("本机设备指纹")
        # 纯展示：悬停不改变光标、不弹提示，也不响应点击。
        self.machine_input.setCursor(Qt.CursorShape.ArrowCursor)
        apply_mono(self.machine_input)
        device_layout.addWidget(self.machine_input)
        card_layout.addWidget(device_card)

        divider = QFrame()
        divider.setObjectName("licenseDivider")
        divider.setFixedHeight(1)
        card_layout.addWidget(divider)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)

        self.exit_button = QPushButton("取消")
        self.exit_button.setObjectName("licenseGhost")
        self.exit_button.setMinimumWidth(72)
        self.exit_button.clicked.connect(self.reject)
        footer.addWidget(self.exit_button)

        self.submit_button = QPushButton("验证并进入")
        self.submit_button.setObjectName("licensePrimary")
        self.submit_button.setMinimumWidth(128)
        self.submit_button.setDefault(True)
        self.submit_button.clicked.connect(self._submit)
        footer.addWidget(self.submit_button)
        card_layout.addLayout(footer)

        root.addWidget(self.card)

    def _apply_shadow(self) -> None:
        palette = self.palette()
        is_dark = palette.color(QPalette.ColorRole.Window).lightness() < 128
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 80 if is_dark else 30))
        self.card.setGraphicsEffect(shadow)

    def _load_settings(self) -> None:
        # 已授权过的设备在下次启动时静默复用保存的激活码，输入框仍保持空白；
        # 校验失败时才把该码放进输入框，方便用户修改。
        self._saved_code = str(self._settings.value("license/code", "") or "").strip().upper()
        self.code_input.clear()
        if self._saved_code and self._auto_check:
            self._set_status("检测到已保存的激活码，正在验证…", "busy")
        elif self._saved_code:
            self._set_status("已保存激活码，点击验证即可", "idle")
        else:
            self._set_status("输入激活码后开始验证", "idle")

    def _set_status(self, text: str, state: str) -> None:
        self.status_label.setText(text)
        self.status_dot.setProperty("state", state)
        style = self.status_dot.style()
        style.unpolish(self.status_dot)
        style.polish(self.status_dot)

    def _copy_machine_id(self) -> None:
        QGuiApplication.clipboard().setText(self._machine_id)
        self._set_status("设备指纹已复制", "success")

    # ------------------------------------------------------------------
    # 校验
    # ------------------------------------------------------------------

    def _submit(self) -> None:
        code = self.code_input.text().strip().upper()
        self.code_input.setText(code)
        self._start_check(code)

    def _check_saved(self) -> None:
        # 用户若在自动校验前开始输入或已关闭窗口，则不再自动提交。
        if not self.isVisible() or not self._saved_code or self.code_input.text().strip():
            return
        self._start_check(self._saved_code)

    def _start_check(self, code: str) -> None:
        if self._worker is not None and self._worker.isRunning():
            return

        code = code.strip().upper()
        if not code:
            self._set_status("请输入激活码", "error")
            self.code_input.setFocus()
            return

        self._last_checked_code = code
        self._set_busy(True)
        self._set_status("正在向服务端确认授权…", "busy")
        self._worker = LicenseCheckWorker(
            server_url=resolve_server_url(),
            activation_code=code,
            parent=self,
        )
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _set_busy(self, busy: bool) -> None:
        self.code_input.setEnabled(not busy)
        self.submit_button.setEnabled(not busy)
        self.exit_button.setEnabled(not busy)
        self._copy_button.setEnabled(not busy)
        self.submit_button.setText("正在验证…" if busy else "验证并进入")
        self.setCursor(Qt.CursorShape.BusyCursor if busy else Qt.CursorShape.ArrowCursor)

    def _on_success(self, session: LicenseSession) -> None:
        self.session = session
        code = self._last_checked_code or self.code_input.text().strip().upper()
        self._saved_code = code
        self._settings.setValue("license/code", code)
        self._settings.sync()
        self._set_status("授权通过，正在进入客户端", "success")
        self._set_busy(False)
        self.accept()

    def _on_failure(self, message: str) -> None:
        self._set_busy(False)
        self._set_status(f"授权未通过：{message}" if message else "授权未通过", "error")
        # 自动校验失败时把尝试过的激活码放进输入框，方便核对或替换。
        if not self.code_input.text().strip() and self._last_checked_code:
            self.code_input.setText(self._last_checked_code)
        self.code_input.setFocus()
        self.code_input.selectAll()

    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()

    # ------------------------------------------------------------------
    # 窗口行为
    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().showEvent(event)
        if not self._centered:
            screen = self.screen() or QGuiApplication.primaryScreen()
            if screen is not None:
                available = screen.availableGeometry()
                self.move(available.center() - self.rect().center())
            self._centered = True
        if self._auto_check and not self._auto_check_started and self._saved_code:
            self._auto_check_started = True
            QTimer.singleShot(250, self._check_saved)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def reject(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._set_status("授权校验进行中，请稍候", "busy")
            return
        super().reject()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt 命名
        if self._worker is not None and self._worker.isRunning():
            self._set_status("授权校验进行中，请稍候", "busy")
            event.ignore()
            return
        super().closeEvent(event)
