"""颜色计算：WCAG 相对亮度与对比度，供测试与运行时校验。"""

from __future__ import annotations


def _channel(value: int) -> float:
    channel = value / 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    """返回 sRGB 颜色的相对亮度（0～1）。"""
    value = hex_color.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError(f"无效颜色：{hex_color!r}")
    red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def contrast_ratio(foreground: str, background: str) -> float:
    """返回前景色与背景色的 WCAG 对比度（1～21）。"""
    first = relative_luminance(foreground)
    second = relative_luminance(background)
    high, low = max(first, second), min(first, second)
    return (high + 0.05) / (low + 0.05)
