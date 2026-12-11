"""分钟输入框：扁平描边 + 自绘上下 chevron，和下拉框、输入框同一档风格。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractSpinBox, QSpinBox

from .theme.tokens import DARK, LIGHT

ARROW_ZONE = 20
ARROW_HALF_WIDTH = 3.4
ARROW_HALF_HEIGHT = 1.9
ARROW_GAP = 4.0


class MinuteSpinBox(QSpinBox):
    """只输入分钟数的紧凑数字框（范围 1～240）。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._dark = False
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.setRange(1, 240)
        self.setSuffix(" 分钟")
        self.setFixedSize(88, 26)
        self.setMouseTracking(True)

    def set_dark(self, dark: bool) -> None:
        self._dark = bool(dark)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        super().paintEvent(event)
        colors = DARK if self._dark else LIGHT
        if not self.isEnabled():
            color = QColor(colors["disabled.text"])
        elif self.underMouse():
            color = QColor(colors["text.secondary"])
        else:
            color = QColor(colors["text.tertiary"])

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(color, 1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        center_x = self.width() - 10
        middle = self.height() / 2
        self._draw_chevron(painter, center_x, middle - ARROW_GAP, up=True)
        self._draw_chevron(painter, center_x, middle + ARROW_GAP, up=False)

    def _draw_chevron(self, painter: QPainter, center_x: float, center_y: float, *, up: bool) -> None:
        path = QPainterPath()
        if up:
            path.moveTo(center_x - ARROW_HALF_WIDTH, center_y + ARROW_HALF_HEIGHT)
            path.lineTo(center_x, center_y - ARROW_HALF_HEIGHT)
            path.lineTo(center_x + ARROW_HALF_WIDTH, center_y + ARROW_HALF_HEIGHT)
        else:
            path.moveTo(center_x - ARROW_HALF_WIDTH, center_y - ARROW_HALF_HEIGHT)
            path.lineTo(center_x, center_y + ARROW_HALF_HEIGHT)
            path.lineTo(center_x + ARROW_HALF_WIDTH, center_y - ARROW_HALF_HEIGHT)
        painter.drawPath(path)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        """右侧上下两个箭头区域直接加减，不依赖原生按钮。"""
        if event.button() == Qt.MouseButton.LeftButton and event.position().x() >= self.width() - ARROW_ZONE:
            if event.position().y() < self.height() / 2:
                self.stepUp()
            else:
                self.stepDown()
            event.accept()
            return
        super().mousePressEvent(event)
