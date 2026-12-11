"""截图路径识别的测试（不创建控件，只测纯函数）。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeData, QUrl

from wechat_friend.gui.image_strip import image_paths_from_mime, is_image_path


def test_is_image_path_checks_suffix(tmp_path: Path) -> None:
    assert is_image_path(tmp_path / "a.PNG")
    assert is_image_path(tmp_path / "a.jpeg")
    assert not is_image_path(tmp_path / "a.txt")
    assert not is_image_path(tmp_path / "a")


def test_image_paths_from_mime_filters_local_images(tmp_path: Path) -> None:
    image = tmp_path / "shot.png"
    image.write_bytes(b"x")
    text = tmp_path / "note.txt"
    text.write_text("x", encoding="utf-8")
    missing = tmp_path / "missing.jpg"

    mime = QMimeData()
    mime.setUrls(
        [
            QUrl.fromLocalFile(str(image)),
            QUrl.fromLocalFile(str(text)),
            QUrl.fromLocalFile(str(missing)),
            QUrl("https://example.com/remote.png"),
        ]
    )

    assert image_paths_from_mime(mime) == [image]


def test_image_paths_from_mime_ignores_other_payloads() -> None:
    mime = QMimeData()
    mime.setText("13800138000")
    assert image_paths_from_mime(mime) == []
    assert image_paths_from_mime(None) == []
