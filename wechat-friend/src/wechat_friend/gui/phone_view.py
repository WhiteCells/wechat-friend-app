"""手机号列表：自绘勾选框与来源标记。

原生 ``QListWidget`` 勾选后会整行反色（绿底白字），在多图识别结果里既刺眼
又难判断"哪些号码会被执行"。这里改成自绘，而且只用中性色：勾选行不加任何
彩色底，靠一个"反相"勾选框（浅色主题深框、深色主题浅框）和字重区分，
文字始终保持正常前景色；右侧显示来源图片与置信度。
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

from .phones import PhoneEntry
from .theme.tokens import DARK, LIGHT, RADIUS

CHECK_BOX_SIZE = 15.0
ROW_HEIGHT = 38


class PhoneRowDelegate(QStyledItemDelegate):
    """绘制一行号码：勾选框 + 号码 + 来源 / 置信度。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._dark = False

    def set_dark(self, dark: bool) -> None:
        self._dark = bool(dark)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:  # noqa: N802 - Qt 命名
        return QSize(0, ROW_HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:  # noqa: N802 - Qt 命名
        entry: PhoneEntry | None = index.data(Qt.ItemDataRole.UserRole)
        if entry is None:
            super().paint(painter, option, index)
            return

        colors = DARK if self._dark else LIGHT
        checked = _is_checked(index.data(Qt.ItemDataRole.CheckStateRole))
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        row = QRectF(option.rect).adjusted(1, 2, -1, -2)
        radius = float(RADIUS["control"])

        if hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors["list.itemHover"]))
            painter.drawRoundedRect(row, radius, radius)

        if focused:
            painter.setPen(QPen(QColor(colors["border.strong"]), 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(row.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

        box = QRectF(
            row.left() + 8,
            row.center().y() - CHECK_BOX_SIZE / 2,
            CHECK_BOX_SIZE,
            CHECK_BOX_SIZE,
        )
        if checked:
            # 反相勾选框：深色主题用浅框、浅色主题用深框，勾号取画布底色。
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors["text.primary"]))
            painter.drawRoundedRect(box, 4, 4)
            painter.setPen(QPen(QColor(colors["surface.canvas"]), 1.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            tick = QPainterPath()
            tick.moveTo(box.left() + 3.6, box.center().y() + 0.2)
            tick.lineTo(box.left() + 6.1, box.bottom() - 4.3)
            tick.lineTo(box.right() - 3.0, box.top() + 4.3)
            painter.drawPath(tick)
        else:
            painter.setPen(QPen(QColor(colors["border.strong"]), 1.2))
            painter.setBrush(QColor(colors["surface.raised"]))
            painter.drawRoundedRect(box.adjusted(0.6, 0.6, -0.6, -0.6), 4, 4)

        value_font = QFont(option.font)
        value_font.setPixelSize(12)
        value_font.setWeight(QFont.Weight.DemiBold if checked else QFont.Weight.Normal)
        meta_font = QFont(option.font)
        meta_font.setPixelSize(10)

        meta = entry.detail
        meta_width = QFontMetrics(meta_font).horizontalAdvance(meta)
        text_left = box.right() + 10
        text_right = row.right() - 8 - meta_width - 8
        text_rect = QRectF(text_left, row.top(), max(0.0, text_right - text_left), row.height())

        painter.setFont(value_font)
        painter.setPen(QColor(colors["text.primary"]))
        elided = QFontMetrics(value_font).elidedText(
            entry.value,
            Qt.TextElideMode.ElideRight,
            int(text_rect.width()),
        )
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided,
        )

        painter.setFont(meta_font)
        painter.setPen(QColor(colors["text.tertiary"]))
        painter.drawText(
            QRectF(row.right() - 8 - meta_width, row.top(), meta_width, row.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            meta,
        )
        painter.restore()

    def editorEvent(self, event, model, option, index) -> bool:  # noqa: N802 - Qt 命名
        """整行都可以点击切换勾选，不再依赖原生指示器的小方块。"""
        kind = event.type()
        if kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            if option.rect.contains(event.position().toPoint()):
                _toggle(model, index)
                return True
        elif kind == QEvent.Type.KeyPress and event.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
        ):
            _toggle(model, index)
            return True
        return False


def _is_checked(value) -> bool:
    return value in (Qt.CheckState.Checked, Qt.CheckState.Checked.value)


def _toggle(model, index) -> None:
    state = (
        Qt.CheckState.Unchecked
        if _is_checked(index.data(Qt.ItemDataRole.CheckStateRole))
        else Qt.CheckState.Checked
    )
    model.setData(index, state, Qt.ItemDataRole.CheckStateRole)


class PhoneListWidget(QListWidget):
    """多图识别结果列表，勾选态自绘、默认全部勾选。"""

    toggled = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._delegate = PhoneRowDelegate(self)
        self.setItemDelegate(self._delegate)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.itemChanged.connect(lambda _item: self.toggled.emit())

    # ------------------------------------------------------------------
    # 数据
    # ------------------------------------------------------------------

    def set_dark(self, dark: bool) -> None:
        self._delegate.set_dark(dark)
        self.viewport().update()

    def set_entries(self, entries: Sequence[PhoneEntry], *, preserve_unchecked: bool = True) -> None:
        """整体替换列表；默认保留用户已取消勾选的号码。"""
        unchecked = self.unchecked_values() if preserve_unchecked else set()
        self.blockSignals(True)
        try:
            self.clear()
            for entry in entries:
                item = QListWidgetItem(entry.value)
                item.setData(Qt.ItemDataRole.UserRole, entry)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable
                )
                item.setCheckState(Qt.CheckState.Unchecked if entry.value in unchecked else Qt.CheckState.Checked)
                item.setToolTip(entry.tooltip)
                self.addItem(item)
        finally:
            self.blockSignals(False)
        self.toggled.emit()

    def entries(self) -> list[PhoneEntry]:
        result: list[PhoneEntry] = []
        for row in range(self.count()):
            entry = self.item(row).data(Qt.ItemDataRole.UserRole)
            if entry is not None:
                result.append(entry)
        return result

    def checked_values(self) -> list[str]:
        values: list[str] = []
        for row in range(self.count()):
            item = self.item(row)
            if item.checkState() == Qt.CheckState.Checked:
                values.append(item.text())
        return values

    def unchecked_values(self) -> set[str]:
        values: set[str] = set()
        for row in range(self.count()):
            item = self.item(row)
            if item.checkState() != Qt.CheckState.Checked:
                values.add(item.text())
        return values

    def checked_count(self) -> int:
        return len(self.checked_values())

    def set_all_checked(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        self.blockSignals(True)
        try:
            for row in range(self.count()):
                self.item(row).setCheckState(state)
        finally:
            self.blockSignals(False)
        self.toggled.emit()
