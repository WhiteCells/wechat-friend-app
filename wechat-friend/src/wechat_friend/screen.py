"""屏幕截图与显示器信息。"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import ImageGrab

from . import win32
from .geometry import Point, Rect
from .window import WindowInfo, WindowService


@dataclass(frozen=True, slots=True)
class ScreenMetrics:
    """显示器信息：分辨率为物理像素，缩放为 DPI / 96。"""

    primary_width: int
    primary_height: int
    virtual_rect: Rect
    dpi: int

    @property
    def scale(self) -> float:
        return self.dpi / 96.0

    @property
    def ppi(self) -> int:
        """像素密度（每英寸像素数），与 DPI 等价。"""
        return self.dpi

    def describe(self) -> str:
        virtual = (
            f"{self.virtual_rect.width}x{self.virtual_rect.height} @({self.virtual_rect.x},{self.virtual_rect.y})"
        )
        return (
            f"{self.primary_width}x{self.primary_height} px，"
            f"DPI {self.dpi}（缩放 {self.scale:.0%}），虚拟桌面 {virtual}"
        )


def read_metrics() -> ScreenMetrics:
    return ScreenMetrics(
        primary_width=win32.user32.GetSystemMetrics(0),
        primary_height=win32.user32.GetSystemMetrics(1),
        virtual_rect=win32.virtual_screen_rect(),
        dpi=win32.system_dpi(),
    )


@dataclass(frozen=True, slots=True)
class Snapshot:
    """一次截图：整幅图像 + 该图像左上角的绝对屏幕坐标 + 可搜索的微信窗口区域。"""

    image: np.ndarray
    origin: Point
    regions: tuple[Rect, ...]
    windows: tuple[WindowInfo, ...]
    metrics: ScreenMetrics
    captured_at: datetime = field(default_factory=datetime.now)

    @property
    def bounds(self) -> Rect:
        return Rect(self.origin.x, self.origin.y, self.image.shape[1], self.image.shape[0])

    def crop(self, rect: Rect) -> np.ndarray:
        """按绝对坐标裁剪图像。"""
        local = rect.clamp(self.bounds)
        x0 = local.left - self.origin.x
        y0 = local.top - self.origin.y
        return self.image[y0 : y0 + local.height, x0 : x0 + local.width]

    def save(self, path: Path) -> Path:
        return save_image(self.image, path)

    def describe(self) -> str:
        if not self.windows:
            return f"全屏 {self.image.shape[1]}x{self.image.shape[0]}"
        names = "、".join(window.title or window.process_name for window in self.windows)
        return f"微信窗口 {names}"


def save_image(image: np.ndarray, path: Path) -> Path:
    """支持中文路径的 PNG/JPEG 写入。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower() or ".png"
    ok, buffer = cv2.imencode(suffix, image)
    if not ok:
        raise OSError(f"图像编码失败：{path}")
    buffer.tofile(str(path))
    return path


def read_image(path: Path) -> np.ndarray:
    """支持中文路径的图像读取（BGR）。"""
    data = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise OSError(f"无法读取图片：{path}")
    return image


class ScreenCapturer:
    """截取微信窗口区域；没有微信窗口时退化为全屏截图。"""

    def __init__(self, window_service: WindowService | None = None) -> None:
        # 必须在任何截图 / 坐标计算之前声明 DPI 感知，否则高缩放屏幕下坐标会错位。
        win32.enable_dpi_awareness()
        self._windows = window_service or WindowService()
        self._metrics = read_metrics()

    @property
    def metrics(self) -> ScreenMetrics:
        return self._metrics

    def refresh_metrics(self) -> ScreenMetrics:
        self._metrics = read_metrics()
        return self._metrics

    def capture(self) -> Snapshot:
        all_windows = self._windows.discover()
        windows = tuple(window for window in all_windows if window.usable)
        if not windows and all_windows and self._windows.restore_all():
            # 微信被最小化或隐藏到托盘时，交给微信自身机制恢复（隐藏窗口直接 Show 会白屏）。
            for _ in range(10):
                time.sleep(0.35)
                windows = tuple(window for window in self._windows.discover() if window.usable)
                if windows:
                    break
        screen = win32.virtual_screen_rect()
        if windows:
            target = windows[0].rect
            for window in windows[1:]:
                target = target.union(window.rect)
            target = target.clamp(screen)
            regions = tuple(window.rect for window in windows)
        else:
            target = screen
            regions = (screen,)

        pil_image = ImageGrab.grab(
            bbox=(target.left, target.top, target.right, target.bottom),
            all_screens=True,
        )
        rgb = np.asarray(pil_image, dtype=np.uint8)
        image = np.ascontiguousarray(rgb[:, :, ::-1])
        return Snapshot(
            image=image,
            origin=Point(target.x, target.y),
            regions=regions,
            windows=windows,
            metrics=self._metrics,
        )

    def capture_screen(self) -> Snapshot:
        """整块虚拟桌面截图（用于调试与全屏定位）。"""
        screen = win32.virtual_screen_rect()
        pil_image = ImageGrab.grab(
            bbox=(screen.left, screen.top, screen.right, screen.bottom),
            all_screens=True,
        )
        rgb = np.asarray(pil_image, dtype=np.uint8)
        image = np.ascontiguousarray(rgb[:, :, ::-1])
        return Snapshot(
            image=image,
            origin=Point(screen.x, screen.y),
            regions=(screen,),
            windows=tuple(self._windows.list()),
            metrics=self._metrics,
        )
