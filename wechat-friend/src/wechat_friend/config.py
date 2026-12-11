"""项目常量与流程步骤定义。"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path


def _bundle_root() -> Path:
    """只读资源目录：开发时是项目根目录，PyInstaller 打包后是解压目录。"""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parents[2]


def _data_root() -> Path:
    """可写数据目录：开发时是项目根目录，打包后是 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


PROJECT_ROOT = _data_root()
BUNDLE_ROOT = _bundle_root()
ASSETS_DIR = BUNDLE_ROOT / "assets"
SCREENSHOT_DIR = PROJECT_ROOT / "screenshot"
UPLOAD_DIR = PROJECT_ROOT / "upload"
PREVIEW_PATH = PROJECT_ROOT / "preview.png"
# 应用 / 托盘图标（矢量图，按需渲染成多档尺寸）
APP_ICON_PATH = ASSETS_DIR / "icons" / "app.svg"
# 应用 / 托盘图标（矢量图，按需渲染成多档尺寸）
APP_ICON_PATH = ASSETS_DIR / "icons" / "app.svg"

# README 约定输入为 assets/input.png，实际素材也可能是 jpg，按优先级探测。
INPUT_IMAGE_CANDIDATES: tuple[Path, ...] = tuple(
    ASSETS_DIR / name for name in ("input.png", "input.jpg", "input.jpeg", "input.webp")
)

# 模板匹配的可接受分数；低于该值视为未找到。实测命中约为 1.0，误匹配通常低于 0.7。
MATCH_THRESHOLD = 0.85
# 高置信度：达到后不再尝试其它缩放比例，直接返回。
HIGH_CONFIDENCE = 0.95

# 每一步点击后等待界面动画/加载的时间（秒）。
DEFAULT_SETTLE_SECONDS = 1.0
# 找不到模板时的重试间隔与单步超时。
DEFAULT_RETRY_INTERVAL = 0.5
DEFAULT_STEP_TIMEOUT = 12.0

WINDOW_HINT_MAIN = "main"
WINDOW_HINT_DIALOG = "dialog"
# 「添加朋友」搜索窗口（第 3～6 步）
WINDOW_HINT_ADD_FRIEND = "add_friend"
# 「申请添加朋友」好友申请窗口（第 7～10 步）
WINDOW_HINT_REQUEST = "request"

ACTION_CLICK = "click"
ACTION_CLICK_AND_PASTE = "click_and_paste"
ACTION_CLICK_AND_MESSAGE = "click_and_message"
ACTION_CLICK_AND_REMARK = "click_and_remark"
ACTION_CLICK_AND_TAGS = "click_and_tags"

# 备注、标签输入行相对于模板底部的偏移（100% 缩放下的像素），运行时按 DPI 缩放。
REMARK_FIELD_OFFSET = 18
TAG_FIELD_OFFSET = 18
TAG_SUGGESTION_MIN_GAP = 60

# 第 1 步兜底：微信窄窗口/新版本会把「消息」图标换成双气泡样式，模板可能匹配不到。
# 该偏移是窗口左上角到第一个导航图标中心的距离（96 DPI），运行时按 DPI 缩放。
NAV_CHAT_FALLBACK_OFFSET = (31, 112)


@dataclass(frozen=True, slots=True)
class Step:
    """流程中的单个步骤：截屏 -> 模板定位 -> 点击（可选粘贴）。"""

    index: int
    name: str
    template: str
    action: str = ACTION_CLICK
    window: str = WINDOW_HINT_MAIN
    settle: float = DEFAULT_SETTLE_SECONDS
    # 第 3 步依赖第 2 步弹出的“+”菜单，重新激活主窗口可能让菜单消失，因此不激活。
    activate: bool = True
    # 模板连续匹配失败时的固定点击位置（窗口内偏移，96 DPI）；用于样式会变化的图标。
    fallback_offset: tuple[int, int] | None = None
    # 同一控件的其它外观（例如输入框聚焦/未聚焦两种样式），按顺序作为备用模板尝试。
    alternates: tuple[str, ...] = ()

    @property
    def template_path(self) -> Path:
        return ASSETS_DIR / self.template

    @property
    def requires_phone(self) -> bool:
        return self.action == ACTION_CLICK_AND_PASTE


# README 中的十步流程，顺序即执行顺序。
STEPS: tuple[Step, ...] = (
    Step(
        1,
        "点击消息",
        "1.png",
        window=WINDOW_HINT_MAIN,
        settle=0.8,
        fallback_offset=NAV_CHAT_FALLBACK_OFFSET,
        # 四种完整图标状态：1.png 选中无红点、1_1.png 选中带红点、
        # 1_2.png 未选中无红点、1_3.png 未选中带红点；
        # 1_core.png 只取绿色气泡左下局部，避开任意红点/数字角标，兜底角标状态。
        alternates=("1_core.png", "1_1.png", "1_2.png", "1_3.png"),
    ),
    Step(2, "点击添加", "2.png", window=WINDOW_HINT_MAIN, settle=1.0),
    Step(3, "点击添加朋友", "3.png", window=WINDOW_HINT_MAIN, settle=1.5, activate=False),
    Step(
        4,
        "点击搜索框并输入电话",
        "4.png",
        action=ACTION_CLICK_AND_PASTE,
        window=WINDOW_HINT_ADD_FRIEND,
        settle=1.0,
        # 连续添加时搜索框会保持聚焦（绿色高亮/光标），此时用聚焦态模板。
        alternates=("4_2.png",),
    ),
    Step(5, "点击搜索", "5.png", window=WINDOW_HINT_ADD_FRIEND, settle=2.0),
    Step(6, "点击添加到通讯录", "6.png", window=WINDOW_HINT_ADD_FRIEND, settle=2.0),
    Step(
        7,
        "填写好友申请信息",
        "7.png",
        action=ACTION_CLICK_AND_MESSAGE,
        window=WINDOW_HINT_REQUEST,
        settle=1.2,
    ),
    # 第 8～10 步紧跟在同一弹窗/浮层内，重新激活主弹窗会让“标签”浮层消失。
    Step(
        8,
        "填写备注",
        "8.png",
        action=ACTION_CLICK_AND_REMARK,
        window=WINDOW_HINT_REQUEST,
        settle=1.0,
        activate=False,
    ),
    Step(
        9,
        "添加标签",
        "9.png",
        action=ACTION_CLICK_AND_TAGS,
        window=WINDOW_HINT_REQUEST,
        settle=1.0,
        activate=False,
    ),
    Step(10, "点击确定发送", "10.png", window=WINDOW_HINT_REQUEST, settle=1.0, activate=False),
)

STEP_BY_INDEX: dict[int, Step] = {step.index: step for step in STEPS}


def template_names() -> tuple[str, ...]:
    """所有模板名（含备用外观），用于定位自检。"""
    names: list[str] = []
    for step in STEPS:
        for name in (step.template, *step.alternates):
            if name not in names:
                names.append(name)
    return tuple(names)


def find_input_image(explicit: Path | None = None) -> Path | None:
    """返回用于识别的截图文件：显式指定优先，否则按候选列表探测。"""
    if explicit is not None:
        return explicit if explicit.is_file() else None
    for candidate in INPUT_IMAGE_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None
