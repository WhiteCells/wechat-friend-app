"""主窗口：号码识别、环境信息、流程执行与日志。"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QPainter,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import win32
from ..config import (
    APP_ICON_PATH,
    PREVIEW_PATH,
    SCREENSHOT_DIR,
    STEPS,
    UPLOAD_DIR,
    WINDOW_HINT_DIALOG,
    WINDOW_HINT_MAIN,
)
from ..flow import (
    EVENT_FLOW_FINISHED,
    EVENT_FLOW_STARTED,
    EVENT_INTERVAL,
    EVENT_STEP_FINISHED,
    EVENT_STEP_STARTED,
    FlowEvent,
    RunOptions,
    options_for_phone,
    render_custom_text,
)
from ..licensing import LicenseSession, default_server_url
from ..ocr import PhoneNumber
from ..ocr_batch import ImageOutcome
from ..vision import format_matches
from ..window import WindowInfo, select_window
from .combo import ModernComboBox
from .image_strip import ImageStrip, image_paths_from_mime, is_image_path
from .license_worker import LicenseCheckWorker
from .message_dialog import MessageDialog
from .phone_view import PhoneListWidget
from .phones import (
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_RUNNING,
    SourceImage,
    merge_results,
)
from .preview import ImagePreviewDialog
from .spinbox import MinuteSpinBox
from .theme import apply_mono, apply_theme
from .worker import (
    EnvironmentWorker,
    FlowWorker,
    OcrBatchWorker,
    TemplateCheckWorker,
    TopmostWorker,
)

APP_TITLE = "wechat-friend"
IMAGE_FILTER = "图片 (*.png *.jpg *.jpeg *.bmp *.webp)"
logger = logging.getLogger(__name__)

# 窗口的默认尺寸与最小尺寸一致：启动时就是最紧凑的可用布局。
WINDOW_MIN_SIZE = (1200, 720)

# 三列固定比例：号码来源 : 设置 : 运行日志
COLUMN_STRETCH: tuple[int, int, int] = (28, 41, 31)

# 应用图标按这些尺寸预先渲染，托盘 / 任务栏 / 窗口标题栏都清晰。
ICON_SIZES: tuple[int, ...] = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def _shorten(text: str, limit: int = 32) -> str:
    return text if len(text) <= limit else f"{text[:limit]}…"


@lru_cache(maxsize=1)
def build_app_icon() -> QIcon:
    """从 ``assets/icons/app.svg`` 渲染窗口 / 托盘图标。

    SVG 缺失或解析失败时退回程序绘制的圆角图标，保证界面仍有图标。
    """
    renderer = QSvgRenderer(str(APP_ICON_PATH))
    if renderer.isValid():
        icon = QIcon()
        for size in ICON_SIZES:
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            icon.addPixmap(pixmap)
        return icon
    logger.warning("应用图标 SVG 不可用，使用退化的绘制图标：%s", APP_ICON_PATH)
    return _fallback_icon()


def _fallback_icon() -> QIcon:
    """兜底图标：绿色圆角底 + 白色“微”。"""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#07c160"))
    painter.drawRoundedRect(4, 4, 56, 56, 16, 16)
    painter.setPen(QColor("#ffffff"))
    font = QFont("Microsoft YaHei UI", 30)
    font.setWeight(QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "微")
    painter.end()
    return QIcon(pixmap)


class MainWindow(QMainWindow):
    def __init__(self, log_emitter=None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(*WINDOW_MIN_SIZE)
        self.resize(*WINDOW_MIN_SIZE)
        self.setAcceptDrops(True)

        self._images: list[SourceImage] = []
        self._results: dict[str, tuple[PhoneNumber, ...]] = {}
        self._ocr_worker: OcrBatchWorker | None = None
        self._ocr_total = 0
        self._ocr_done = 0
        self._check_worker: TemplateCheckWorker | None = None
        self._flow_worker: FlowWorker | None = None
        self._license_worker: LicenseCheckWorker | None = None
        self._license_session: LicenseSession | None = None
        self._env_worker: EnvironmentWorker | None = None
        self._topmost_worker: TopmostWorker | None = None
        self._last_windows: list[WindowInfo] = []
        self._total_steps = 0
        self._finished_steps = 0
        self._tray: QSystemTrayIcon | None = None
        self._tray_hint_shown = False
        self._force_quit = False
        self._dark_mode = False

        self._build_ui()
        self._setup_tray()
        self._bind_log(log_emitter)
        self._apply_theme(self._load_theme_preference())
        self._refresh_environment()

    # ------------------------------------------------------------------
    # 界面构建
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(16)

        columns = QHBoxLayout()
        columns.setSpacing(16)
        columns.addWidget(self._build_source_panel(), COLUMN_STRETCH[0])
        columns.addWidget(self._build_settings_panel(), COLUMN_STRETCH[1])
        columns.addWidget(self._build_log_panel(), COLUMN_STRETCH[2])
        root.addLayout(columns, 1)
        self.setCentralWidget(central)

    def _build_source_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("sourcePanel")
        panel.setMinimumWidth(300)
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        source = QGroupBox()
        source.setObjectName("card")
        source_layout = QVBoxLayout(source)
        source_layout.setContentsMargins(18, 18, 18, 18)
        source_layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(self._card_title("号码来源"))
        header.addStretch(1)
        self.clear_button = QPushButton("清空")
        self.clear_button.setObjectName("ghost")
        self.clear_button.setToolTip("移除全部截图并清空识别结果")
        self.clear_button.clicked.connect(self._clear_images)
        header.addWidget(self.clear_button)
        self.choose_button = QPushButton("选择图片")
        self.choose_button.setObjectName("ghost")
        self.choose_button.setToolTip("可一次选择多张截图，也可以把截图直接拖进窗口")
        self.choose_button.clicked.connect(self._choose_images)
        header.addWidget(self.choose_button)
        source_layout.addLayout(header)

        self.image_strip = ImageStrip()
        self.image_strip.activated.connect(self._preview_image)
        self.image_strip.removed.connect(self._remove_image)
        self.image_strip.dropped.connect(self._add_images)
        self.image_strip.clicked.connect(self._choose_images)
        source_layout.addWidget(self.image_strip)

        self.summary_label = QLabel("未选择图片")
        self.summary_label.setObjectName("hint")
        self.summary_label.setWordWrap(True)
        self.summary_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        source_layout.addWidget(self.summary_label)

        ocr_row = QHBoxLayout()
        ocr_row.setSpacing(8)
        self.recognize_button = QPushButton("识别号码")
        self.recognize_button.setToolTip("同时识别所有已选截图中的手机号")
        self.recognize_button.clicked.connect(self._recognize_all)
        self.recognize_status = QLabel("尚未识别")
        self.recognize_status.setObjectName("hint")
        self.upload_button = QPushButton("上传目录")
        self.upload_button.setObjectName("ghost")
        self.upload_button.clicked.connect(self._open_upload_dir)
        ocr_row.addWidget(self.recognize_button)
        ocr_row.addWidget(self.recognize_status, 1)
        ocr_row.addWidget(self.upload_button)
        source_layout.addLayout(ocr_row)

        self.phone_list = PhoneListWidget()
        self.phone_list.setObjectName("phoneList")
        self.phone_list.setMinimumHeight(220)
        self.phone_list.toggled.connect(self._update_selection_summary)
        source_layout.addWidget(self.phone_list, 1)

        select_row = QHBoxLayout()
        select_row.setSpacing(4)
        select_all = QPushButton("全选")
        select_all.setObjectName("ghost")
        select_all.clicked.connect(lambda: self.phone_list.set_all_checked(True))
        select_none = QPushButton("全不选")
        select_none.setObjectName("ghost")
        select_none.clicked.connect(lambda: self.phone_list.set_all_checked(False))
        self.selection_label = QLabel("已选 0 / 0")
        self.selection_label.setObjectName("hint")
        select_row.addWidget(select_all)
        select_row.addWidget(select_none)
        select_row.addStretch(1)
        select_row.addWidget(self.selection_label)
        source_layout.addLayout(select_row)

        layout.addWidget(source, 1)
        return panel

    def _build_settings_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("settingsPanel")
        panel.setMinimumWidth(380)
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        environment = QGroupBox()
        environment.setObjectName("card")
        env_layout = QVBoxLayout(environment)
        env_layout.setContentsMargins(18, 18, 18, 18)
        env_layout.setSpacing(12)

        env_header = QHBoxLayout()
        env_header.setSpacing(8)
        env_header.addWidget(self._card_title("运行环境"))
        env_header.addStretch(1)
        self.theme_button = QPushButton("深色模式")
        self.theme_button.setObjectName("ghost")
        self.theme_button.setCheckable(True)
        self.theme_button.setToolTip("切换深色 / 浅色主题")
        self.theme_button.clicked.connect(self._set_dark_mode)
        env_header.addWidget(self.theme_button)
        env_layout.addLayout(env_header)

        self.screen_label = QLabel("—")
        self.screen_label.setObjectName("metricValue")
        self.dpi_label = QLabel("—")
        self.dpi_label.setObjectName("metricValue")
        self.scale_label = QLabel("—")
        self.scale_label.setObjectName("metricValue")
        self.window_label = QLabel("—")
        self.window_label.setObjectName("hint")
        self.window_label.setWordWrap(True)

        stats = QHBoxLayout()
        stats.setSpacing(20)
        for caption, value in (
            ("分辨率", self.screen_label),
            ("DPI / PPI", self.dpi_label),
            ("缩放", self.scale_label),
        ):
            block = QVBoxLayout()
            block.setSpacing(2)
            block.addWidget(self._field_label(caption))
            block.addWidget(value)
            stats.addLayout(block, 1)
        env_layout.addLayout(stats)

        divider = QFrame()
        divider.setObjectName("cardDivider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        divider.setFixedHeight(1)
        env_layout.addWidget(divider)

        window_row = QVBoxLayout()
        window_row.setSpacing(2)
        window_row.addWidget(self._field_label("微信窗口"))
        window_row.addWidget(self.window_label)
        env_layout.addLayout(window_row)

        env_buttons = QHBoxLayout()
        env_buttons.setSpacing(8)
        refresh = QPushButton("刷新")
        refresh.setObjectName("ghost")
        refresh.setToolTip("重新读取屏幕与微信窗口信息")
        refresh.clicked.connect(self._refresh_environment)
        self.refresh_button = refresh
        self.topmost_button = QPushButton("置顶")
        self.topmost_button.setObjectName("ghost")
        self.topmost_button.setToolTip("切换微信窗口置顶状态")
        self.topmost_button.clicked.connect(self._toggle_topmost)
        check = QPushButton("定位测试")
        check.setObjectName("ghost")
        check.setToolTip("截屏检查模板位置，只截图不点击微信")
        check.clicked.connect(self._start_template_check)
        self.check_button = check
        env_buttons.addWidget(refresh)
        env_buttons.addWidget(self.topmost_button)
        env_buttons.addWidget(check)
        env_buttons.addStretch(1)
        env_layout.addLayout(env_buttons)
        layout.addWidget(environment)

        execute = QGroupBox()
        execute.setObjectName("card")
        exec_layout = QVBoxLayout(execute)
        exec_layout.setContentsMargins(18, 18, 18, 18)
        exec_layout.setSpacing(12)

        exec_header = QHBoxLayout()
        exec_header.setSpacing(8)
        exec_header.addWidget(self._card_title("执行设置"))
        exec_header.addStretch(1)
        self.interval_hint = QLabel()
        self.interval_hint.setObjectName("cardSubtitle")
        exec_header.addWidget(self.interval_hint)
        exec_layout.addLayout(exec_header)

        options_row = QHBoxLayout()
        options_row.setSpacing(8)
        options_row.addWidget(self._field_label("起始步骤"))
        self.start_step_combo = ModernComboBox()
        for step in STEPS:
            self.start_step_combo.addItem(f"第 {step.index} 步 · {step.name}", step.index)
        options_row.addWidget(self.start_step_combo, 1)
        self.dry_run_check = QCheckBox("演练模式")
        self.dry_run_check.setToolTip("只截图定位，不点击微信")
        options_row.addWidget(self.dry_run_check)
        exec_layout.addLayout(options_row)

        self.topmost_check = QCheckBox("执行期间置顶微信窗口")
        self.topmost_check.setToolTip("执行期间把微信窗口临时置顶，流程结束、失败或取消后恢复原来的置顶状态")
        self.topmost_check.setChecked(True)
        exec_layout.addWidget(self.topmost_check)

        self.skip_check = QCheckBox("连续添加时从第 4 步开始")
        self.skip_check.setToolTip(
            "勾选后，所有号码（包括第一个）都从第 4 步开始；请先手动打开微信「添加朋友」窗口"
        )
        exec_layout.addWidget(self.skip_check)

        interval_row = QHBoxLayout()
        interval_row.setSpacing(8)
        self.interval_check = QCheckBox("每轮间隔")
        self.interval_check.setToolTip("每个号码执行完后等待一段时间，再开始下一个号码")
        self.interval_check.toggled.connect(self._update_interval_ui)
        interval_row.addWidget(self.interval_check)

        self.random_check = QCheckBox("随机")
        self.random_check.setToolTip("在最短～最长分钟之间随机取值，每个间隔独立抽取")
        self.random_check.toggled.connect(self._update_interval_ui)
        interval_row.addWidget(self.random_check)

        self.interval_min = MinuteSpinBox()
        self.interval_min.setToolTip("固定间隔分钟数；勾选「随机」时作为最短时间")
        self.interval_min.valueChanged.connect(self._on_interval_min_changed)
        interval_row.addWidget(self.interval_min)

        self.interval_sep = QLabel("至")
        self.interval_sep.setObjectName("hint")
        interval_row.addWidget(self.interval_sep)

        self.interval_max = MinuteSpinBox()
        self.interval_max.setValue(3)
        self.interval_max.setToolTip("随机间隔的最长时间")
        self.interval_max.valueChanged.connect(self._on_interval_max_changed)
        interval_row.addWidget(self.interval_max)
        interval_row.addStretch(1)
        exec_layout.addLayout(interval_row)
        self._update_interval_ui()

        divider = QFrame()
        divider.setObjectName("cardDivider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        divider.setFixedHeight(1)
        exec_layout.addWidget(divider)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.start_button = QPushButton("开始执行")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(self._start_flow)
        self.stop_button = QPushButton("停止")
        self.stop_button.setObjectName("danger")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self._stop_flow)
        self.open_dir_button = QPushButton("截图目录")
        self.open_dir_button.setObjectName("ghost")
        self.open_dir_button.setToolTip("打开 screenshot 目录")
        self.open_dir_button.clicked.connect(self._open_screenshot_dir)
        action_row.addWidget(self.start_button, 2)
        action_row.addWidget(self.stop_button, 1)
        action_row.addWidget(self.open_dir_button, 1)
        exec_layout.addLayout(action_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setMinimumHeight(18)
        self.progress.setFormat("等待开始")
        exec_layout.addWidget(self.progress)
        layout.addWidget(execute)

        custom = QGroupBox()
        custom.setObjectName("card")
        custom_layout = QVBoxLayout(custom)
        custom_layout.setContentsMargins(18, 18, 18, 18)
        custom_layout.setSpacing(12)
        custom_header = QHBoxLayout()
        custom_header.setSpacing(8)
        custom_header.addWidget(self._card_title("自定义内容"))
        custom_header.addStretch(1)
        custom_layout.addLayout(custom_header)

        custom_form = QFormLayout()
        custom_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        custom_form.setHorizontalSpacing(12)
        custom_form.setVerticalSpacing(8)
        custom_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.message_edit = QLineEdit()
        self.message_edit.setPlaceholderText("支持 {phone}、{date}")
        self.remark_edit = QLineEdit()
        self.remark_edit.setPlaceholderText("支持 {phone}、{date}")
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("支持 {date}")
        custom_form.addRow(self._field_label("好友申请信息"), self.message_edit)
        custom_form.addRow(self._field_label("备注"), self.remark_edit)
        custom_form.addRow(self._field_label("标签"), self.tags_edit)
        custom_layout.addLayout(custom_form)
        # 卡片本身可以随窗口拉高，但内部内容保持自然高度、靠上排列。
        custom_layout.addStretch(1)
        # 中间列随窗口高度伸缩：多出来的空间给「自定义内容」卡片，避免底部留白。
        layout.addWidget(custom, 1)

        return panel

    def _build_log_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("logPanel")
        panel.setMinimumWidth(340)
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        log_group = QGroupBox()
        log_group.setObjectName("card")
        log_layout = QVBoxLayout(log_group)
        log_layout.setContentsMargins(18, 18, 18, 18)
        log_layout.setSpacing(12)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        # 日志按行显示，长路径横向滚动而不是折行，方便按行对照。
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.log_view.setMaximumBlockCount(2000)
        apply_mono(self.log_view)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(self._card_title("运行日志"))
        header.addStretch(1)
        self.activity_label = QLabel("就绪")
        self.activity_label.setObjectName("hint")
        self.activity_label.setMaximumWidth(210)
        header.addWidget(self.activity_label)
        clear = QPushButton("清空")
        clear.setObjectName("ghost")
        clear.setToolTip("清空当前日志")
        clear.clicked.connect(self.log_view.clear)
        header.addWidget(clear)
        log_layout.addLayout(header)
        log_layout.addWidget(self.log_view, 1)
        layout.addWidget(log_group, 1)

        return panel

    @staticmethod
    def _card_title(text: str) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        accent = QFrame()
        accent.setObjectName("titleAccent")
        accent.setFixedSize(3, 16)
        label = QLabel(text)
        label.setObjectName("cardTitle")
        row.addWidget(accent)
        row.addWidget(label)
        row.addStretch(1)
        return holder

    @staticmethod
    def _card_subtitle(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("cardSubtitle")
        return label

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        return label

    # ------------------------------------------------------------------
    # 日志
    # ------------------------------------------------------------------

    def _bind_log(self, emitter) -> None:
        if emitter is not None:
            emitter.message.connect(self._append_log)

    def _append_log(self, message: str) -> None:
        self.log_view.appendPlainText(message)

    def _set_status(self, message: str) -> None:
        """在日志卡片标题栏显示简短状态，替代底部状态栏。"""
        if not hasattr(self, "activity_label"):
            return
        text = (message or "").strip()
        elided = self.activity_label.fontMetrics().elidedText(
            text,
            Qt.TextElideMode.ElideRight,
            190,
        )
        self.activity_label.setText(elided)
        self.activity_label.setToolTip(text)

    # ------------------------------------------------------------------
    # 图片与 OCR
    # ------------------------------------------------------------------

    def _choose_images(self) -> None:
        if self._busy_with_ocr():
            self._set_status("识别进行中，请稍后再选择图片")
            return
        start_dir = str(self._images[-1].path.parent) if self._images else str(Path.cwd())
        filenames, _ = QFileDialog.getOpenFileNames(
            self,
            "选择需要识别的截图（可多选）",
            start_dir,
            IMAGE_FILTER,
        )
        if not filenames:
            return
        self._add_images([Path(name) for name in filenames])

    def _add_images(self, paths: list[Path]) -> None:
        """加入新截图（自动去重）并立刻并行识别。"""
        if self._busy_with_ocr():
            self._set_status("识别进行中，请等当前批次完成后再加入截图")
            return
        existing = {str(image.path) for image in self._images}
        added: list[SourceImage] = []
        for raw in paths:
            path = Path(raw)
            if not is_image_path(path):
                self._append_log(f"跳过非图片文件：{path.name}")
                continue
            path = path.resolve()
            if str(path) in existing:
                continue
            existing.add(str(path))
            image = SourceImage(path=path)
            self._images.append(image)
            added.append(image)
        if not added:
            self._set_status("这些截图已经在列表里了")
            return
        self.image_strip.set_images(self._images)
        self._update_summary()
        self._set_status(f"已加入 {len(added)} 张截图，正在同时识别…")
        self._recognize(added, archive=True)

    def _remove_image(self, path_text: str) -> None:
        if self._busy_with_ocr():
            self._set_status("识别进行中，请稍后移除截图")
            return
        remaining = [image for image in self._images if str(image.path) != path_text]
        if len(remaining) == len(self._images):
            return
        self._images = remaining
        self._results.pop(path_text, None)
        self.image_strip.forget(Path(path_text))
        self.image_strip.set_images(self._images)
        self._rebuild_phone_list()
        self._update_summary()
        self._refresh_recognition_status()
        self._set_status(f"已移除截图：{Path(path_text).name}")

    def _clear_images(self) -> None:
        if self._busy_with_ocr():
            self._set_status("识别进行中，请稍后清空")
            return
        if not self._images and not self.phone_list.count():
            return
        for image in self._images:
            self.image_strip.forget(image.path)
        self._images.clear()
        self._results.clear()
        self.image_strip.set_images([])
        self._rebuild_phone_list()
        self._update_summary()
        self._set_ocr_status("尚未识别")
        self._set_status("已清空截图与识别结果")

    def _preview_image(self, path_text: str) -> None:
        path = Path(path_text)
        if not path.is_file():
            self._set_status(f"图片已不存在：{path}")
            return
        ImagePreviewDialog(path, f"截图预览 · {path.name}", self).exec()

    def _busy_with_ocr(self) -> bool:
        return self._ocr_worker is not None and self._ocr_worker.isRunning()

    def _recognize_all(self) -> None:
        if not self._images:
            # 正常启动不加载任何测试图片，必须由用户主动选择。
            self._choose_images()
            return
        self._recognize(self._images, archive=True)

    def _recognize(self, targets: list[SourceImage], *, archive: bool = True) -> None:
        if not targets or self._busy_with_ocr():
            return
        for image in targets:
            image.status = STATUS_RUNNING
            image.error = ""
        self.image_strip.set_images(self._images)
        self._ocr_total = len(targets)
        self._ocr_done = 0
        self._set_ocr_busy(True)
        self._set_ocr_status(f"识别中… 0/{self._ocr_total}")
        self._set_status(f"正在同时识别 {self._ocr_total} 张截图…")

        worker = OcrBatchWorker([image.path for image in targets], self, archive=archive)
        worker.image_started.connect(self._on_image_started)
        worker.result_ready.connect(self._on_image_result)
        worker.failed.connect(self._on_ocr_failed)
        worker.all_finished.connect(self._on_ocr_all_finished)
        worker.finished.connect(self._on_ocr_finished)
        self._ocr_worker = worker
        worker.start()

    def _set_ocr_busy(self, busy: bool) -> None:
        self.recognize_button.setEnabled(not busy)
        self.choose_button.setEnabled(not busy)
        self.clear_button.setEnabled(not busy)

    def _on_image_started(self, path_text: str) -> None:
        self._set_status(f"正在识别 {Path(path_text).name}…")

    def _on_image_result(self, outcome: ImageOutcome) -> None:
        image = next((item for item in self._images if str(item.path) == str(outcome.path)), None)
        if image is not None:
            image.count = len(outcome.phones)
            if outcome.error:
                image.status = STATUS_FAILED
                image.error = outcome.error
                self._results.pop(str(image.path), None)
            else:
                image.status = STATUS_DONE
                self._results[str(image.path)] = outcome.phones
        if outcome.archive_error:
            self._append_log(outcome.archive_error)
        self._ocr_done += 1
        self.image_strip.set_images(self._images)
        self._rebuild_phone_list()
        self._update_summary()
        self._set_ocr_status(f"识别中… {self._ocr_done}/{self._ocr_total}")
        if outcome.error:
            self._set_status(outcome.error)
        elif outcome.directory is not None:
            self._set_status(f"已归档：{outcome.directory}")

    def _on_ocr_failed(self, message: str) -> None:
        self._append_log(message)
        self._set_ocr_status(message, ok=False)
        self._set_status(message)

    def _on_ocr_all_finished(self, outcomes: list[ImageOutcome]) -> None:
        self._rebuild_phone_list()
        self._update_summary()
        failed = [outcome for outcome in outcomes if outcome.error]
        count = len(self.phone_list.entries())
        if failed:
            self._set_ocr_status(f"{len(failed)}/{len(outcomes)} 张识别失败", ok=False)
            self._set_status(f"{len(failed)} 张截图识别失败，可查看日志或重新识别")
        elif not count:
            self._set_ocr_status("未识别到手机号")
            self._set_status("未识别到手机号，请更换或补充截图")
        else:
            self._set_ocr_status(f"识别到 {count} 个号码", ok=True)
            self._set_status(f"识别完成：{len(outcomes)} 张截图，去重后 {count} 个号码")

    def _on_ocr_finished(self) -> None:
        self._set_ocr_busy(False)
        self._ocr_worker = None

    def _set_ocr_status(self, text: str, *, ok: bool | None = None) -> None:
        self.recognize_status.setText(text)
        name = "hint" if ok is None else ("badgeOk" if ok else "badgeBad")
        if self.recognize_status.objectName() != name:
            self.recognize_status.setObjectName(name)
            self._repolish(self.recognize_status)

    def _refresh_recognition_status(self) -> None:
        """图片增减后按当前列表重新给出识别状态。"""
        count = self.phone_list.count()
        if count:
            self._set_ocr_status(f"识别到 {count} 个号码", ok=True)
        elif not self._images:
            self._set_ocr_status("尚未识别")
        else:
            self._set_ocr_status("未识别到手机号")

    def _rebuild_phone_list(self) -> None:
        """把每张图的结果按图片顺序合并成去重后的列表。"""
        pairs: list[tuple[int, tuple[PhoneNumber, ...]]] = []
        for index, image in enumerate(self._images, start=1):
            phones = self._results.get(str(image.path))
            if image.status == STATUS_DONE and phones:
                pairs.append((index, phones))
        self.phone_list.set_entries(merge_results(pairs))
        self._update_selection_summary()

    def _update_summary(self) -> None:
        if not self._images:
            self.summary_label.setText("未选择图片")
            self.summary_label.setToolTip("")
            return
        total = self.phone_list.count()
        done = sum(1 for image in self._images if image.status == STATUS_DONE)
        raw = sum(image.count for image in self._images)
        text = f"已选择 {len(self._images)} 张截图"
        if done:
            text += f" · 识别出 {raw} 个号码，去重后 {total} 个"
        if any(image.status == STATUS_RUNNING for image in self._images):
            text += " · 识别中…"
        self.summary_label.setText(text)
        self.summary_label.setToolTip("\n".join(str(image.path) for image in self._images))

    def _update_selection_summary(self) -> None:
        self.selection_label.setText(f"已选 {self.phone_list.checked_count()} / {self.phone_list.count()}")

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _selected_phones(self) -> list[str]:
        return self.phone_list.checked_values()

    # ------------------------------------------------------------------
    # 环境信息
    # ------------------------------------------------------------------

    def _refresh_environment(self) -> None:
        if self._env_worker is not None and self._env_worker.isRunning():
            return
        self.refresh_button.setEnabled(False)
        self._set_status("正在读取环境信息…")
        worker = EnvironmentWorker(self)
        worker.loaded.connect(self._on_environment_loaded)
        worker.failed.connect(self._on_environment_failed)
        worker.finished.connect(self._on_environment_finished)
        self._env_worker = worker
        worker.start()

    def _on_environment_loaded(self, metrics, windows: list[WindowInfo]) -> None:
        self._last_windows = list(windows)
        self.screen_label.setText(f"{metrics.primary_width} × {metrics.primary_height}")
        self.dpi_label.setText(f"{metrics.dpi} / {metrics.ppi}")
        self.scale_label.setText(f"{metrics.scale:.0%}")
        self._apply_windows(windows)
        if self._flow_worker is None:
            self._set_status("就绪")

    def _on_environment_failed(self, message: str) -> None:
        self.screen_label.setText(message)
        self.dpi_label.setText("—")
        self.scale_label.setText("—")
        self.window_label.setText("—")
        self._set_status(message)

    def _on_environment_finished(self) -> None:
        self.refresh_button.setEnabled(True)
        self._env_worker = None

    def _apply_windows(self, windows: list[WindowInfo]) -> None:
        """微信窗口状态统一用普通提示色，不用红/绿强调。"""
        usable = [window for window in windows if window.usable]
        if not windows:
            self.window_label.setText("未检测到微信窗口，请先启动并登录微信")
            return
        if not usable:
            self.window_label.setText("微信窗口未显示（最小化/托盘），执行或置顶时会自动唤起")
            return
        main = select_window(usable, WINDOW_HINT_MAIN)
        dialog = select_window(usable, WINDOW_HINT_DIALOG)
        parts = []
        if main is not None:
            pinned = " · 已置顶" if win32.is_topmost(main.hwnd) else ""
            parts.append(f"主窗口 {main.title or '(无标题)'} {main.rect.width}×{main.rect.height}{pinned}")
        if dialog is not None and dialog is not main:
            parts.append(f"弹窗 {dialog.title} {dialog.rect.width}×{dialog.rect.height}")
        self.window_label.setText("；".join(parts) or f"检测到 {len(usable)} 个窗口")

    def _toggle_topmost(self) -> None:
        """手动切换所有微信窗口的置顶状态（在后台线程执行，避免界面卡死）。"""
        if self._topmost_worker is not None and self._topmost_worker.isRunning():
            return
        self.topmost_button.setEnabled(False)
        self._set_status("正在切换微信置顶…")
        worker = TopmostWorker(self)
        worker.done.connect(self._on_topmost_done)
        worker.finished.connect(self._on_topmost_finished)
        self._topmost_worker = worker
        worker.start()

    def _on_topmost_done(self, ok: bool, windows: list[WindowInfo], message: str) -> None:
        self._last_windows = list(windows)
        self._apply_windows(windows)
        self._append_log(message)
        self._set_status(message)
        self._notify_tray(message)

    def _on_topmost_finished(self) -> None:
        self.topmost_button.setEnabled(True)
        self._topmost_worker = None

    # ------------------------------------------------------------------
    # 模板自检
    # ------------------------------------------------------------------

    def _start_template_check(self) -> None:
        if self._check_worker is not None and self._check_worker.isRunning():
            return
        self.check_button.setEnabled(False)
        self._set_status("正在截屏并检查模板…")
        worker = TemplateCheckWorker(self)
        worker.checked.connect(self._on_template_checked)
        worker.failed.connect(self._on_template_check_failed)
        worker.finished.connect(lambda: self.check_button.setEnabled(True))
        self._check_worker = worker
        worker.start()

    def _on_template_checked(self, snapshot, matches) -> None:
        self._set_status("定位测试完成，已保存 preview.png")
        self._append_log(format_matches(snapshot, matches))
        ImagePreviewDialog(PREVIEW_PATH, "模板定位结果（preview.png）", self).exec()

    def _on_template_check_failed(self, message: str) -> None:
        self._set_status(message)
        self._append_log(message)

    # ------------------------------------------------------------------
    # 每轮间隔设置
    # ------------------------------------------------------------------

    def _update_interval_ui(self) -> None:
        """只切换启用/禁用状态，控件尺寸不变，避免点击时挤压其它卡片。"""
        enabled = self.interval_check.isChecked()
        random_on = enabled and self.random_check.isChecked()
        self.interval_min.setEnabled(enabled)
        self.random_check.setEnabled(enabled)
        self.interval_max.setEnabled(random_on)
        self.interval_sep.setEnabled(random_on)

        low, high = self.interval_min.value(), self.interval_max.value()
        if not enabled:
            hint = "号码间隔：未启用"
        elif random_on and low != high:
            hint = f"号码间隔：{low}～{high} 分钟（随机）"
        else:
            hint = f"号码间隔：{low} 分钟"
        self.interval_hint.setText(hint)

    def _on_interval_min_changed(self, value: int) -> None:
        if self.interval_max.value() < value:
            self.interval_max.setValue(value)
        self._update_interval_ui()

    def _on_interval_max_changed(self, value: int) -> None:
        if self.interval_min.value() > value:
            self.interval_min.setValue(value)
        self._update_interval_ui()

    def _interval_values(self) -> tuple[int, int]:
        """返回（最短分钟, 最长分钟）；未启用时是 (0, 0)。"""
        if not self.interval_check.isChecked():
            return (0, 0)
        low = self.interval_min.value()
        if self.random_check.isChecked():
            return (low, max(low, self.interval_max.value()))
        return (low, low)

    # ------------------------------------------------------------------
    # 流程执行
    # ------------------------------------------------------------------

    def _start_flow(self) -> None:
        """每次点击“开始执行”都先向服务端重新复核设备授权。"""
        if self._flow_worker is not None and self._flow_worker.isRunning():
            return
        if self._license_worker is not None:
            return

        phones = self._selected_phones()
        if not phones:
            MessageDialog.show_warning(self, APP_TITLE, "请先识别并勾选至少一个手机号")
            return

        settings = self._settings()
        activation_code = str(settings.value("license/code", "") or "").strip()
        server_url = str(settings.value("license/server_url", default_server_url()) or "").strip()
        if not activation_code:
            MessageDialog.show_warning(
                self,
                "授权信息缺失",
                "未找到本地激活码，请重新启动客户端完成设备激活。",
            )
            return
        if not server_url:
            server_url = default_server_url()

        self.start_button.setEnabled(False)
        self._set_status("正在向服务端复核设备授权…")
        self._append_log("开始执行前复核设备授权…")

        worker = LicenseCheckWorker(
            server_url=server_url,
            activation_code=activation_code,
            parent=self,
        )
        worker.succeeded.connect(self._on_license_check_succeeded)
        worker.failed.connect(self._on_license_check_failed)
        worker.finished.connect(self._on_license_check_finished)
        self._license_worker = worker
        worker.start()

    def _on_license_check_succeeded(self, session: LicenseSession) -> None:
        self._license_session = session
        self._append_log("设备授权复核通过")
        self.start_button.setEnabled(True)
        self._launch_flow()

    def _on_license_check_failed(self, message: str) -> None:
        self._license_session = None
        self._append_log(f"设备授权复核失败：{message}")
        self._set_status("授权复核失败，未开始执行")
        self.start_button.setEnabled(True)
        MessageDialog.show_error(
            self,
            "授权复核失败",
            f"{message}\n\n本次不会开始执行。请重新启动客户端并检查激活码，或联系管理员。",
        )

    def _on_license_check_finished(self) -> None:
        worker = self._license_worker
        self._license_worker = None
        if worker is not None:
            worker.deleteLater()

    def _launch_flow(self) -> None:
        if self._flow_worker is not None and self._flow_worker.isRunning():
            return
        phones = self._selected_phones()
        if not phones:
            MessageDialog.show_warning(self, APP_TITLE, "请先识别并勾选至少一个手机号")
            return

        start_step = int(self.start_step_combo.currentData())
        tags = tuple(tag.strip() for tag in re.split(r"[,，;；]", self.tags_edit.text()) if tag.strip())
        interval_min, interval_max = self._interval_values()
        options = RunOptions(
            start_step=start_step,
            dry_run=self.dry_run_check.isChecked(),
            keep_wechat_topmost=self.topmost_check.isChecked(),
            request_message=self.message_edit.text().strip(),
            remark=self.remark_edit.text().strip(),
            tags=tags,
            interval_min=interval_min,
            interval_max=interval_max,
        )
        skip = self.skip_check.isChecked()
        effective_start = max(4, start_step) if skip else start_step
        interval_span = ""
        if interval_max > 0:
            interval_span = (
                f"{interval_min} 分钟"
                if interval_min == interval_max
                else f"{interval_min}～{interval_max} 分钟（随机）"
            )
        interval_text = f"号码之间间隔：{interval_span}" if interval_span else ""

        if not options.dry_run:
            preview_phone = phones[0]
            custom_lines = []
            if options.request_message:
                rendered_message = render_custom_text(options.request_message, preview_phone)
                custom_lines.append(f"申请信息：{_shorten(rendered_message)}")
            if options.remark:
                rendered_remark = render_custom_text(options.remark, preview_phone)
                custom_lines.append(f"备注：{_shorten(rendered_remark)}")
            if options.tags:
                rendered_tags = [render_custom_text(tag, preview_phone) for tag in options.tags]
                custom_lines.append(f"标签：{'、'.join(rendered_tags)}")
            custom_text = ("\n".join(custom_lines) + "\n\n") if custom_lines else ""
            if not MessageDialog.ask(
                self,
                "确认执行",
                f"即将对 {len(phones)} 个号码执行第 {effective_start}～{options.end_step} 步操作，\n"
                "过程中会移动鼠标、点击微信界面并粘贴号码，最后点击「确定」会发送好友申请；\n"
                "微信窗口会临时置顶（结束后恢复）。\n"
                f"{interval_text}\n"
                f"{custom_text}确认继续吗？",
                confirm_text="开始执行",
                cancel_text="取消",
            ):
                return

        worker = FlowWorker(phones, options, skip_first_three=skip, parent=self)
        worker.event.connect(self._on_flow_event)
        worker.completed.connect(self._on_flow_completed)
        self._flow_worker = worker

        selected_steps = sum(
            len(options_for_phone(options, index, skip).selected_steps()) for index in range(len(phones))
        )
        self._total_steps = selected_steps
        self._finished_steps = 0
        self.progress.setRange(0, self._total_steps)
        self.progress.setValue(0)
        self.progress.setFormat(f"0 / {self._total_steps} 步")

        self.start_button.setEnabled(False)
        self.check_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        interval_note = f"，间隔 {interval_span}" if interval_span else "，号码之间不等待"
        self._append_log(
            f"开始执行：{len(phones)} 个号码，从第 {effective_start} 步开始"
            f"{'（演练模式）' if options.dry_run else ''}{interval_note}"
        )
        self._set_status("流程执行中…")
        if self._tray is not None:
            self._tray.setToolTip(f"{APP_TITLE} · 执行中")
        worker.start()

    def _stop_flow(self) -> None:
        if self._flow_worker is None:
            return
        self.stop_button.setEnabled(False)
        self._set_status("正在停止…")
        self._append_log("已请求停止，当前步骤完成后结束")
        self._flow_worker.cancel()

    def _on_flow_event(self, event: FlowEvent) -> None:
        if event.kind == EVENT_INTERVAL:
            self._set_status(event.message)
            self.progress.setFormat(event.message)
            return
        if event.kind == EVENT_FLOW_STARTED:
            self._set_status(event.message)
            self._append_log(event.message)
            return
        if event.kind == EVENT_STEP_STARTED:
            step = event.step
            if step is not None:
                self.progress.setFormat(
                    f"{self._finished_steps} / {self._total_steps} 步 · 正在执行第 {step.index} 步 {step.name}"
                )
            return
        if event.kind == EVENT_STEP_FINISHED:
            self._finished_steps += 1
            self.progress.setValue(self._finished_steps)
            self.progress.setFormat(f"{self._finished_steps} / {self._total_steps} 步")
            return
        if event.kind == EVENT_FLOW_FINISHED:
            self._set_status(event.message)
            return

    def _on_flow_completed(self, summary: str) -> None:
        self.start_button.setEnabled(True)
        self.check_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self._flow_worker = None
        self.progress.setFormat("已结束")
        self._set_status("流程结束")
        if self._tray is not None:
            self._tray.setToolTip(APP_TITLE)
        if summary:
            logger.info("批次结果：%s", summary)
            self._notify_tray(summary)

    def _open_screenshot_dir(self) -> None:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(SCREENSHOT_DIR)))

    def _open_upload_dir(self) -> None:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(UPLOAD_DIR)))

    # ------------------------------------------------------------------
    # 系统托盘
    # ------------------------------------------------------------------

    def _setup_tray(self) -> None:
        icon = build_app_icon()
        self.setWindowIcon(icon)
        self._app_icon = icon
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip(APP_TITLE)
        menu = QMenu(self)

        self.tray_status_action = menu.addAction("就绪")
        self.tray_status_action.setEnabled(False)
        menu.addSeparator()

        self.tray_show_action = menu.addAction("显示主窗口")
        self.tray_show_action.triggered.connect(self._toggle_window)
        self.tray_start_action = menu.addAction("开始执行")
        self.tray_start_action.triggered.connect(self._start_flow_from_tray)
        self.tray_stop_action = menu.addAction("停止执行")
        self.tray_stop_action.triggered.connect(self._stop_flow)
        self.tray_topmost_action = menu.addAction("切换微信置顶")
        self.tray_topmost_action.triggered.connect(self._toggle_topmost)
        menu.addSeparator()

        self.tray_screenshot_action = menu.addAction("打开截图目录")
        self.tray_screenshot_action.triggered.connect(self._open_screenshot_dir)
        self.tray_upload_action = menu.addAction("打开上传目录")
        self.tray_upload_action.triggered.connect(self._open_upload_dir)
        self.tray_theme_action = menu.addAction("深色模式")
        self.tray_theme_action.setCheckable(True)
        self.tray_theme_action.triggered.connect(self._set_dark_mode)
        menu.addSeparator()

        self.tray_quit_action = menu.addAction("退出")
        self.tray_quit_action.triggered.connect(self._quit_app)

        menu.aboutToShow.connect(self._update_tray_menu)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray
        if QApplication.instance() is not None:
            QApplication.instance().setQuitOnLastWindowClosed(False)

    def _update_tray_menu(self) -> None:
        if self._tray is None:
            return
        running = self._flow_worker is not None and self._flow_worker.isRunning()
        if running:
            status = "执行中…"
        elif self._last_windows:
            status = "已就绪"
        else:
            status = "未检测到微信窗口"
        if self.phone_list.count():
            status += f" · 号码 {self.phone_list.count()} 个"
        self.tray_status_action.setText(status)
        visible = self.isVisible() and not self.isMinimized()
        self.tray_show_action.setText("隐藏主窗口" if visible else "显示主窗口")
        self.tray_start_action.setEnabled(bool(self._selected_phones()) and not running)
        self.tray_stop_action.setEnabled(running)

    def _toggle_window(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self._show_window()

    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_window()

    def _start_flow_from_tray(self) -> None:
        self._show_window()
        self._start_flow()

    def _notify_tray(self, message: str) -> None:
        if self._tray is not None and not self.isVisible() and message:
            self._tray.showMessage(
                APP_TITLE,
                message.splitlines()[0],
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )

    def _quit_app(self) -> None:
        self._force_quit = True
        if self._tray is not None:
            self._tray.hide()
        if self._flow_worker is not None and self._flow_worker.isRunning():
            self._flow_worker.cancel()
        for worker in (
            self._flow_worker,
            self._ocr_worker,
            self._check_worker,
            self._license_worker,
            self._env_worker,
            self._topmost_worker,
        ):
            if worker is not None and worker.isRunning():
                worker.wait(3000)
        QApplication.quit()

    # ------------------------------------------------------------------
    # 主题
    # ------------------------------------------------------------------

    @staticmethod
    def _settings() -> QSettings:
        return QSettings("wechat-friend", "wechat-friend")

    def _load_theme_preference(self) -> bool:
        return bool(self._settings().value("ui/dark", False, type=bool))

    def _save_theme_preference(self, dark: bool) -> None:
        self._settings().setValue("ui/dark", dark)

    def _set_dark_mode(self, enabled: bool) -> None:
        self._apply_theme(bool(enabled))
        self._save_theme_preference(bool(enabled))
        self._set_status("已切换到深色模式" if enabled else "已切换到浅色模式")

    def _apply_theme(self, dark: bool) -> None:
        self._dark_mode = bool(dark)
        apply_theme(dark)
        self.phone_list.set_dark(dark)
        self.start_step_combo.set_dark(dark)
        self.interval_min.set_dark(dark)
        self.interval_max.set_dark(dark)
        self.theme_button.blockSignals(True)
        self.theme_button.setChecked(dark)
        self.theme_button.blockSignals(False)
        if self._tray is not None:
            self.tray_theme_action.blockSignals(True)
            self.tray_theme_action.setChecked(dark)
            self.tray_theme_action.blockSignals(False)

    # ------------------------------------------------------------------
    # 拖放导入
    # ------------------------------------------------------------------

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if image_paths_from_mime(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if image_paths_from_mime(event.mimeData()):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        paths = image_paths_from_mime(event.mimeData())
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        self._add_images(paths)

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt 命名
        if self._tray is not None and not self._force_quit:
            self.hide()
            if not self._tray_hint_shown:
                self._tray.showMessage(
                    APP_TITLE,
                    "已最小化到系统托盘，双击图标可恢复窗口",
                    QSystemTrayIcon.MessageIcon.Information,
                    3000,
                )
                self._tray_hint_shown = True
            event.ignore()
            return
        busy = False
        for worker in (
            self._flow_worker,
            self._ocr_worker,
            self._check_worker,
            self._license_worker,
            self._env_worker,
            self._topmost_worker,
        ):
            if worker is None or not worker.isRunning():
                continue
            if worker is self._flow_worker:
                worker.cancel()
            if not worker.wait(3000):
                busy = True
        if busy:
            self._set_status("后台任务仍在停止，请稍后再关闭窗口")
            event.ignore()
            return
        super().closeEvent(event)
