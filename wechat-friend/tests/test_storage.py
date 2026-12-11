"""时间戳目录的并发安全性测试。"""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

import wechat_friend.storage as storage_module
from wechat_friend.storage import timestamped_directory


def test_timestamped_directory_is_thread_safe(tmp_path: Path, monkeypatch) -> None:
    class FixedDateTime:
        @classmethod
        def now(cls) -> datetime:
            return datetime(2026, 12, 9, 10, 15, 12)

    monkeypatch.setattr(storage_module, "datetime", FixedDateTime)
    created: list[Path] = []
    errors: list[BaseException] = []
    barrier = threading.Barrier(8)

    def create() -> None:
        try:
            barrier.wait()
            created.append(timestamped_directory(tmp_path))
        except BaseException as error:  # noqa: BLE001 - 线程里的异常要带回主线程
            errors.append(error)

    threads = [threading.Thread(target=create) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    names = sorted(path.name for path in created)
    assert names[0] == "2026_12_09_10_15_12"
    assert len(set(names)) == 8
    assert all(path.is_dir() for path in created)


def test_timestamped_directory_suffix_and_serial(tmp_path: Path, monkeypatch) -> None:
    class FixedDateTime:
        @classmethod
        def now(cls) -> datetime:
            return datetime(2026, 12, 9, 10, 15, 12)

    monkeypatch.setattr(storage_module, "datetime", FixedDateTime)

    first = timestamped_directory(tmp_path, suffix="_dryrun")
    second = timestamped_directory(tmp_path, suffix="_dryrun")

    assert first.name == "2026_12_09_10_15_12_dryrun"
    assert second.name == "2026_12_09_10_15_12_dryrun_2"
