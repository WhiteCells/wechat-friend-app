"""几何类型的单元测试。"""

from __future__ import annotations

from wechat_friend.geometry import Point, Rect


def test_rect_basics() -> None:
    rect = Rect.from_ltrb(10, 20, 110, 70)
    assert (rect.width, rect.height) == (100, 50)
    assert (rect.left, rect.top, rect.right, rect.bottom) == (10, 20, 110, 70)
    assert rect.center == Point(60, 45)
    assert rect.area == 5000
    assert not rect.is_empty


def test_rect_intersect_union() -> None:
    a = Rect(0, 0, 100, 100)
    b = Rect(50, 50, 100, 100)
    assert a.intersects(b)
    assert not a.intersects(Rect(200, 200, 10, 10))
    union = a.union(b)
    assert (union.x, union.y, union.width, union.height) == (0, 0, 150, 150)


def test_rect_clamp_to_bounds() -> None:
    bounds = Rect(0, 0, 1920, 1080)
    clamped = Rect(-50, -80, 200, 200).clamp(bounds)
    assert clamped == Rect(0, 0, 150, 120)
    assert Rect(-500, -500, 10, 10).clamp(bounds).is_empty


def test_rect_translate_and_contains() -> None:
    rect = Rect(10, 10, 20, 20)
    assert rect.translated(5, -5) == Rect(15, 5, 20, 20)
    assert rect.contains(Point(10, 10))
    assert not rect.contains(Point(30, 30))
