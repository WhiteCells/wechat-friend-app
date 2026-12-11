"""设计令牌：颜色、间距、圆角、字阶、尺寸、动效。

只放纯数据，不依赖 Qt；亮暗两套必须拥有完全相同的键。
QSS 中的占位符统一写作 ``{{token.name}}``，由 theme.styles 渲染。
"""

from __future__ import annotations

from typing import Final

# ---------------------------------------------------------------------------
# 颜色：语义命名，亮暗成对
# ---------------------------------------------------------------------------

LIGHT: Final[dict[str, str]] = {
    # 表面：对齐 Astryx neutral
    "surface.canvas": "#f1f1f1",
    "surface.raised": "#ffffff",
    "surface.sunken": "#ebebeb",
    "surface.inset": "#f7f7f7",
    "surface.overlay": "#ffffff",
    # 描边
    "border.subtle": "rgba(0, 0, 0, 0.08)",
    "border.default": "#e2e2e2",
    "border.strong": "#cfcfcf",
    "border.control": "#8a8a8a",
    # 文本
    "text.primary": "#000000",
    "text.secondary": "#5f5f5f",
    "text.tertiary": "#6b6b6b",
    "text.inverse": "#ffffff",
    # 品牌 / 强调
    "accent.brand": "#1b1b1b",
    "accent.brandHover": "#333333",
    "accent.brandPressed": "#000000",
    # 主按钮
    "action.primaryBg": "#1b1b1b",
    "action.primaryBgHover": "#333333",
    "action.primaryBgPressed": "#000000",
    "action.primaryText": "#ffffff",
    # 次按钮
    "action.secondaryBg": "#ffffff",
    "action.secondaryBgHover": "#f5f5f5",
    "action.secondaryBgPressed": "#ececec",
    "action.secondaryText": "#1b1b1b",
    "action.secondaryBorder": "#d9d9d9",
    "action.secondaryBorderHover": "#b3b3b3",
    # 幽灵按钮
    "action.ghostBgHover": "#ededed",
    "action.ghostBgPressed": "#e3e3e3",
    "action.ghostText": "#5f5f5f",
    # 危险按钮
    "action.dangerBg": "#b3261e",
    "action.dangerBgHover": "#9d201a",
    "action.dangerBgPressed": "#861a15",
    "action.dangerText": "#ffffff",
    # 状态
    "state.success": "#1f7a4d",
    "state.successBg": "#edf7f1",
    "state.danger": "#b3261e",
    "state.dangerBg": "#fdeceb",
    "state.dangerBorder": "#e8b4b0",
    # 选中
    "selection.bg": "#1b1b1b",
    "selection.bgSoft": "#f2f2f2",
    "selection.text": "#ffffff",
    # 禁用
    "disabled.bg": "#f2f2f2",
    "disabled.border": "#e2e2e2",
    "disabled.text": "#7a7a7a",
    # 焦点
    "focus.ring": "#1b1b1b",
    "focus.ringSoft": "#1b1b1b",
    "focus.onAccent": "#ffffff",
    # 输入
    "input.bg": "#ffffff",
    "input.border": "#d9d9d9",
    "input.placeholder": "#6b6b6b",
    # 列表
    "list.itemHover": "#f2f2f2",
    # 菜单 / 提示
    "menu.bg": "#ffffff",
    "tooltip.bg": "#ffffff",
    "tooltip.text": "#000000",
    # 进度
    "progress.track": "#e5e5e5",
    "progress.chunk": "#7a7a7a",
    "progress.text": "#000000",
    # 滚动条
    "scrollbar.handle": "#c7c7c7",
    "scrollbar.handleHover": "#a8a8a8",
    # 状态栏
    "status.bg": "#ffffff",
    "status.text": "#5f5f5f",
    "status.border": "rgba(0, 0, 0, 0.08)",
    # 链接
    "link.text": "#1b1b1b",
    # 授权门禁：对齐管理前端的 Astryx 中性主题
    "license.canvas": "#f1f1f1",
    "license.surface": "#ffffff",
    "license.surfaceMuted": "#f7f7f7",
    "license.border": "rgba(0, 0, 0, 0.08)",
    "license.borderStrong": "#dedede",
    "license.text": "#000000",
    "license.textSecondary": "#5f5f5f",
    "license.textMuted": "#6b6b6b",
    "license.primaryBg": "#1b1b1b",
    "license.primaryBgHover": "#333333",
    "license.primaryBgPressed": "#000000",
    "license.primaryText": "#ffffff",
    "license.inputBg": "#ffffff",
    "license.inputBorder": "#d9d9d9",
    "license.inputBorderHover": "#b3b3b3",
    "license.ghostHover": "#f2f2f2",
    "license.focus": "#1b1b1b",
    "license.success": "#1f7a4d",
    "license.error": "#b3261e",
    "license.errorBg": "#fdeceb",
    "license.errorBorder": "#e8b4b0",
}

DARK: Final[dict[str, str]] = {
    "surface.canvas": "#141414",
    "surface.raised": "#1b1b1b",
    "surface.sunken": "#101010",
    "surface.inset": "#222222",
    "surface.overlay": "#242424",
    "border.subtle": "rgba(255, 255, 255, 0.10)",
    "border.default": "#3a3a3a",
    "border.strong": "#4c4c4c",
    "border.control": "#6b6b6b",
    "text.primary": "#ffffff",
    "text.secondary": "#b3b3b3",
    "text.tertiary": "#a0a0a0",
    "text.inverse": "#111111",
    "accent.brand": "#f1f1f1",
    "accent.brandHover": "#e6e6e6",
    "accent.brandPressed": "#d9d9d9",
    "action.primaryBg": "#f1f1f1",
    "action.primaryBgHover": "#e6e6e6",
    "action.primaryBgPressed": "#d9d9d9",
    "action.primaryText": "#111111",
    "action.secondaryBg": "#242424",
    "action.secondaryBgHover": "#2e2e2e",
    "action.secondaryBgPressed": "#1f1f1f",
    "action.secondaryText": "#ffffff",
    "action.secondaryBorder": "#3a3a3a",
    "action.secondaryBorderHover": "#4c4c4c",
    "action.ghostBgHover": "#262626",
    "action.ghostBgPressed": "#1f1f1f",
    "action.ghostText": "#b3b3b3",
    "action.dangerBg": "#b3261e",
    "action.dangerBgHover": "#9d201a",
    "action.dangerBgPressed": "#861a15",
    "action.dangerText": "#ffffff",
    "state.success": "#6fd0a0",
    "state.successBg": "#152a20",
    "state.danger": "#ff8a80",
    "state.dangerBg": "#3a2222",
    "state.dangerBorder": "#6b3a36",
    "selection.bg": "#f1f1f1",
    "selection.bgSoft": "#2a2a2a",
    "selection.text": "#111111",
    "disabled.bg": "#232323",
    "disabled.border": "#333333",
    "disabled.text": "#8a8a8a",
    "focus.ring": "#f1f1f1",
    "focus.ringSoft": "#f1f1f1",
    "focus.onAccent": "#111111",
    "input.bg": "#1b1b1b",
    "input.border": "#3a3a3a",
    "input.placeholder": "#a0a0a0",
    "list.itemHover": "#262626",
    "menu.bg": "#242424",
    "tooltip.bg": "#242424",
    "tooltip.text": "#ffffff",
    "progress.track": "#7a7a7a",
    "progress.chunk": "#f1f1f1",
    "progress.text": "#000000",
    "scrollbar.handle": "#4a4a4a",
    "scrollbar.handleHover": "#666666",
    "status.bg": "#1b1b1b",
    "status.text": "#b3b3b3",
    "status.border": "#2a2a2a",
    "link.text": "#f1f1f1",
    # 授权门禁：对齐管理前端的 Astryx 中性主题
    "license.canvas": "#141414",
    "license.surface": "#1b1b1b",
    "license.surfaceMuted": "#222222",
    "license.border": "rgba(255, 255, 255, 0.10)",
    "license.borderStrong": "rgba(255, 255, 255, 0.18)",
    "license.text": "#ffffff",
    "license.textSecondary": "#b3b3b3",
    "license.textMuted": "#a0a0a0",
    "license.primaryBg": "#f1f1f1",
    "license.primaryBgHover": "#e6e6e6",
    "license.primaryBgPressed": "#d9d9d9",
    "license.primaryText": "#111111",
    "license.inputBg": "#1b1b1b",
    "license.inputBorder": "#3d3d3d",
    "license.inputBorderHover": "#555555",
    "license.ghostHover": "#262626",
    "license.focus": "#f1f1f1",
    "license.success": "#6fd0a0",
    "license.error": "#ff8a80",
    "license.errorBg": "#3a2222",
    "license.errorBorder": "#6b3a36",
}

COLORS: Final[dict[str, dict[str, str]]] = {"light": LIGHT, "dark": DARK}

# ---------------------------------------------------------------------------
# 间距 / 圆角 / 字阶 / 尺寸（8pt 网格，4 作半步）
# ---------------------------------------------------------------------------

SPACE: Final[dict[str, int]] = {
    "none": 0,
    "xxs": 4,
    "xs": 8,
    "sm": 12,
    "md": 16,
    "lg": 24,
    "xl": 32,
    "xxl": 40,
}

RADIUS: Final[dict[str, int]] = {
    "control": 10,
    "input": 10,
    "card": 12,
    "menu": 8,
    "pill": 999,
}

# 角色 -> (字号 px, 行高 px, 字重)
TYPE: Final[dict[str, tuple[int, int, int]]] = {
    "display": (20, 30, 600),
    "title": (15, 22, 600),
    "body": (13, 20, 400),
    "label": (12, 18, 500),
    "caption": (11, 17, 400),
    "mono": (12, 18, 400),
}

SIZES: Final[dict[str, int]] = {
    "window.minWidth": 1120,
    "window.minHeight": 540,
    "control.height": 32,
    "row.height": 32,
    "icon": 16,
    "icon.large": 20,
    "icon.hero": 24,
    "tile.height": 118,
    "progress.height": 24,
    "statusbar.height": 24,
}

MOTION: Final[dict[str, float | int]] = {
    "hover": 120,
    "press": 90,
    "switch": 180,
    "pressScale": 0.97,
}
