"""焦点可见性：鼠标点击不显示焦点环，键盘导航才显示。

QSS 没有 :focus-visible，这里用应用级事件过滤器写入动态属性
``focusVisible``，由 QSS 的 ``[focusVisible="true"]`` 选择器消费。
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import QApplication, QWidget

PROPERTY = "focusVisible"
_FILTER_NAME = "FocusVisibilityFilter"
_KEYBOARD_REASONS = frozenset(
    {
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
    }
)


class FocusVisibleFilter(QObject):
    """只给键盘焦点打标记，鼠标点击与程序化聚焦都不显示环。"""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kind = event.type()
        if kind == QEvent.Type.FocusIn and isinstance(event, QFocusEvent):
            self._mark(watched, event.reason() in _KEYBOARD_REASONS)
        elif kind in (QEvent.Type.FocusOut, QEvent.Type.MouseButtonPress):
            self._mark(watched, False)
        return False

    @staticmethod
    def _mark(watched: QObject, visible: bool) -> None:
        if not isinstance(watched, QWidget):
            return
        if bool(watched.property(PROPERTY)) == visible:
            return
        watched.setProperty(PROPERTY, visible)
        style = watched.style()
        style.unpolish(watched)
        style.polish(watched)
        watched.update()


def install_focus_visibility(app: QApplication) -> None:
    """为应用安装一次焦点过滤器（挂在 app 下，随 app 销毁）。"""
    if app.findChild(FocusVisibleFilter, _FILTER_NAME) is not None:
        return
    event_filter = FocusVisibleFilter(app)
    event_filter.setObjectName(_FILTER_NAME)
    app.installEventFilter(event_filter)
