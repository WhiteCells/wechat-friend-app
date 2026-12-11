"""号码来源的数据模型：已选图片、合并后的号码条目。

这里不依赖 Qt，方便直接单元测试多图结果的合并规则。
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from ..ocr import PhoneNumber

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"

STATUS_TEXT: dict[str, str] = {
    STATUS_PENDING: "待识别",
    STATUS_RUNNING: "识别中…",
    STATUS_DONE: "已完成",
    STATUS_FAILED: "识别失败",
}


@dataclass(slots=True)
class SourceImage:
    """一张已选的截图及其识别状态。"""

    path: Path
    status: str = STATUS_PENDING
    count: int = 0
    error: str = ""

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def status_text(self) -> str:
        if self.status == STATUS_DONE:
            return f"{self.count} 个号码" if self.count else "未识别到号码"
        if self.status == STATUS_FAILED:
            return "识别失败"
        return STATUS_TEXT.get(self.status, "待识别")


@dataclass(frozen=True, slots=True)
class PhoneEntry:
    """列表中展示的一个手机号，可能来自多张图片。"""

    value: str
    sources: tuple[int, ...]
    score: float
    raw: str

    @property
    def source_label(self) -> str:
        return "图 " + "、".join(str(index) for index in self.sources)

    @property
    def detail(self) -> str:
        return f"{self.source_label} · {self.score:.2f}"

    @property
    def tooltip(self) -> str:
        return f"{self.value}\n来源：{self.source_label}\n置信度：{self.score:.2f}\n原文：{self.raw}"


def merge_results(
    results: Iterable[tuple[int, Iterable[PhoneNumber]]],
) -> list[PhoneEntry]:
    """合并多张图片的识别结果。

    ``results`` 的元素是 ``(图片序号, 该图片的号码)``，按图片顺序传入。
    同一个号码只保留一条，来源序号按出现顺序合并，置信度取最高值；
    整体顺序沿用第一次出现的顺序（图片顺序 + 图片内的阅读顺序）。
    """
    merged: dict[str, PhoneEntry] = {}
    order: list[str] = []
    for index, phones in results:
        for phone in phones:
            existing = merged.get(phone.value)
            if existing is None:
                merged[phone.value] = PhoneEntry(
                    value=phone.value,
                    sources=(index,),
                    score=phone.score,
                    raw=phone.raw,
                )
                order.append(phone.value)
                continue
            sources = existing.sources if index in existing.sources else existing.sources + (index,)
            merged[phone.value] = replace(
                existing,
                sources=sources,
                score=max(existing.score, phone.score),
            )
    return [merged[value] for value in order]
