"""upload 归档功能的测试。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np

from wechat_friend.geometry import Rect
from wechat_friend.ocr import PhoneNumber
from wechat_friend.screen import read_image, save_image
from wechat_friend.upload import save_upload


def _phone(value: str = "13800138000") -> PhoneNumber:
    return PhoneNumber(
        value=value,
        raw=f"手机号 {value}",
        score=0.987,
        box=Rect(10, 20, 120, 30),
    )


def _image(tmp_path: Path) -> Path:
    image = np.full((80, 200, 3), 245, dtype=np.uint8)
    image[20:50, 10:130] = 0
    return save_image(image, tmp_path / "截图 input.png")


def test_save_upload_archives_image_and_results(tmp_path: Path) -> None:
    source = _image(tmp_path)
    phone = _phone()
    root = tmp_path / "upload"

    directory = save_upload(source, [phone], root=root)

    assert directory.parent == root
    copied = directory / source.name
    assert copied.is_file()
    assert np.array_equal(read_image(copied), read_image(source))

    metadata = json.loads((directory / "ocr.json").read_text(encoding="utf-8"))
    assert metadata["count"] == 1
    assert metadata["image"] == source.name
    assert metadata["source"] == str(source.resolve())
    assert metadata["numbers"][0]["value"] == phone.value
    assert metadata["numbers"][0]["raw"] == phone.raw
    assert metadata["numbers"][0]["score"] == 0.987
    assert metadata["numbers"][0]["box"] == {"x": 10, "y": 20, "width": 120, "height": 30}
    assert metadata["image_size"] == {"width": 200, "height": 80}
    assert metadata["error"] is None

    assert (directory / "numbers.txt").read_text(encoding="utf-8") == "13800138000\n"
    annotated = directory / "annotated.png"
    assert annotated.is_file()
    assert read_image(annotated).shape == (80, 200, 3)


def test_save_upload_keeps_error_case(tmp_path: Path) -> None:
    source = _image(tmp_path)
    directory = save_upload(source, [], error="识别失败：测试", root=tmp_path / "upload")

    metadata = json.loads((directory / "ocr.json").read_text(encoding="utf-8"))
    assert metadata["count"] == 0
    assert metadata["numbers"] == []
    assert metadata["error"] == "识别失败：测试"
    assert (directory / "numbers.txt").read_text(encoding="utf-8") == ""
    assert (directory / "annotated.png").is_file()


def test_save_upload_directories_are_unique(tmp_path: Path, monkeypatch) -> None:
    import wechat_friend.upload as upload_module

    class FixedDateTime:
        @classmethod
        def now(cls) -> datetime:
            return datetime(2026, 12, 8, 10, 48, 55)

    monkeypatch.setattr(upload_module, "datetime", FixedDateTime)
    source = _image(tmp_path)
    root = tmp_path / "upload"
    first = save_upload(source, [_phone()], root=root)
    second = save_upload(source, [_phone()], root=root)

    assert first.name == "2026_12_08_10_48_55"
    assert second.name == "2026_12_08_10_48_55_2"


def test_save_upload_handles_multiple_numbers(tmp_path: Path) -> None:
    source = _image(tmp_path)
    phones = [_phone("13800138000"), _phone("13900139000")]
    directory = save_upload(source, phones, root=tmp_path / "upload")

    assert (directory / "numbers.txt").read_text(encoding="utf-8") == "13800138000\n13900139000\n"
    assert json.loads((directory / "ocr.json").read_text(encoding="utf-8"))["count"] == 2
