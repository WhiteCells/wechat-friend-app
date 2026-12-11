"""流程配置的单元测试。"""

from __future__ import annotations

from wechat_friend.config import ASSETS_DIR, STEPS, find_input_image, template_names


def test_ten_steps_in_order() -> None:
    assert [step.index for step in STEPS] == list(range(1, 11))
    assert all(step.template == f"{step.index}.png" for step in STEPS)


def test_templates_exist() -> None:
    for step in STEPS:
        assert step.template_path.is_file(), f"缺少模板 {step.template_path}"


def test_alternate_templates_exist() -> None:
    for step in STEPS:
        for name in step.alternates:
            path = ASSETS_DIR / name
            assert path.is_file(), f"缺少备用模板 {path}"


def test_template_names_include_alternates() -> None:
    names = template_names()
    assert "1.png" in names
    assert "1_core.png" in names
    assert "1_1.png" in names
    assert "1_2.png" in names
    assert "1_3.png" in names
    assert "4.png" in names
    assert "4_2.png" in names
    assert len(names) == len(set(names))


def test_step1_covers_icon_states_and_badge_core() -> None:
    step = next(step for step in STEPS if step.index == 1)
    assert step.template == "1.png"
    assert step.alternates == ("1_core.png", "1_1.png", "1_2.png", "1_3.png")


def test_step_four_pastes_phone() -> None:
    step = next(step for step in STEPS if step.index == 4)
    assert step.requires_phone
    assert sum(step.requires_phone for step in STEPS) == 1


def test_steps_following_popups_do_not_reactivate_windows() -> None:
    inactive = {step.index for step in STEPS if not step.activate}
    assert inactive == {3, 8, 9, 10}


def test_input_image_detected() -> None:
    path = find_input_image()
    assert path is not None
    assert path.is_file()
