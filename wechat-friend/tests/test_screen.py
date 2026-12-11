"""屏幕信息与图像读写的测试。"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from wechat_friend.geometry import Rect
from wechat_friend.screen import ScreenMetrics, read_image, save_image


def test_save_and_read_unicode_path(tmp_path: Path) -> None:
    image = np.random.default_rng(1).integers(0, 255, size=(40, 60, 3), dtype=np.uint8)
    path = tmp_path / "中文 目录" / "截图.png"
    saved = save_image(image, path)

    assert saved == path
    assert path.is_file()
    loaded = read_image(path)
    assert loaded.shape == image.shape
    assert np.array_equal(loaded, image)


def test_screen_metrics_scale_and_describe() -> None:
    metrics = ScreenMetrics(
        primary_width=2560,
        primary_height=1440,
        virtual_rect=Rect(0, 0, 3840, 1440),
        dpi=144,
    )
    assert metrics.scale == 1.5
    assert metrics.ppi == 144
    description = metrics.describe()
    assert "2560x1440" in description
    assert "150%" in description
