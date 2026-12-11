"""客户端统一的无边框弹窗基类。"""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QDialog, QFrame, QVBoxLayout


class FramelessDialog(QDialog):
    """无系统标题栏、透明外圈、支持拖动和自动居中的模态弹窗。"""

    def __init__(
        self,
        parent=None,
        *,
        surface_name: str,
        margins: tuple[int, int, int, int] = (24, 22, 24, 20),
        spacing: int = 14,
    ) -> None:
        super().__init__(parent)
        self._drag_offset: QPoint | None = None
        self._centered = False
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.surface = QFrame()
        self.surface.setObjectName(surface_name)
        self.surface.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer.addWidget(self.surface)

        self.content = QVBoxLayout(self.surface)
        self.content.setContentsMargins(*margins)
        self.content.setSpacing(spacing)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().showEvent(event)
        if not self._centered:
            parent = self.parentWidget()
            if parent is not None and parent.isVisible():
                geometry = parent.window().frameGeometry()
                self.move(geometry.center() - self.rect().center())
            else:
                screen = self.screen()
                if screen is not None:
                    self.move(screen.availableGeometry().center() - self.rect().center())
            self._centered = True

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
