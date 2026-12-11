"""基于 OpenCV 模板匹配的界面元素定位。"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .config import (
    ASSETS_DIR,
    HIGH_CONFIDENCE,
    MATCH_THRESHOLD,
    PREVIEW_PATH,
    template_names,
)
from .geometry import Point, Rect
from .screen import ScreenCapturer, Snapshot, read_image, save_image

logger = logging.getLogger(__name__)

# 优先尝试的缩放比例（相对模板原始尺寸）；屏幕缩放已由 metrics.scale 折算。
_SCALE_FACTORS: tuple[float, ...] = (1.0, 0.95, 1.05, 0.9, 1.1, 1.25, 1.5, 0.85, 0.75, 1.75, 2.0, 0.65, 0.5)
_SWEEP_SCALES: tuple[float, ...] = tuple(round(0.5 + 0.05 * i, 2) for i in range(31))


@dataclass(frozen=True, slots=True)
class Match:
    template: str
    score: float
    scale: float
    rect: Rect

    @property
    def center(self) -> Point:
        return self.rect.center

    def describe(self) -> str:
        return f"{self.template} 置信度 {self.score:.3f}（缩放 {self.scale:.2f}）→ {self.rect}，点击 {self.center}"


class TemplateMatcher:
    """在截图的微信窗口区域内寻找模板，返回绝对坐标。"""

    def __init__(
        self,
        threshold: float = MATCH_THRESHOLD,
        high_confidence: float = HIGH_CONFIDENCE,
    ) -> None:
        self.threshold = threshold
        self.high_confidence = high_confidence
        self._cache: dict[tuple[str, int], np.ndarray] = {}

    def _template(self, path: Path, scale: float) -> np.ndarray:
        key = (str(path), int(round(scale * 1000)))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        template = self._load(path)
        if abs(scale - 1.0) > 1e-3:
            height = max(1, int(round(template.shape[0] * scale)))
            width = max(1, int(round(template.shape[1] * scale)))
            interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
            template = cv2.resize(template, (width, height), interpolation=interpolation)
        self._cache[key] = template
        return template

    @staticmethod
    def _load(path: Path) -> np.ndarray:
        template = read_image(path)
        if template.size == 0:
            raise ValueError(f"模板为空：{path}")
        return template

    def scales_for(self, base_scale: float) -> list[float]:
        scales: list[float] = []
        for factor in _SCALE_FACTORS:
            scale = round(base_scale * factor, 3)
            if 0.4 <= scale <= 2.5 and scale not in scales:
                scales.append(scale)
        return scales

    def locate(
        self,
        snapshot: Snapshot,
        template: Path | str,
        *,
        threshold: float | None = None,
    ) -> Match | None:
        """返回最佳候选（可能低于阈值），由调用方决定是否接受。"""
        path = self.resolve_template(template)
        threshold = self.threshold if threshold is None else threshold
        base_scale = snapshot.metrics.scale
        best = self._search(snapshot, path, self.scales_for(base_scale))
        if best is not None and best.score >= max(threshold, self.high_confidence):
            return best
        # 兜底：按固定步长全量扫描，兼容模板来源缩放比未知的情况。
        fallback = self._search(snapshot, path, list(_SWEEP_SCALES))
        if fallback is not None and (best is None or fallback.score > best.score):
            best = fallback
        return best

    def locate_or_none(self, snapshot: Snapshot, template: Path | str) -> Match | None:
        match = self.locate(snapshot, template)
        return match if match is not None and match.score >= self.threshold else None

    @staticmethod
    def resolve_template(template: Path | str) -> Path:
        path = Path(template)
        if path.is_absolute() or path.parent != Path("."):
            return path
        return ASSETS_DIR / path

    def _search(self, snapshot: Snapshot, path: Path, scales: list[float]) -> Match | None:
        best_score = -1.0
        best: Match | None = None
        for region in snapshot.regions:
            crop = snapshot.crop(region)
            if crop.size == 0:
                continue
            for scale in scales:
                template = self._template(path, scale)
                if template.shape[0] > crop.shape[0] or template.shape[1] > crop.shape[1]:
                    continue
                result = cv2.matchTemplate(crop, template, cv2.TM_CCOEFF_NORMED)
                _, max_value, _, max_location = cv2.minMaxLoc(result)
                if max_value <= best_score:
                    continue
                height, width = template.shape[:2]
                best_score = float(max_value)
                best = Match(
                    template=path.name,
                    score=float(max_value),
                    scale=scale,
                    rect=Rect(
                        x=region.x + int(max_location[0]),
                        y=region.y + int(max_location[1]),
                        width=width,
                        height=height,
                    ),
                )
            if best is not None and best.score >= self.high_confidence:
                return best
        return best


def draw_matches(snapshot: Snapshot, matches: dict[str, Match | None], path: Path) -> Path:
    """生成带标注的调试图，坐标转换为图像本地坐标。"""
    canvas = snapshot.image.copy()
    for name, match in matches.items():
        if match is None:
            continue
        rect = match.rect.translated(-snapshot.origin.x, -snapshot.origin.y)
        color = (0, 200, 0) if match.score >= MATCH_THRESHOLD else (0, 165, 255)
        cv2.rectangle(canvas, (rect.left, rect.top), (rect.right - 1, rect.bottom - 1), color, 2)
        label = f"{name} {match.score:.2f}"
        cv2.putText(
            canvas,
            label,
            (rect.left, max(12, rect.top - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1,
            cv2.LINE_AA,
        )
    return save_image(canvas, path)


def locate_all(
    matcher: TemplateMatcher,
    snapshot: Snapshot,
    templates: tuple[str, ...] = template_names(),
) -> dict[str, Match | None]:
    return {name: matcher.locate(snapshot, name) for name in templates}


def format_matches(snapshot: Snapshot, matches: dict[str, Match | None]) -> str:
    lines = [f"截图：{snapshot.describe()}，画布 {snapshot.image.shape[1]}x{snapshot.image.shape[0]}"]
    for name, match in matches.items():
        if match is None:
            lines.append(f"  {name}: 未匹配")
        else:
            lines.append(f"  {match.describe()}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="对当前屏幕执行微信模板定位（不点击）")
    parser.add_argument(
        "--template",
        action="append",
        default=None,
        help="模板文件名或路径，可重复；默认检查 assets/1.png ~ 10.png",
    )
    parser.add_argument("--threshold", type=float, default=MATCH_THRESHOLD, help="匹配阈值")
    parser.add_argument("--screen", action="store_true", help="不限制微信窗口，直接搜索整个屏幕")
    parser.add_argument("--save", type=Path, default=PREVIEW_PATH, help="调试图保存路径")
    parser.add_argument("--capture", type=Path, default=None, help="额外保存原始截图")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    capturer = ScreenCapturer()
    snapshot = capturer.capture_screen() if args.screen else capturer.capture()
    if args.capture is not None:
        snapshot.save(args.capture)
        logger.info("原始截图已保存：%s", args.capture)

    matcher = TemplateMatcher(threshold=args.threshold)
    templates = tuple(args.template) if args.template else template_names()
    matches = locate_all(matcher, snapshot, templates)
    print(format_matches(snapshot, matches))
    draw_matches(snapshot, matches, args.save)
    print(f"调试图已保存：{args.save}")
    found = sum(1 for match in matches.values() if match and match.score >= args.threshold)
    return 0 if found else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
