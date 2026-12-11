"""主题令牌与 QSS 的护栏测试：无 Qt 应用也能跑。"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from wechat_friend.gui.theme.color import contrast_ratio
from wechat_friend.gui.theme.styles import build_stylesheet
from wechat_friend.gui.theme.tokens import DARK, LIGHT, MOTION, RADIUS, SPACE, TYPE
from wechat_friend.gui.theme.typography import MONO_FAMILIES, UI_FAMILIES

THEMES = {"light": LIGHT, "dark": DARK}

# (前景, 背景, 最低对比度)
TEXT_PAIRS = [
    ("text.primary", "surface.raised", 4.5),
    ("text.primary", "surface.canvas", 4.5),
    ("text.primary", "surface.sunken", 4.5),
    ("text.primary", "surface.inset", 4.5),
    ("text.secondary", "surface.raised", 4.5),
    ("text.secondary", "surface.canvas", 4.5),
    ("text.secondary", "surface.inset", 4.5),
    ("text.tertiary", "surface.raised", 4.5),
    ("text.tertiary", "surface.canvas", 4.5),
    ("text.tertiary", "surface.inset", 4.5),
    ("action.primaryText", "action.primaryBg", 4.5),
    ("action.primaryText", "action.primaryBgHover", 4.5),
    ("action.primaryText", "action.primaryBgPressed", 4.5),
    ("action.dangerText", "action.dangerBg", 4.5),
    ("action.dangerText", "action.dangerBgHover", 4.5),
    ("action.dangerText", "action.dangerBgPressed", 4.5),
    ("selection.text", "selection.bg", 4.5),
    # 反相勾选框：勾号用画布底色，压在 text.primary 填充上
    ("surface.canvas", "text.primary", 4.5),
    ("state.success", "surface.raised", 4.5),
    ("state.danger", "surface.raised", 4.5),
    ("state.danger", "state.dangerBg", 4.5),
    ("input.placeholder", "input.bg", 4.5),
    ("progress.text", "progress.chunk", 4.5),
    ("progress.text", "progress.track", 4.5),
    ("disabled.text", "disabled.bg", 3.0),
    ("focus.ring", "surface.raised", 3.0),
    ("focus.onAccent", "action.primaryBg", 3.0),
    ("selection.bg", "surface.raised", 3.0),
    ("border.control", "input.bg", 2.99),
    # 授权门禁沿用前端中性主题，文字与操作仍需满足正文对比度
    ("license.text", "license.surface", 4.5),
    ("license.textSecondary", "license.surface", 4.5),
    ("license.textMuted", "license.surface", 4.5),
    ("license.textSecondary", "license.surfaceMuted", 4.5),
    ("license.textMuted", "license.surfaceMuted", 4.5),
    ("license.primaryText", "license.primaryBg", 4.5),
    ("license.error", "license.errorBg", 4.5),
    # 按钮统一用浅色描边，只要求可见、不抢眼
    ("action.secondaryBorder", "surface.raised", 1.3),
]

HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}\b")
PLACEHOLDER = re.compile(r"\{\{[^}]+\}\}")
EMOJI_RANGES = ((0x1F300, 0x1FAFF), (0x2600, 0x27BF))


def _gui_files() -> list[Path]:
    root = Path(__file__).resolve().parents[1] / "src" / "wechat_friend" / "gui"
    return sorted(root.rglob("*.py"))


@pytest.mark.parametrize("name", sorted(THEMES))
def test_light_and_dark_shapes_match(name: str) -> None:
    assert set(THEMES[name]) == set(LIGHT) == set(DARK)


@pytest.mark.parametrize("name", sorted(THEMES))
@pytest.mark.parametrize(("foreground", "background", "minimum"), TEXT_PAIRS)
def test_contrast(name: str, foreground: str, background: str, minimum: float) -> None:
    ratio = contrast_ratio(THEMES[name][foreground], THEMES[name][background])
    assert ratio >= minimum, f"{name}: {foreground} on {background} = {ratio:.2f} < {minimum}"


def test_stylesheet_renders_for_both_themes() -> None:
    for dark in (False, True):
        stylesheet = build_stylesheet(dark)
        assert stylesheet.strip()
        assert not PLACEHOLDER.search(stylesheet), "QSS 里还有未替换的令牌"
        assert len(stylesheet) > 3000


def test_styles_have_no_hardcoded_colors() -> None:
    theme_dir = Path(build_stylesheet.__code__.co_filename).parent
    for name in ("styles.py", "qss.py"):
        source = (theme_dir / name).read_text(encoding="utf-8")
        matched = HEX_COLOR.findall(source)
        assert not matched, f"{name} 出现裸色值：{matched[:5]}"


def test_spacing_and_radius_follow_grid() -> None:
    assert all(value % 4 == 0 for value in SPACE.values())
    assert RADIUS["control"] == 10
    assert RADIUS["card"] == 12


def test_type_scale_matches_spec() -> None:
    assert [TYPE[role][0] for role in ("display", "title", "body", "label", "caption")] == [20, 15, 13, 12, 11]
    for size, line, weight in TYPE.values():
        assert 1.45 <= line / size <= 1.55, f"{size}/{line} 行高不是 1.5×"
        assert 400 <= weight <= 600


def test_font_fallback_chains() -> None:
    assert UI_FAMILIES[0] == "Microsoft YaHei UI"
    assert "Microsoft YaHei" in UI_FAMILIES
    assert "Segoe UI" in UI_FAMILIES
    assert "Cascadia Mono" in MONO_FAMILIES
    assert "Consolas" in MONO_FAMILIES


def test_motion_tokens() -> None:
    assert MOTION["hover"] == 120
    assert MOTION["press"] == 90
    assert MOTION["switch"] == 180
    assert MOTION["pressScale"] == pytest.approx(0.97)


def test_focus_only_for_keyboard() -> None:
    qss_path = Path(build_stylesheet.__code__.co_filename).parent / "qss.py"
    for number, line in enumerate(qss_path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if ":focus" not in stripped:
            continue
        assert 'focusVisible="true"' in stripped, f"qss.py:{number} 焦点规则未限定键盘：{stripped}"
    stylesheet = build_stylesheet(False)
    assert "{{focus.ring}}" not in stylesheet


def test_gui_has_no_emoji() -> None:
    offenders: list[str] = []
    for path in _gui_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for char in line:
                code = ord(char)
                if any(low <= code <= high for low, high in EMOJI_RANGES):
                    offenders.append(f"{path.name}:{number} U+{code:04X}")
    assert not offenders, f"发现 emoji：{offenders[:5]}"
