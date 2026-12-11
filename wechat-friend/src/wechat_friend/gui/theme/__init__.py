"""主题入口：令牌、调色板、QSS 与字体。"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication

from .color import contrast_ratio, relative_luminance
from .focus import install_focus_visibility
from .palette import build_palette
from .styles import build_stylesheet
from .tokens import COLORS, DARK, LIGHT, MOTION, RADIUS, SIZES, SPACE, TYPE
from .typography import apply_font, apply_mono, mono_font, ui_font

__all__ = [
    "COLORS",
    "DARK",
    "LIGHT",
    "MOTION",
    "RADIUS",
    "SIZES",
    "SPACE",
    "TYPE",
    "apply_font",
    "apply_mono",
    "apply_theme",
    "build_palette",
    "build_stylesheet",
    "contrast_ratio",
    "mono_font",
    "relative_luminance",
    "ui_font",
]


def apply_theme(dark: bool, app: QApplication | None = None) -> None:
    """把主题应用到整个应用，包括无父级的对话框与菜单。"""
    target = app if app is not None else QApplication.instance()
    if target is None:
        return
    install_focus_visibility(target)
    target.setPalette(build_palette(dark))
    target.setStyleSheet(build_stylesheet(dark))
