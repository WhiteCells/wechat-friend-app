"""多图识别结果合并的测试（不依赖 Qt）。"""

from __future__ import annotations

from pathlib import Path

from wechat_friend.geometry import Rect
from wechat_friend.gui.phones import (
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_RUNNING,
    PhoneEntry,
    SourceImage,
    merge_results,
)
from wechat_friend.ocr import PhoneNumber


def _phone(value: str, score: float = 0.9, top: int = 0) -> PhoneNumber:
    return PhoneNumber(value=value, raw=f"手机号 {value}", score=score, box=Rect(10, top, 90, 20))


def test_merge_dedupes_across_images_and_keeps_sources() -> None:
    merged = merge_results(
        [
            (1, [_phone("13800138000"), _phone("13900139000")]),
            (2, [_phone("13900139000"), _phone("13700137000")]),
        ]
    )

    assert [entry.value for entry in merged] == ["13800138000", "13900139000", "13700137000"]
    shared = merged[1]
    assert isinstance(shared, PhoneEntry)
    assert shared.sources == (1, 2)
    assert shared.source_label == "图 1、2"
    assert merged[0].source_label == "图 1"
    assert merged[2].source_label == "图 2"


def test_merge_keeps_highest_score_and_first_raw_text() -> None:
    merged = merge_results(
        [
            (1, [_phone("13800138000", 0.81)]),
            (2, [_phone("13800138000", 0.97)]),
        ]
    )

    assert len(merged) == 1
    assert merged[0].score == 0.97
    assert merged[0].raw == "手机号 13800138000"


def test_merge_is_empty_without_results() -> None:
    assert merge_results([]) == []
    assert merge_results([(1, [])]) == []


def test_merge_does_not_repeat_source_for_duplicate_within_one_image() -> None:
    merged = merge_results([(1, [_phone("13800138000"), _phone("13800138000")])])

    assert len(merged) == 1
    assert merged[0].sources == (1,)


def test_source_image_status_text(tmp_path: Path) -> None:
    image = SourceImage(path=tmp_path / "a.png")
    assert image.status_text == "待识别"

    image.status = STATUS_RUNNING
    assert image.status_text == "识别中…"

    image.status = STATUS_DONE
    image.count = 12
    assert image.status_text == "12 个号码"
    image.count = 0
    assert image.status_text == "未识别到号码"

    image.status = STATUS_FAILED
    assert image.status_text == "识别失败"
