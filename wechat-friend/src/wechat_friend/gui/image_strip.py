"""多张截图的缩略图条：逐张显示识别状态，可预览、可单张移除。"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFontMetrics, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .phones import STATUS_DONE, SourceImage

TILE_WIDTH = 112
TILE_HEIGHT = 118
IMAGE_WIDTH = 100
IMAGE_HEIGHT = 76
STRIP_HEIGHT = 140
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".webp"})


def is_image_path(path: Path) -> bool:
    """按扩展名判断是否是支持的截图格式。"""
    return path.suffix.lower() in IMAGE_SUFFIXES


def image_paths_from_mime(mime) -> list[Path]:
    """从拖放数据里挑出本地的图片文件。"""
    if mime is None or not mime.hasUrls():
        return []
    paths: list[Path] = []
    for url in mime.urls():
        if not url.isLocalFile():
            continue
        path = Path(url.toLocalFile())
        if path.is_file() and is_image_path(path):
            paths.append(path)
    return paths


class ImageTile(QFrame):
    """一张图片的缩略图卡片：缩略图 + 序号 / 状态 + 移除按钮。"""

    activated = Signal(str)
    removed = Signal(str)

    def __init__(
        self,
        image: SourceImage,
        index: int,
        pixmap: QPixmap | None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._path = str(image.path)
        self.setObjectName("imageTile")
        state = image.status
        if image.status == STATUS_DONE and image.count == 0:
            state = "empty"
        self.setProperty("state", state)
        self.setFixedSize(TILE_WIDTH, TILE_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{image.path}\n{image.status_text}")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        thumb = QLabel()
        thumb.setObjectName("tileImage")
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setFixedSize(IMAGE_WIDTH, IMAGE_HEIGHT)
        thumb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        if pixmap is None or pixmap.isNull():
            thumb.setText("无法预览")
        else:
            thumb.setPixmap(
                pixmap.scaled(
                    IMAGE_WIDTH - 4,
                    IMAGE_HEIGHT - 4,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(thumb)

        caption = QLabel()
        caption.setObjectName("tileCaption")
        caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        caption.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        text = f"#{index} · {image.status_text}"
        caption.setText(font_elide(caption, text))
        caption.setToolTip(text)
        layout.addWidget(caption)

        self._remove = QPushButton("×", self)
        self._remove.setObjectName("tileRemove")
        self._remove.setFixedSize(20, 20)
        self._remove.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove.setToolTip("移除这张图片")
        self._remove.move(TILE_WIDTH - 24, 4)
        self._remove.clicked.connect(lambda: self.removed.emit(self._path))

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self._path)
            event.accept()
            return
        super().mousePressEvent(event)


def font_elide(widget: QWidget, text: str) -> str:
    """按控件当前字体把文字裁到缩略图宽度内。"""
    metrics = QFontMetrics(widget.font())
    return metrics.elidedText(text, Qt.TextElideMode.ElideRight, IMAGE_WIDTH)


class ImageStrip(QScrollArea):
    """虚线框内的横向缩略图条；点空白处选择图片，支持拖入。

    没有图片时整块就是"点击上传"的虚线框，有图片时缩略图排在框内，
    点击框内空白区域仍然可以继续追加图片。
    """

    activated = Signal(str)
    removed = Signal(str)
    dropped = Signal(list)
    clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("imageStrip")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFixedHeight(STRIP_HEIGHT)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAcceptDrops(True)

        self._content = QWidget()
        self._content.setObjectName("stripContent")
        self._layout = QHBoxLayout(self._content)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self._layout.addStretch(1)
        self.setWidget(self._content)
        self.viewport().setAutoFillBackground(False)
        self._content.setAutoFillBackground(False)
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        self.viewport().installEventFilter(self)

        self._pixmaps: dict[Path, QPixmap] = {}

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt 命名
        """点击框内空白处等于"选择图片"；点缩略图仍走预览。"""
        if (
            watched is self.viewport()
            and event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
            and self._tile_at(event.position().toPoint()) is None
        ):
            self.clicked.emit()
            return True
        return super().eventFilter(watched, event)

    def _tile_at(self, position) -> ImageTile | None:
        widget = self.viewport().childAt(position)
        while widget is not None and widget is not self.viewport():
            if isinstance(widget, ImageTile):
                return widget
            widget = widget.parentWidget()
        return None

    def set_images(self, images: Sequence[SourceImage]) -> None:
        bar = self.horizontalScrollBar()
        position = bar.value()
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not images:
            placeholder = QLabel("＋ 点击这里选择截图（可多选）\n也可以把图片直接拖进来")
            placeholder.setObjectName("stripPlaceholder")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._layout.addWidget(placeholder, 1)
            self.setToolTip("")
            return
        for index, image in enumerate(images, start=1):
            tile = ImageTile(image, index, self._pixmap(image.path))
            tile.activated.connect(self.activated)
            tile.removed.connect(self.removed)
            self._layout.addWidget(tile)
        self._layout.addStretch(1)
        bar.setValue(min(position, bar.maximum()))
        self.setToolTip(f"已选择 {len(images)} 张图片")

    def _pixmap(self, path: Path) -> QPixmap:
        pixmap = self._pixmaps.get(path)
        if pixmap is None:
            pixmap = QPixmap(str(path))
            self._pixmaps[path] = pixmap
        return pixmap

    def forget(self, path: Path) -> None:
        self._pixmaps.pop(path, None)

    def wheelEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - delta)
            event.accept()
            return
        super().wheelEvent(event)

    # ------------------------------------------------------------------
    # 拖放导入
    # ------------------------------------------------------------------

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if image_paths_from_mime(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if image_paths_from_mime(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        paths = image_paths_from_mime(event.mimeData())
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self.dropped.emit(paths)
