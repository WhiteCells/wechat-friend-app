"""模板定位的单元测试（合成图像，不依赖真实微信）。"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from wechat_friend.geometry import Point, Rect
from wechat_friend.screen import ScreenMetrics, Snapshot, save_image
from wechat_friend.vision import TemplateMatcher

FULL_HD = Rect(0, 0, 1920, 1080)


def _metrics(dpi: int = 96) -> ScreenMetrics:
    return ScreenMetrics(
        primary_width=1920,
        primary_height=1080,
        virtual_rect=FULL_HD,
        dpi=dpi,
    )


def _snapshot(image: np.ndarray, regions: tuple[Rect, ...] | None = None, dpi: int = 96) -> Snapshot:
    height, width = image.shape[:2]
    return Snapshot(
        image=image,
        origin=Point(0, 0),
        regions=regions or (Rect(0, 0, width, height),),
        windows=(),
        metrics=_metrics(dpi),
    )


def _pattern(width: int = 48, height: int = 32) -> np.ndarray:
    pattern = np.zeros((height, width, 3), dtype=np.uint8)
    pattern[:, :, 0] = np.linspace(10, 240, width, dtype=np.uint8)[None, :]
    pattern[:, :, 1] = np.linspace(240, 20, height, dtype=np.uint8)[:, None]
    pattern[:, :, 2] = 130
    pattern[::7, :, :] = 250
    pattern[:, ::9, 2] = 30
    return pattern


def _background(width: int, height: int, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(190, 250, size=(height, width, 3), dtype=np.uint8)


def _embed(canvas: np.ndarray, patch: np.ndarray, x: int, y: int) -> None:
    canvas[y : y + patch.shape[0], x : x + patch.shape[1]] = patch


def test_locate_exact_template(tmp_path: Path) -> None:
    pattern = _pattern()
    template_path = save_image(pattern, tmp_path / "tpl.png")
    canvas = _background(400, 300)
    _embed(canvas, pattern, 100, 80)

    match = TemplateMatcher().locate(_snapshot(canvas), template_path)

    assert match is not None
    assert match.score > 0.99
    assert match.rect == Rect(100, 80, pattern.shape[1], pattern.shape[0])
    assert match.center == Point(100 + pattern.shape[1] // 2, 80 + pattern.shape[0] // 2)


def test_locate_scaled_ui(tmp_path: Path) -> None:
    """界面缩放 50% 时也能通过多尺度搜索命中。"""
    pattern = _pattern()
    template_path = save_image(pattern, tmp_path / "tpl.png")
    small = cv2.resize(pattern, (24, 16), interpolation=cv2.INTER_AREA)
    canvas = _background(400, 300)
    _embed(canvas, small, 200, 150)

    match = TemplateMatcher().locate(_snapshot(canvas), template_path)

    assert match is not None
    assert match.score > 0.95
    assert match.scale == 0.5
    assert abs(match.rect.x - 200) <= 1
    assert abs(match.rect.y - 150) <= 1


def test_locate_uses_dpi_scale(tmp_path: Path) -> None:
    """150% DPI 下优先用 1.5 倍模板命中。"""
    pattern = _pattern()
    template_path = save_image(pattern, tmp_path / "tpl.png")
    big = cv2.resize(pattern, (72, 48), interpolation=cv2.INTER_LINEAR)
    canvas = _background(500, 400)
    _embed(canvas, big, 120, 90)

    match = TemplateMatcher().locate(_snapshot(canvas, dpi=144), template_path)

    assert match is not None
    assert match.score > 0.95
    assert match.scale == 1.5
    assert abs(match.rect.x - 120) <= 1


def test_locate_respects_regions(tmp_path: Path) -> None:
    pattern = _pattern()
    template_path = save_image(pattern, tmp_path / "tpl.png")
    canvas = _background(700, 300)
    _embed(canvas, pattern, 50, 50)
    _embed(canvas, pattern, 500, 50)
    regions = (Rect(0, 0, 300, 300),)

    match = TemplateMatcher().locate(_snapshot(canvas, regions), template_path)

    assert match is not None
    assert match.rect.x == 50


def test_locate_rejects_unrelated_template(tmp_path: Path) -> None:
    rng = np.random.default_rng(21)
    other = rng.integers(0, 255, size=(40, 40, 3), dtype=np.uint8)
    template_path = save_image(other, tmp_path / "other.png")
    canvas = _background(400, 300, seed=3)

    matcher = TemplateMatcher()
    match = matcher.locate_or_none(_snapshot(canvas), template_path)
    assert match is None


def test_resolve_template_names() -> None:
    from wechat_friend.config import ASSETS_DIR

    assert TemplateMatcher.resolve_template("1.png") == ASSETS_DIR / "1.png"
    absolute = Path("C:/tmp/x.png")
    assert TemplateMatcher.resolve_template(absolute) == absolute
