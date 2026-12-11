"""由令牌生成 QPalette，保证原生控件与 QSS 使用同一套语义色。"""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from .tokens import DARK, LIGHT


def build_palette(dark: bool) -> QPalette:
    """返回与当前主题匹配的调色板。"""
    colors = DARK if dark else LIGHT
    palette = QPalette()

    def put(role: QPalette.ColorRole, token: str) -> None:
        palette.setColor(role, QColor(colors[token]))

    put(QPalette.ColorRole.Window, "surface.canvas")
    put(QPalette.ColorRole.WindowText, "text.primary")
    put(QPalette.ColorRole.Base, "input.bg")
    put(QPalette.ColorRole.AlternateBase, "surface.sunken")
    put(QPalette.ColorRole.ToolTipBase, "tooltip.bg")
    put(QPalette.ColorRole.ToolTipText, "tooltip.text")
    put(QPalette.ColorRole.Text, "text.primary")
    put(QPalette.ColorRole.Button, "action.secondaryBg")
    put(QPalette.ColorRole.ButtonText, "action.secondaryText")
    put(QPalette.ColorRole.BrightText, "text.inverse")
    put(QPalette.ColorRole.PlaceholderText, "input.placeholder")
    put(QPalette.ColorRole.Highlight, "selection.bg")
    put(QPalette.ColorRole.HighlightedText, "selection.text")
    put(QPalette.ColorRole.Link, "link.text")
    put(QPalette.ColorRole.Light, "border.subtle")
    put(QPalette.ColorRole.Midlight, "border.default")
    put(QPalette.ColorRole.Mid, "border.control")
    put(QPalette.ColorRole.Dark, "border.strong")
    put(QPalette.ColorRole.Shadow, "border.default")

    accent = getattr(QPalette.ColorRole, "Accent", None)
    if accent is not None:
        put(accent, "accent.brand")

    disabled = QPalette.ColorGroup.Disabled
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
        palette.setColor(disabled, role, QColor(colors["disabled.text"]))
    for role, token in (
        (QPalette.ColorRole.Button, "disabled.bg"),
        (QPalette.ColorRole.Base, "surface.sunken"),
        (QPalette.ColorRole.Highlight, "disabled.bg"),
        (QPalette.ColorRole.HighlightedText, "disabled.text"),
    ):
        palette.setColor(disabled, role, QColor(colors[token]))
    return palette
