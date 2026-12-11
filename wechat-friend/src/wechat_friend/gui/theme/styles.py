"""由令牌渲染 QSS。

模板中的占位符写作 ``{{semantic.token}}``，禁止出现裸色值；
渲染失败会立刻抛出 KeyError，避免主题缺键悄悄退化。
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from .qss import QSS
from .tokens import DARK, LIGHT, RADIUS, SPACE, TYPE

_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}")


def _mapping(dark: bool) -> dict[str, str]:
    mapping: dict[str, str] = dict(DARK if dark else LIGHT)
    for name, value in SPACE.items():
        mapping[f"space.{name}"] = f"{value}px"
    for name, value in RADIUS.items():
        mapping[f"radius.{name}"] = f"{value}px"
    for name, (size, line, weight) in TYPE.items():
        mapping[f"type.{name}.size"] = f"{size}px"
        mapping[f"type.{name}.line"] = f"{line}px"
        mapping[f"type.{name}.weight"] = str(weight)
    return mapping


def _render(template: str, mapping: Mapping[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        try:
            return mapping[key]
        except KeyError as error:
            raise KeyError(f"QSS 使用了未定义的令牌：{key}") from error

    return _PLACEHOLDER.sub(replace, template)


def build_stylesheet(dark: bool) -> str:
    """返回完整 QSS；所有色值/尺寸均来自令牌。"""
    return _render(QSS, _mapping(dark))
