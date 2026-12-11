"""把 ``assets/icons/app.svg`` 渲染成 Windows exe 图标 ``build/app.ico``。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402 - 先设置 Qt 平台再导入
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SVG_PATH = ROOT / "assets" / "icons" / "app.svg"
BUILD_DIR = ROOT / "build"
ICO_PATH = BUILD_DIR / "app.ico"
SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def render(size: int, renderer: QSvgRenderer) -> Image.Image:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    png_path = BUILD_DIR / f"app-{size}.png"
    if not image.save(str(png_path)):
        raise SystemExit(f"图标渲染失败：{png_path}")
    return Image.open(png_path).convert("RGBA")


def main() -> None:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)  # noqa: F841 - Qt 渲染需要应用实例
    renderer = QSvgRenderer(str(SVG_PATH))
    if not renderer.isValid():
        raise SystemExit(f"无法解析图标：{SVG_PATH}")

    images = {size: render(size, renderer) for size in SIZES}
    base = images[max(SIZES)]
    base.save(ICO_PATH, format="ICO", sizes=[(size, size) for size in SIZES])
    print(f"已生成 {ICO_PATH}（{', '.join(f'{size}px' for size in SIZES)}）")


if __name__ == "__main__":
    main()
