"""应用图标资源的测试：必须是有效的矢量图，而不是程序绘制的位图。"""

from __future__ import annotations

from PySide6.QtSvg import QSvgRenderer

from wechat_friend.config import APP_ICON_PATH


def test_app_icon_is_valid_svg() -> None:
    assert APP_ICON_PATH.is_file(), "缺少应用图标 assets/icons/app.svg"
    renderer = QSvgRenderer(str(APP_ICON_PATH))
    assert renderer.isValid()

    size = renderer.defaultSize()
    assert size.width() >= 64
    assert size.height() >= 64


def test_app_icon_svg_has_vector_shapes() -> None:
    source = APP_ICON_PATH.read_text(encoding="utf-8")
    assert "<svg" in source
    assert "viewBox" in source
    # 至少包含一个圆角底和一个前景图形
    assert "<rect" in source
    assert "<circle" in source or "<path" in source
