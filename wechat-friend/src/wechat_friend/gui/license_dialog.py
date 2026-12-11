"""客户端启动前的设备授权登录窗口。"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSettings, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..licensing import LicenseSession, default_server_url, machine_fingerprint
from .license_worker import LicenseCheckWorker
from .theme.typography import apply_mono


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

        self.setObjectName("licenseDialog")
        self.setWindowTitle("wechat-friend · 设备授权")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedWidth(620)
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
        root.setContentsMargins(50, 30, 50, 30)
        root.setSpacing(0)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_mark = QLabel("W")
        brand_mark.setObjectName("licenseBrandMark")
        brand_mark.setFixedSize(36, 36)
        brand_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_row.addWidget(brand_mark)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_name = QLabel("wechat-friend")
        brand_name.setObjectName("licenseBrandName")
        brand_meta = QLabel("设备授权 · 启动校验")
        brand_meta.setObjectName("licenseBrandMeta")
        brand_text.addWidget(brand_name)
        brand_text.addWidget(brand_meta)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        root.addLayout(brand_row)
        root.addSpacing(16)

        self.card = QFrame()
        self.card.setObjectName("licenseCard")
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(28, 26, 28, 24)
        card_layout.setSpacing(14)

        heading = QLabel("激活此设备")
        heading.setObjectName("licenseHeading")
        subtitle = QLabel("输入管理员签发的激活码，完成一机一码绑定。")
        subtitle.setObjectName("licenseSubtitle")
        subtitle.setWordWrap(True)
        card_layout.addWidget(heading)
        card_layout.addWidget(subtitle)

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
        self.code_input.setPlaceholderText("例如：LIC-ABCD-EFGH-JKLM")
        self.code_input.setClearButtonEnabled(True)
        self.code_input.setMinimumHeight(38)
        self.code_input.setAccessibleName("激活码")
        self.code_input.returnPressed.connect(self._submit)
        code_group.addWidget(code_label)
        code_group.addWidget(self.code_input)
        card_layout.addLayout(code_group)

        advanced_row = QHBoxLayout()
        advanced_row.setSpacing(0)
        advanced_row.addStretch(1)
        self.server_toggle = QToolButton()
        self.server_toggle.setObjectName("licenseAdvanced")
        self.server_toggle.setText("高级设置")
        self.server_toggle.setCheckable(True)
        self.server_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.server_toggle.toggled.connect(self._toggle_advanced)
        advanced_row.addWidget(self.server_toggle)
        card_layout.addLayout(advanced_row)

        self.server_container = QWidget()
        server_layout = QVBoxLayout(self.server_container)
        server_layout.setContentsMargins(0, 0, 0, 0)
        server_layout.setSpacing(6)
        server_label = QLabel("授权服务地址")
        server_label.setObjectName("licenseFieldLabel")
        self.server_input = QLineEdit()
        self.server_input.setPlaceholderText("http://127.0.0.1:8000/api/v1")
        self.server_input.setAccessibleName("授权服务地址")
        self.server_input.returnPressed.connect(self._submit)
        server_layout.addWidget(server_label)
        server_layout.addWidget(self.server_input)
        self.server_container.hide()
        card_layout.addWidget(self.server_container)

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
        self._copy_button.clicked.connect(self._copy_machine_id)
        device_head.addWidget(self._copy_button)
        device_layout.addLayout(device_head)

        self.machine_input = QLineEdit(self._machine_id)
        self.machine_input.setObjectName("licenseDeviceValue")
        self.machine_input.setReadOnly(True)
        self.machine_input.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.machine_input.setAccessibleName("本机设备指纹")
        apply_mono(self.machine_input)
        device_layout.addWidget(self.machine_input)

        device_hint = QLabel("仅用于一机一码绑定，不包含可还原的个人信息。")
        device_hint.setObjectName("licenseDeviceHint")
        device_hint.setWordWrap(True)
        device_layout.addWidget(device_hint)
        card_layout.addWidget(device_card)

        self.error_label = QLabel()
        self.error_label.setObjectName("licenseError")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        card_layout.addWidget(self.error_label)

        divider = QFrame()
        divider.setObjectName("licenseDivider")
        divider.setFixedHeight(1)
        card_layout.addWidget(divider)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer_note = QLabel("启动及每次执行前自动复核")
        footer_note.setObjectName("licenseFooterNote")
        footer_note.setWordWrap(True)
        footer.addWidget(footer_note)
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

    def _toggle_advanced(self, checked: bool) -> None:
        self.server_container.setVisible(checked)
        self.server_toggle.setText("收起高级设置" if checked else "高级设置")
        self.adjustSize()

    def _load_settings(self) -> None:
        code = str(self._settings.value("license/code", "") or "").strip()
        server_url = str(self._settings.value("license/server_url", default_server_url()) or "").strip()
        self.code_input.setText(code)
        self.server_input.setText(server_url or default_server_url())

        default_url = default_server_url().rstrip("/")
        has_custom_server = bool(server_url) and server_url.rstrip("/") != default_url
        self.server_toggle.setChecked(has_custom_server)
        self.server_container.setVisible(has_custom_server)
        self.server_toggle.setText("收起高级设置" if has_custom_server else "高级设置")

        if code:
            self._set_status("检测到已保存的设备授权，正在重新校验…", "busy")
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
        if self._worker is not None and self._worker.isRunning():
            return

        code = self.code_input.text().strip().upper()
        server_url = self.server_input.text().strip().rstrip("/")
        self.code_input.setText(code)
        self.server_input.setText(server_url)
        self.error_label.hide()
        self.error_label.clear()

        if not code:
            self._show_error("请输入激活码")
            self.code_input.setFocus()
            return
        if not server_url:
            self.server_toggle.setChecked(True)
            self._show_error("请输入授权服务地址")
            self.server_input.setFocus()
            return

        self._set_busy(True)
        self._set_status("正在向服务端确认授权…", "busy")
        self._worker = LicenseCheckWorker(
            server_url=server_url,
            activation_code=code,
            parent=self,
        )
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _set_busy(self, busy: bool) -> None:
        self.code_input.setEnabled(not busy)
        self.server_input.setEnabled(not busy)
        self.server_toggle.setEnabled(not busy)
        self.submit_button.setEnabled(not busy)
        self.exit_button.setEnabled(not busy)
        self._copy_button.setEnabled(not busy)
        self.submit_button.setText("正在验证…" if busy else "验证并进入")
        self.setCursor(Qt.CursorShape.BusyCursor if busy else Qt.CursorShape.ArrowCursor)

    def _on_success(self, session: LicenseSession) -> None:
        self.session = session
        self._settings.setValue("license/code", self.code_input.text().strip().upper())
        self._settings.setValue("license/server_url", self.server_input.text().strip())
        self._settings.sync()
        self._set_status("授权通过，正在进入客户端", "success")
        self._set_busy(False)
        self.accept()

    def _on_failure(self, message: str) -> None:
        self._set_busy(False)
        self._set_status("授权未通过", "error")
        self._show_error(message)
        self.code_input.setFocus()
        self.code_input.selectAll()

    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()
        self.adjustSize()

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
        if self._auto_check and not self._auto_check_started and self.code_input.text().strip():
            self._auto_check_started = True
            QTimer.singleShot(250, self._submit)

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
