"""多张截图并行识别与归档。

一次选择多张通讯录 / 通话记录截图时，把每张图交给线程池同时识别，
谁先完成谁先回调，界面可以逐张刷新进度。OCR 引擎是只读共享的
（见 :func:`wechat_friend.ocr.get_engine`），因此并发调用是安全的。
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from .ocr import PhoneNumber, extract_from_file
from .upload import save_upload

logger = logging.getLogger(__name__)

DEFAULT_MAX_WORKERS = 4


@dataclass(frozen=True, slots=True)
class ImageOutcome:
    """单张图片的识别结果（可能带错误）。"""

    path: Path
    phones: tuple[PhoneNumber, ...] = ()
    directory: Path | None = None
    error: str | None = None
    archive_error: str | None = None
    elapsed: float = 0.0

    @property
    def ok(self) -> bool:
        return self.error is None


def _process(
    path: Path,
    archive: bool,
    on_start: Callable[[Path], None] | None,
) -> ImageOutcome:
    if on_start is not None:
        on_start(path)
    started = time.perf_counter()
    phones: tuple[PhoneNumber, ...] = ()
    error: str | None = None
    try:
        phones = tuple(extract_from_file(path))
    except Exception as exc:  # noqa: BLE001 - 需要把错误反馈到界面
        error = f"识别失败：{exc}"
        logger.exception("识别失败：%s", path)

    directory: Path | None = None
    archive_error: str | None = None
    if archive:
        try:
            directory = save_upload(path, phones, error=error)
        except Exception as exc:  # noqa: BLE001 - 归档失败不影响识别结果
            archive_error = f"识别结果归档失败：{exc}"
            logger.exception("识别结果归档失败：%s", path)

    elapsed = time.perf_counter() - started
    logger.info(
        "识别 %s：%d 个号码，用时 %.1fs%s",
        path.name,
        len(phones),
        elapsed,
        "（失败）" if error else "",
    )
    return ImageOutcome(
        path=path,
        phones=phones,
        directory=directory,
        error=error,
        archive_error=archive_error,
        elapsed=elapsed,
    )


def recognize_images(
    paths: Iterable[Path],
    *,
    archive: bool = True,
    max_workers: int = DEFAULT_MAX_WORKERS,
    on_start: Callable[[Path], None] | None = None,
    on_result: Callable[[ImageOutcome], None] | None = None,
) -> list[ImageOutcome]:
    """并行识别多张图片，返回与输入顺序一致的识别结果。

    ``on_start`` 在该图片的识别任务真正开始时调用，``on_result`` 在任意一张
    完成时调用（都在识别线程里，界面层需要转成 Qt 信号再更新控件）。
    重复的路径只识别一次。
    """
    unique: list[Path] = []
    seen: set[Path] = set()
    for raw in paths:
        path = Path(raw)
        if path in seen:
            continue
        seen.add(path)
        unique.append(path)
    if not unique:
        return []

    workers = max(1, min(int(max_workers), len(unique)))
    outcomes: dict[Path, ImageOutcome] = {}
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ocr") as pool:
        futures = {pool.submit(_process, path, archive, on_start): path for path in unique}
        for future in as_completed(futures):
            path = futures[future]
            try:
                outcome = future.result()
            except Exception as exc:  # noqa: BLE001 - 保证每张图都有结果
                logger.exception("识别任务异常：%s", path)
                outcome = ImageOutcome(path=path, error=f"识别失败：{exc}")
            outcomes[outcome.path] = outcome
            if on_result is not None:
                on_result(outcome)
    return [outcomes[path] for path in unique if path in outcomes]


def total_phones(outcomes: Sequence[ImageOutcome]) -> int:
    """一批识别结果里的号码总数（未去重）。"""
    return sum(len(outcome.phones) for outcome in outcomes)
