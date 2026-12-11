"""电话号码识别与规范化的测试。"""

from __future__ import annotations

import pytest

from wechat_friend.config import find_input_image
from wechat_friend.ocr import extract_phone_numbers, normalize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("15927426133", "15927426133"),
        ("手机号：136 6718 8693", "13667188693"),
        ("+86 188-7248-8765", "18872488765"),
        ("8613871141868", "13871141868"),
        ("1８８７２４８８７６５", "18872488765"),  # 全角数字
        ("l8827O7l2l2", "18827071212"),  # OCR 常见混淆
        ("12月3日呼出3秒", None),
        ("12345678901", None),
        ("", None),
    ],
)
def test_normalize_phone(raw: str, expected: str | None) -> None:
    assert normalize_phone(raw) == expected


def test_extract_from_sample_image() -> None:
    """真实 OCR 冒烟测试：assets/input.jpg 中含有 10 个手机号。"""
    image_path = find_input_image()
    assert image_path is not None
    phones = extract_phone_numbers(image_path)
    values = [phone.value for phone in phones]
    assert "15927426133" in values
    assert "13429809250" in values
    assert len(values) == len(set(values))


def test_extract_accepts_array() -> None:
    from wechat_friend.screen import read_image

    image_path = find_input_image()
    assert image_path is not None
    phones = extract_phone_numbers(read_image(image_path))
    assert phones
    assert all(len(phone.value) == 11 for phone in phones)
