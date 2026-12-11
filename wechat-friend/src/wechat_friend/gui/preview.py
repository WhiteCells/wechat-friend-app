"""图片预览对话框。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea

from .frameless import FramelessDialog


class ImagePreviewDialog(FramelessDialog):
    """以滚动区域展示原尺寸图片的无边框弹窗。"""

    def __init__(self, image_path: Path, title: str = "预览", parent=None) -> None:
        super().__init__(parent, surface_name="previewWindow", margins=(12, 14, 12, 12), spacing=10)
        self.setObjectName("previewDialog")
        self.setWindowTitle(title)

        heading = QLabel(title)
        heading.setObjectName("dialogTitle")
        heading.setWordWrap(True)
        self.content.addWidget(heading)

        pixmap = QPixmap(str(image_path))
        content = QLabel()
        content.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if pixmap.isNull():
            content.setText(f"无法加载图片：{image_path}")
        else:
            content.setPixmap(pixmap)
            content.setFixedSize(pixmap.size())

        area = QScrollArea()
        area.setObjectName("previewArea")
        area.setWidget(content)
        area.setWidgetResizable(False)
        area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.content.addWidget(area, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        close = QPushButton("关闭")
        close.setObjectName("dialogGhost")
        close.setMinimumWidth(78)
        close.clicked.connect(self.reject)
        footer.addWidget(close)
        self.content.addLayout(footer)

        screen = self.screen() or QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen is not None else None
        max_width = int(available.width() * 0.9) if available is not None else 1200
        max_height = int(available.height() * 0.9) if available is not None else 900
        width = min(max(720, pixmap.width() + 40), max_width)
        height = min(max(480, pixmap.height() + 100), max_height)
        self.resize(width, height)
