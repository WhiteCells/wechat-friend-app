"""无边框的消息、警告与确认弹窗。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from .frameless import FramelessDialog


class MessageDialog(FramelessDialog):
    """替代 QMessageBox，统一无边框视觉并固定按钮顺序。"""

    def __init__(
        self,
        parent,
        *,
        title: str,
        message: str,
        level: str = "info",
        confirm_text: str = "知道了",
        cancel_text: str | None = None,
    ) -> None:
        super().__init__(parent, surface_name="dialogWindow")
        self.setObjectName("messageDialog")
        self.setWindowTitle(title)
        self.setFixedWidth(480)

        header = QHBoxLayout()
        header.setSpacing(10)
        badge = QLabel("?" if cancel_text else ("!" if level in {"warning", "error"} else "i"))
        badge.setObjectName("dialogBadge")
        badge.setProperty("level", level)
        badge.setFixedSize(32, 32)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(badge)
        heading = QLabel(title)
        heading.setObjectName("dialogTitle")
        heading.setWordWrap(True)
        header.addWidget(heading, 1)
        self.content.addLayout(header)

        body = QLabel(message)
        body.setObjectName("dialogBody")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.content.addWidget(body)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        if cancel_text:
            cancel = QPushButton(cancel_text)
            cancel.setObjectName("dialogGhost")
            cancel.setMinimumWidth(78)
            cancel.clicked.connect(self.reject)
            buttons.addWidget(cancel)
            self._cancel_button = cancel
        else:
            self._cancel_button = None

        confirm = QPushButton(confirm_text)
        confirm.setObjectName("dialogPrimary")
        confirm.setMinimumWidth(104)
        confirm.setDefault(not cancel_text)
        confirm.clicked.connect(self.accept)
        buttons.addWidget(confirm)
        self.content.addLayout(buttons)

        if self._cancel_button is not None:
            self._cancel_button.setDefault(True)

        self.adjustSize()

    @classmethod
    def show_info(cls, parent, title: str, message: str) -> None:
        cls(parent, title=title, message=message, level="info").exec()

    @classmethod
    def show_warning(cls, parent, title: str, message: str) -> None:
        cls(parent, title=title, message=message, level="warning").exec()

    @classmethod
    def show_error(cls, parent, title: str, message: str) -> None:
        cls(parent, title=title, message=message, level="error").exec()

    @classmethod
    def ask(
        cls,
        parent,
        title: str,
        message: str,
        *,
        confirm_text: str = "确认",
        cancel_text: str = "取消",
    ) -> bool:
        dialog = cls(
            parent,
            title=title,
            message=message,
            level="question",
            confirm_text=confirm_text,
            cancel_text=cancel_text,
        )
        return dialog.exec() == cls.DialogCode.Accepted


__all__ = ["MessageDialog"]
