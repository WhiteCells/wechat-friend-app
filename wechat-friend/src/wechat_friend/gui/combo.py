"""自绘下拉框：中性配色 + 细线 chevron，与输入框、按钮保持同一档风格。

原生 ``QComboBox`` 的弹出列表在 Fusion 样式下会沿用系统调色板的 Highlight
（深色底 + 反白字），行高只有 20px，和其余卡片风格不统一。这里：
- 关闭态用 QSS 画扁平描边，箭头改成自绘的细线 chevron；
- 弹出列表换成 ``QListView`` + 自定义 delegate：34px 行高、圆角中性高亮，
  当前项右侧画一个勾，不再使用品牌绿。
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

from .theme.tokens import DARK, LIGHT, RADIUS

ROW_HEIGHT = 34
CHEVRON_HALF_WIDTH = 4.6
CHEVRON_HALF_HEIGHT = 2.7
CHEVRON_OFFSET = 13


class DropdownItemDelegate(QStyledItemDelegate):
    """下拉项：圆角中性高亮，当前项右侧勾选标记。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._dark = False

    def set_dark(self, dark: bool) -> None:
        self._dark = bool(dark)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, ROW_HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:  # noqa: N802 - Qt 命名
        colors = DARK if self._dark else LIGHT
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        row = QRectF(option.rect).adjusted(4, 2, -4, -2)
        radius = float(RADIUS["control"])

        if selected or hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors["surface.sunken"] if selected else colors["action.secondaryBgHover"]))
            painter.drawRoundedRect(row, radius, radius)

        if selected:
            painter.setPen(QPen(QColor(colors["text.primary"]), 1.7))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            tick = QPainterPath()
            tick.moveTo(row.right() - 21, row.center().y() + 0.5)
            tick.lineTo(row.right() - 17.5, row.center().y() + 4)
            tick.lineTo(row.right() - 11, row.center().y() - 4.5)
            painter.drawPath(tick)

        font = QFont(option.font)
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Medium if selected else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(colors["text.primary"]))

        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        right_pad = 26 if selected else 10
        text_rect = QRectF(row.left() + 10, row.top(), max(0.0, row.width() - 10 - right_pad), row.height())
        elided = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)
        painter.restore()


class ModernComboBox(QComboBox):
    """统一风格的只读下拉框：扁平描边 + 自绘 chevron + 中性弹窗列表。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._dark = False
        self._delegate = DropdownItemDelegate(self)
        view = QListView(self)
        view.setObjectName("comboPopup")
        view.setFrameShape(QFrame.Shape.NoFrame)
        view.setUniformItemSizes(True)
        view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        view.setMouseTracking(True)
        view.viewport().setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        view.setItemDelegate(self._delegate)
        self.setView(view)
        self.setItemDelegate(self._delegate)
        self.setMouseTracking(True)

    def set_dark(self, dark: bool) -> None:
        self._dark = bool(dark)
        self._delegate.set_dark(dark)
        self.view().viewport().update()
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
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        center_x = self.width() - CHEVRON_OFFSET
        center_y = self.height() / 2
        chevron = QPainterPath()
        chevron.moveTo(center_x - CHEVRON_HALF_WIDTH, center_y - CHEVRON_HALF_HEIGHT)
        chevron.lineTo(center_x, center_y + CHEVRON_HALF_HEIGHT)
        chevron.lineTo(center_x + CHEVRON_HALF_WIDTH, center_y - CHEVRON_HALF_HEIGHT)
        painter.drawPath(chevron)

    def wheelEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        # 只读下拉框不需要用滚轮误改选项，滚轮交给父级滚动。
        event.ignore()
