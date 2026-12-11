"""字体栈、字阶与等宽数字。

QSS 的 font-family 不支持可靠的候选链，因此统一用 QFont.setFamilies；
QSS 只负责字号/字重，避免两套来源打架。
"""

from __future__ import annotations

import contextlib

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QWidget

from .tokens import TYPE

UI_FAMILIES: tuple[str, ...] = (
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "PingFang SC",
    "Noto Sans CJK SC",
    "Segoe UI",
    "Arial",
)

MONO_FAMILIES: tuple[str, ...] = (
    "Cascadia Mono",
    "Consolas",
    "SF Mono",
    "DejaVu Sans Mono",
    "Courier New",
)


def _families(*candidates: str) -> list[str]:
    """优先保留系统真实存在的字体，其余作为回退保留。"""
    installed = set(QFontDatabase.families())
    existing = [name for name in candidates if name in installed]
    missing = [name for name in candidates if name not in installed]
    return existing + missing


def ui_font(role: str = "label") -> QFont:
    size, _line, weight = TYPE[role]
    font = QFont()
    font.setFamilies(_families(*UI_FAMILIES))
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    return font


def mono_font(role: str = "mono") -> QFont:
    size, _line, weight = TYPE[role]
    font = QFont()
    font.setFamilies(_families(*MONO_FAMILIES))
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    _enable_tabular(font)
    return font


def _enable_tabular(font: QFont) -> None:
    """开启 tnum（等宽数字）；旧版本 Qt 忽略即可。"""
    tag = getattr(QFont, "Tag", None)
    setter = getattr(font, "setFeature", None)
    if tag is None or setter is None:
        return
    with contextlib.suppress(TypeError, ValueError):
        setter(tag("tnum"), 1)


def apply_font(widget: QWidget, role: str = "label") -> None:
    widget.setFont(ui_font(role))


def apply_mono(widget: QWidget, role: str = "mono") -> None:
    widget.setFont(mono_font(role))


def line_height(role: str) -> int:
    return TYPE[role][1]
