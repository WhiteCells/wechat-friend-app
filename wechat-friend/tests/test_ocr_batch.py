"""多图并行识别与归档的测试（OCR 与写盘都用替身，不依赖模型）。"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from wechat_friend import ocr_batch
from wechat_friend.geometry import Rect
from wechat_friend.ocr import PhoneNumber


def _phone(value: str, score: float = 0.9) -> PhoneNumber:
    return PhoneNumber(value=value, raw=f"手机号 {value}", score=score, box=Rect(0, 0, 90, 20))


def _images(tmp_path: Path, count: int = 4) -> list[Path]:
    paths = []
    for index in range(count):
        path = tmp_path / f"shot{index}.png"
        path.write_bytes(b"fake")
        paths.append(path)
    return paths


def test_recognize_images_runs_concurrently(tmp_path: Path, monkeypatch) -> None:
    paths = _images(tmp_path)
    lock = threading.Lock()
    active = 0
    peak = 0
    threads: set[str] = set()

    def fake_extract(path):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            threads.add(threading.current_thread().name)
        time.sleep(0.05)
        with lock:
            active -= 1
        return [_phone(f"1380013{Path(path).stem[-1]}000")]

    def fake_save(path, phones, *, error=None):
        return Path(path).with_suffix(".archive")

    monkeypatch.setattr(ocr_batch, "extract_from_file", fake_extract)
    monkeypatch.setattr(ocr_batch, "save_upload", fake_save)

    started: list[Path] = []
    results: list[ocr_batch.ImageOutcome] = []
    outcomes = ocr_batch.recognize_images(
        paths,
        max_workers=4,
        on_start=started.append,
        on_result=results.append,
    )

    assert [outcome.path for outcome in outcomes] == paths
    assert all(outcome.ok for outcome in outcomes)
    assert all(len(outcome.phones) == 1 for outcome in outcomes)
    assert peak >= 2, "多张图片应该同时在识别"
    assert len(threads) >= 2
    assert set(started) == set(paths)
    assert len(results) == len(paths)
    assert all(outcome.directory is not None for outcome in outcomes)


def test_recognize_images_records_failure_and_still_archives(tmp_path: Path, monkeypatch) -> None:
    path = _images(tmp_path, 1)[0]
    saved: list[tuple[Path, tuple[PhoneNumber, ...], str | None]] = []

    def fake_extract(image_path):
        raise RuntimeError("图片损坏")

    def fake_save(image_path, phones, *, error=None):
        saved.append((Path(image_path), tuple(phones), error))
        return Path(image_path).with_suffix(".archive")

    monkeypatch.setattr(ocr_batch, "extract_from_file", fake_extract)
    monkeypatch.setattr(ocr_batch, "save_upload", fake_save)

    outcomes = ocr_batch.recognize_images([path])

    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert not outcome.ok
    assert outcome.error is not None and "识别失败" in outcome.error
    assert outcome.phones == ()
    assert outcome.directory is not None
    assert saved == [(path, (), outcome.error)]


def test_recognize_images_can_skip_archive(tmp_path: Path, monkeypatch) -> None:
    path = _images(tmp_path, 1)[0]
    monkeypatch.setattr(ocr_batch, "extract_from_file", lambda _path: [_phone("13900139000")])

    def fail_save(*_args, **_kwargs):
        raise AssertionError("archive=False 时不应写归档目录")

    monkeypatch.setattr(ocr_batch, "save_upload", fail_save)

    outcomes = ocr_batch.recognize_images([path], archive=False)

    assert outcomes[0].directory is None
    assert outcomes[0].phones[0].value == "13900139000"


def test_recognize_images_dedupes_repeated_paths(tmp_path: Path, monkeypatch) -> None:
    path = _images(tmp_path, 1)[0]
    calls: list[Path] = []

    def fake_extract(image_path):
        calls.append(Path(image_path))
        return [_phone("13700137000")]

    monkeypatch.setattr(ocr_batch, "extract_from_file", fake_extract)
    monkeypatch.setattr(ocr_batch, "save_upload", lambda *_a, **_k: None)

    outcomes = ocr_batch.recognize_images([path, path, Path(str(path))])

    assert len(outcomes) == 1
    assert calls == [path]


def test_recognize_images_without_paths() -> None:
    assert ocr_batch.recognize_images([]) == []


def test_total_phones_counts_all_images(tmp_path: Path, monkeypatch) -> None:
    paths = _images(tmp_path, 2)
    monkeypatch.setattr(
        ocr_batch,
        "extract_from_file",
        lambda path: [_phone("13800138000"), _phone("13900139000")],
    )
    monkeypatch.setattr(ocr_batch, "save_upload", lambda *_a, **_k: None)

    outcomes = ocr_batch.recognize_images(paths, max_workers=1)

    assert ocr_batch.total_phones(outcomes) == 4
