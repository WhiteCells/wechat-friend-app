"""基于 OCR 的电话号码识别。"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .geometry import Rect

logger = logging.getLogger(__name__)

# 中国大陆手机号：1 开头，第二位 3-9，共 11 位。
_MOBILE_PATTERN = re.compile(r"(?:86)?(1[3-9]\d{9})")
_FULL_WIDTH_DIGITS = str.maketrans("０１２３４５６７８９", "0123456789")
# OCR 常见的字符混淆，仅在候选数字串中替换后再校验，降低误判。
_CONFUSIONS = str.maketrans(
    {
        "O": "0",
        "o": "0",
        "〇": "0",
        "D": "0",
        "I": "1",
        "l": "1",
        "|": "1",
        "i": "1",
        "Z": "2",
        "z": "2",
        "S": "5",
        "s": "5",
        "B": "8",
        "G": "6",
    }
)
_SEPARATORS = re.compile(r"[\s\-－—_()（）\[\]{}·.．,，/+]+")

_engine: Any | None = None
# 多张图片并行识别时会同时调用 get_engine，加锁避免重复加载模型。
_engine_lock = threading.Lock()


def get_engine() -> Any:
    """惰性加载 RapidOCR（模型随包附带，无需联网），线程安全。

    引擎只读使用（调用时不传 kwargs），onnxruntime 的 ``InferenceSession.Run``
    支持多线程并发推理，因此同一个引擎实例可以被多个识别线程共享。
    """
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                from rapidocr_onnxruntime import RapidOCR

                logging.getLogger("RapidOCR").setLevel(logging.ERROR)
                logger.info("正在加载 OCR 引擎…")
                _engine = RapidOCR()
                logger.info("OCR 引擎加载完成")
    return _engine


@dataclass(frozen=True, slots=True)
class PhoneNumber:
    value: str
    raw: str
    score: float
    box: Rect

    def describe(self) -> str:
        return f"{self.value}（置信度 {self.score:.2f}，原文 {self.raw!r}）"

    def __str__(self) -> str:
        return self.value


def normalize_phone(text: str) -> str | None:
    """从一段 OCR 文本中提取并规范化手机号；无法识别时返回 None。"""
    if not text:
        return None
    candidate = text.translate(_FULL_WIDTH_DIGITS).translate(_CONFUSIONS)
    candidate = _SEPARATORS.sub("", candidate)
    match = _MOBILE_PATTERN.search(candidate)
    return match.group(1) if match else None


def _box_origin(box: Any) -> Rect:
    points = np.asarray(box, dtype=float).reshape(-1, 2)
    left, top = points[:, 0].min(), points[:, 1].min()
    right, bottom = points[:, 0].max(), points[:, 1].max()
    return Rect.from_ltrb(round(left), round(top), round(right), round(bottom))


def find_text_boxes(
    image: np.ndarray,
    needle: str,
    *,
    min_score: float = 0.5,
) -> list[Rect]:
    """在图片中查找包含指定文本的 OCR 文本块，返回图像本地坐标，按阅读顺序排序。"""
    engine = get_engine()
    result, _ = engine(image)
    needle = needle.strip().lower()
    if not needle:
        return []
    boxes: list[Rect] = []
    for box, text, score in result or []:
        if float(score) < min_score:
            continue
        if needle not in str(text).lower():
            continue
        boxes.append(_box_origin(box))
    return sorted(boxes, key=lambda rect: (rect.top, rect.left))


def extract_phone_numbers(
    image: np.ndarray | str | Path,
    *,
    min_score: float = 0.5,
) -> list[PhoneNumber]:
    """识别图片中的所有手机号，按阅读顺序去重返回。"""
    engine = get_engine()
    result, _ = engine(image)
    found: dict[str, PhoneNumber] = {}
    for item in result or []:
        box, text, score = item
        if float(score) < min_score:
            continue
        value = normalize_phone(str(text))
        if value is None:
            continue
        existing = found.get(value)
        if existing is None or float(score) > existing.score:
            found[value] = PhoneNumber(
                value=value,
                raw=str(text),
                score=float(score),
                box=_box_origin(box),
            )
        elif existing is not None:
            continue
    ordered = sorted(found.values(), key=lambda phone: (phone.box.top, phone.box.left))
    logger.info("识别到 %d 个手机号：%s", len(ordered), "、".join(p.value for p in ordered))
    return ordered


def extract_from_file(path: Path, *, min_score: float = 0.5) -> list[PhoneNumber]:
    from .screen import read_image

    return extract_phone_numbers(read_image(path), min_score=min_score)
