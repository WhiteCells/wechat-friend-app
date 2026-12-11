"""上传图片与 OCR 识别结果的本地归档（upload 目录）。"""

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import cv2

from .config import UPLOAD_DIR
from .ocr import PhoneNumber
from .screen import read_image, save_image
from .storage import timestamped_directory

logger = logging.getLogger(__name__)

JSON_NAME = "ocr.json"
TEXT_NAME = "numbers.txt"
ANNOTATED_NAME = "annotated.png"


def save_upload(
    image_path: Path,
    phones: Sequence[PhoneNumber],
    *,
    error: str | None = None,
    root: Path = UPLOAD_DIR,
) -> Path:
    """把上传的图片、识别出的号码、标注图和 JSON 元数据保存到一个时间戳目录。

    返回该目录路径。识别失败（``error`` 非空）时也会保存原图与错误信息，
    方便回溯当时上传了什么。
    """
    image_path = Path(image_path)
    moment = datetime.now()
    directory = timestamped_directory(root, moment)
    copied_image = directory / (image_path.name or "input.png")
    shutil.copy2(image_path, copied_image)

    image = None
    size: dict[str, int] | None = None
    annotation_error: str | None = None
    try:
        image = read_image(copied_image)
        size = {"width": int(image.shape[1]), "height": int(image.shape[0])}
        save_image(_draw_numbers(image, phones), directory / ANNOTATED_NAME)
    except Exception as exc:  # noqa: BLE001 - 标注失败不应影响归档
        annotation_error = f"标注图生成失败：{exc}"
        logger.warning(annotation_error)

    metadata = {
        "source": str(image_path.resolve()),
        "image": copied_image.name,
        "recognized_at": moment.isoformat(timespec="seconds"),
        "count": len(phones),
        "engine": "rapidocr-onnxruntime",
        "image_size": size,
        "numbers": [
            {
                "value": phone.value,
                "raw": phone.raw,
                "score": round(phone.score, 4),
                "box": {
                    "x": phone.box.x,
                    "y": phone.box.y,
                    "width": phone.box.width,
                    "height": phone.box.height,
                },
            }
            for phone in phones
        ],
        "error": error,
        "annotation_error": annotation_error,
    }
    (directory / JSON_NAME).write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (directory / TEXT_NAME).write_text(
        "\n".join(phone.value for phone in phones) + ("\n" if phones else ""),
        encoding="utf-8",
    )
    logger.info("上传与识别结果已保存：%s", directory)
    return directory


def _draw_numbers(image, phones: Sequence[PhoneNumber]):
    canvas = image.copy()
    height, width = canvas.shape[:2]
    color = (0, 200, 0)
    for index, phone in enumerate(phones, start=1):
        box = phone.box
        left = max(0, min(box.left, width - 1))
        top = max(0, min(box.top, height - 1))
        right = max(0, min(box.right, width - 1))
        bottom = max(0, min(box.bottom, height - 1))
        cv2.rectangle(canvas, (left, top), (right, bottom), color, 2)
        label = f"#{index} {phone.value} {phone.score:.2f}"
        label_y = top - 6 if top >= 20 else min(height - 4, bottom + 18)
        cv2.putText(
            canvas,
            label,
            (left, label_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            2,
            cv2.LINE_AA,
        )
    return canvas
