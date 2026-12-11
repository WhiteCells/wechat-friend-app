"""QSS 模板：只包含结构，所有色值/尺寸用 {{token}} 占位。"""

QSS = """
QWidget {
    color: {{text.primary}};
    font-size: {{type.label.size}};
}
QMainWindow, QDialog {
    background: {{surface.canvas}};
}
QLabel {
    background: transparent;
}
QGroupBox {
    background: {{surface.raised}};
    border: 1px solid {{border.subtle}};
    border-radius: {{radius.card}};
    margin: 0;
    padding: 0;
}
QLabel#hint {
    color: {{text.tertiary}};
    font-size: {{type.caption.size}};
}
QLabel#badgeOk {
    color: {{state.success}};
    font-weight: 600;
}
QLabel#badgeBad {
    color: {{state.danger}};
    font-weight: 600;
}
QScrollArea#imageStrip {
    background: {{surface.inset}};
    border: 1px dashed {{input.border}};
    border-radius: {{radius.card}};
}
QWidget#stripContent {
    background: transparent;
}
QFrame#imageTile {
    background: {{surface.raised}};
    border: 1px solid {{border.subtle}};
    border-radius: {{radius.control}};
}
QFrame#imageTile:hover {
    background: {{surface.overlay}};
    border-color: {{border.strong}};
}
QFrame#imageTile[state="running"] {
    border-color: {{focus.ringSoft}};
}
QFrame#imageTile[state="failed"] {
    border-color: {{state.dangerBorder}};
}
QLabel#tileImage {
    background: {{surface.canvas}};
    border: 1px solid {{border.subtle}};
    border-radius: {{radius.control}};
    color: {{text.tertiary}};
    font-size: {{type.caption.size}};
}
QLabel#tileCaption {
    background: transparent;
    color: {{text.tertiary}};
    font-size: {{type.caption.size}};
}
QFrame#imageTile[state="done"] QLabel#tileCaption {
    color: {{state.success}};
}
QFrame#imageTile[state="failed"] QLabel#tileCaption {
    color: {{state.danger}};
}
QPushButton#tileRemove {
    background: {{surface.overlay}};
    color: {{text.tertiary}};
    border: 1px solid {{border.subtle}};
    border-radius: 10px;
    padding: 0;
    min-width: 20px;
    max-width: 20px;
    min-height: 20px;
    max-height: 20px;
    font-size: {{type.caption.size}};
}
QPushButton#tileRemove:hover {
    background: {{state.dangerBg}};
    color: {{state.danger}};
    border-color: {{state.dangerBorder}};
}
QLabel#stripPlaceholder {
    border: none;
    background: transparent;
    color: {{text.tertiary}};
    font-size: {{type.caption.size}};
}
QLabel#cardTitle {
    color: {{text.primary}};
    font-size: {{type.title.size}};
    font-weight: {{type.title.weight}};
    background: transparent;
}
QFrame#titleAccent {
    background: {{accent.brand}};
    border: none;
    border-radius: 2px;
}
QLabel#cardSubtitle {
    color: {{text.tertiary}};
    font-size: {{type.caption.size}};
    font-weight: {{type.caption.weight}};
    background: transparent;
}
QLabel#fieldLabel {
    color: {{text.tertiary}};
    font-size: {{type.caption.size}};
    background: transparent;
}
QLabel#metricValue {
    color: {{text.primary}};
    font-size: {{type.body.size}};
    font-weight: {{type.body.weight}};
    background: transparent;
}
QFrame#cardDivider {
    background: {{border.subtle}};
    border: none;
    max-height: 1px;
    min-height: 1px;
}
QPlainTextEdit#logView {
    background: {{surface.inset}};
    border: 1px solid {{input.border}};
    border-radius: {{radius.card}};
    padding: {{space.sm}};
    font-size: {{type.mono.size}};
}

QPushButton {
    background: {{action.secondaryBg}};
    color: {{action.secondaryText}};
    border: 1px solid {{action.secondaryBorder}};
    border-radius: {{radius.control}};
    padding: 0 {{space.sm}};
    min-height: 30px;
    max-height: 30px;
    font-size: {{type.label.size}};
    font-weight: {{type.label.weight}};
}
QPushButton:hover {
    background: {{action.secondaryBgHover}};
    border-color: {{action.secondaryBorderHover}};
}
QPushButton:pressed {
    background: {{action.secondaryBgPressed}};
}
QPushButton[focusVisible="true"]:focus {
    border-color: {{focus.ringSoft}};
}
QPushButton:disabled {
    color: {{disabled.text}};
    background: {{disabled.bg}};
    border-color: {{disabled.border}};
}
QPushButton#primary {
    background: {{action.primaryBg}};
    color: {{action.primaryText}};
    border-color: {{action.primaryBg}};
    font-weight: 600;
}
QPushButton#primary:hover {
    background: {{action.primaryBgHover}};
    border-color: {{action.primaryBgHover}};
}
QPushButton#primary:pressed {
    background: {{action.primaryBgPressed}};
    border-color: {{action.primaryBgPressed}};
}
QPushButton#primary[focusVisible="true"]:focus {
    border-color: {{focus.onAccent}};
}
QPushButton#primary:disabled {
    color: {{disabled.text}};
    background: {{disabled.bg}};
    border-color: {{disabled.border}};
}
QPushButton#ghost {
    background: transparent;
    color: {{action.ghostText}};
    border-color: {{action.secondaryBorder}};
    padding: 0 {{space.xs}};
}
QPushButton#ghost:hover {
    background: {{action.ghostBgHover}};
    color: {{text.primary}};
    border-color: {{action.secondaryBorderHover}};
}
QPushButton#ghost:pressed {
    background: {{action.ghostBgPressed}};
}
QPushButton#ghost:checked {
    background: {{action.ghostBgPressed}};
    color: {{text.primary}};
    border-color: {{action.secondaryBorder}};
}
QPushButton#ghost[focusVisible="true"]:focus {
    border-color: {{focus.ringSoft}};
}
QPushButton#ghost:disabled {
    color: {{disabled.text}};
    background: transparent;
    border-color: {{disabled.border}};
}
QPushButton#danger {
    background: {{action.dangerBg}};
    color: {{action.dangerText}};
    border-color: {{action.dangerBg}};
    font-weight: 600;
}
QPushButton#danger:hover {
    background: {{action.dangerBgHover}};
    border-color: {{action.dangerBgHover}};
}
QPushButton#danger:pressed {
    background: {{action.dangerBgPressed}};
    border-color: {{action.dangerBgPressed}};
}
QPushButton#danger[focusVisible="true"]:focus {
    border-color: {{focus.onAccent}};
}
QPushButton#danger:disabled {
    color: {{disabled.text}};
    background: {{disabled.bg}};
    border-color: {{disabled.border}};
}

QLineEdit, QComboBox, QPlainTextEdit, QListWidget {
    background: {{surface.inset}};
    border: 1px solid {{input.border}};
    border-radius: {{radius.input}};
    padding: {{space.xxs}} {{space.xs}};
    selection-background-color: {{selection.bg}};
    selection-color: {{selection.text}};
    placeholder-text-color: {{input.placeholder}};
}
QLineEdit[focusVisible="true"]:focus,
QComboBox[focusVisible="true"]:focus,
QSpinBox[focusVisible="true"]:focus,
QPlainTextEdit[focusVisible="true"]:focus,
QListWidget[focusVisible="true"]:focus {
    border-color: {{focus.ringSoft}};
}

/* 分钟输入框：扁平描边，右侧箭头由 gui/spinbox.py 自绘 */
QSpinBox {
    background: {{surface.inset}};
    border: 1px solid {{input.border}};
    border-radius: {{radius.input}};
    padding: 0 20px 0 {{space.xs}};
    min-height: 24px;
    color: {{text.primary}};
    selection-background-color: {{selection.bg}};
    selection-color: {{selection.text}};
}
QSpinBox:disabled {
    color: {{disabled.text}};
    background: {{disabled.bg}};
    border-color: {{disabled.border}};
}

/* 下拉框：扁平描边 + 自绘 chevron（见 gui/combo.py），弹窗列表用中性圆角高亮 */
QComboBox {
    padding: 0 24px 0 {{space.xs}};
    min-height: 24px;
}
QComboBox:hover {
    border-color: {{border.strong}};
}
QComboBox:disabled {
    color: {{disabled.text}};
    background: {{disabled.bg}};
    border-color: {{disabled.border}};
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 22px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: none;
    border: none;
    width: 0;
    height: 0;
}
QComboBox QAbstractItemView {
    background: {{surface.overlay}};
    color: {{text.primary}};
    border: 1px solid {{border.default}};
    border-radius: {{radius.menu}};
    padding: {{space.xxs}};
    outline: none;
}
QListWidget {
    padding: {{space.xxs}};
}
QListWidget::item {
    padding: {{space.xs}};
    border-radius: {{radius.control}};
}
QListWidget::item:hover {
    background: {{list.itemHover}};
}
QListWidget::item:selected {
    background: {{selection.bgSoft}};
    color: {{text.primary}};
}
QCheckBox {
    spacing: {{space.xs}};
    color: {{text.secondary}};
    font-size: {{type.label.size}};
}
QCheckBox:disabled {
    color: {{disabled.text}};
}

QProgressBar {
    border: 1px solid {{border.subtle}};
    border-radius: {{radius.control}};
    background: {{progress.track}};
    color: {{progress.text}};
    text-align: center;
    height: 18px;
    font-size: {{type.caption.size}};
}
QProgressBar::chunk {
    background: {{progress.chunk}};
    border-radius: 5px;
}

QMenu {
    background: {{menu.bg}};
    border: 1px solid {{border.default}};
    border-radius: {{radius.menu}};
    padding: {{space.xxs}};
}
QMenu::item {
    padding: {{space.xs}} {{space.lg}};
    border-radius: {{radius.control}};
}
QMenu::item:selected {
    background: {{selection.bgSoft}};
    color: {{text.primary}};
}
QMenu::separator {
    height: 1px;
    background: {{border.subtle}};
    margin: {{space.xxs}} {{space.xs}};
}
QToolTip {
    background: {{tooltip.bg}};
    color: {{tooltip.text}};
    border: 1px solid {{border.default}};
    padding: {{space.xxs}} {{space.xs}};
}

QStatusBar {
    background: {{status.bg}};
    color: {{status.text}};
    border-top: 1px solid {{status.border}};
    font-size: {{type.caption.size}};
}
QStatusBar QLabel {
    color: {{status.text}};
}
QStatusBar::item {
    border: none;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: {{scrollbar.handle}};
    border-radius: 4px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover {
    background: {{scrollbar.handleHover}};
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: {{scrollbar.handle}};
    border-radius: 4px;
    min-width: 32px;
}
QScrollBar::handle:horizontal:hover {
    background: {{scrollbar.handleHover}};
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0;
    height: 0;
}
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
}

QMessageBox {
    background: {{surface.raised}};
}
QMessageBox QLabel {
    font-size: {{type.body.size}};
}
QMessageBox QPushButton {
    min-width: 72px;
}

/* -------------------------------------------------------------------------
   Client activation gate
   ------------------------------------------------------------------------- */
QDialog#licenseDialog {
    background: transparent;
}
QFrame#licenseWindow {
    background: {{license.canvas}};
    border: 1px solid {{license.borderStrong}};
    border-radius: 16px;
}
QLabel#licenseBrandMark {
    background: {{license.primaryBg}};
    color: {{license.primaryText}};
    border-radius: 10px;
    font-size: {{type.title.size}};
    font-weight: 600;
}
QLabel#licenseBrandName {
    color: {{license.text}};
    font-size: {{type.title.size}};
    font-weight: 600;
}
QLabel#licenseBrandMeta {
    color: {{license.textMuted}};
    font-size: {{type.caption.size}};
}
QFrame#licenseCard {
    background: {{license.surface}};
    border: 1px solid {{license.border}};
    border-radius: {{radius.card}};
}
QLabel#licenseHeading {
    color: {{license.text}};
    font-size: {{type.display.size}};
    font-weight: 600;
}
QLabel#licenseSubtitle {
    color: {{license.textSecondary}};
    font-size: {{type.body.size}};
}
QFrame#licenseStatusBar {
    background: {{license.surfaceMuted}};
    border: 1px solid {{license.border}};
    border-radius: {{radius.control}};
}
QLabel#licenseStatus {
    color: {{license.textSecondary}};
    font-size: {{type.caption.size}};
}
QLabel#licenseStatusDot {
    background: {{license.textMuted}};
    border-radius: 3px;
    min-width: 6px;
    max-width: 6px;
    min-height: 6px;
    max-height: 6px;
}
QLabel#licenseStatusDot[state="busy"] {
    background: {{license.primaryBg}};
}
QLabel#licenseStatusDot[state="success"] {
    background: {{license.success}};
}
QLabel#licenseStatusDot[state="error"] {
    background: {{license.error}};
}
QLabel#licenseFieldLabel {
    color: {{license.text}};
    font-size: {{type.label.size}};
    font-weight: 600;
}
QDialog#licenseDialog QLineEdit {
    background: {{license.inputBg}};
    border: 1px solid {{license.inputBorder}};
    border-radius: 10px;
    padding: 8px 10px;
    min-height: 20px;
    color: {{license.text}};
    selection-background-color: {{license.primaryBg}};
    selection-color: {{license.primaryText}};
}
QDialog#licenseDialog QLineEdit:hover {
    border-color: {{license.inputBorderHover}};
}
QDialog#licenseDialog QLineEdit[focusVisible="true"]:focus {
    border-color: {{license.focus}};
}
QDialog#licenseDialog QLineEdit:disabled {
    background: {{license.surfaceMuted}};
    color: {{license.textMuted}};
}
QFrame#licenseDeviceCard {
    background: {{license.surfaceMuted}};
    border: 1px solid {{license.border}};
    border-radius: 10px;
}
QLabel#licenseDeviceLabel {
    color: {{license.textMuted}};
    font-size: {{type.caption.size}};
    font-weight: 600;
}
QLabel#licenseDeviceHint {
    color: {{license.textMuted}};
    font-size: {{type.caption.size}};
}
QLineEdit#licenseDeviceValue {
    background: transparent;
    border: none;
    padding: 0;
    min-height: 18px;
    color: {{license.text}};
    font-size: {{type.mono.size}};
}
QLineEdit#licenseDeviceValue:hover {
    border: none;
}
QLineEdit#licenseDeviceValue[focusVisible="true"]:focus {
    border: none;
}
QPushButton#licenseCopyButton {
    background: transparent;
    color: {{license.textSecondary}};
    border: 1px solid {{license.border}};
    border-radius: 6px;
    min-height: 24px;
    max-height: 24px;
    padding: 0 8px;
    font-size: {{type.caption.size}};
}
QPushButton#licenseCopyButton:hover {
    background: {{license.ghostHover}};
    color: {{license.text}};
}
QPushButton#licenseCopyButton[focusVisible="true"]:focus {
    border-color: {{license.focus}};
}
QPushButton#licenseCopyButton:disabled {
    color: {{license.textMuted}};
    background: transparent;
}
QToolButton#licenseAdvanced {
    background: transparent;
    color: {{license.textSecondary}};
    border: none;
    border-radius: 6px;
    padding: 4px 6px;
    font-size: {{type.caption.size}};
}
QToolButton#licenseAdvanced:hover,
QToolButton#licenseAdvanced:checked {
    background: {{license.ghostHover}};
    color: {{license.text}};
}
QToolButton#licenseAdvanced[focusVisible="true"]:focus {
    border: 1px solid {{license.focus}};
}
QFrame#licenseDivider {
    background: {{license.border}};
    border: none;
    min-height: 1px;
    max-height: 1px;
}
QPushButton#licensePrimary {
    background: {{license.primaryBg}};
    color: {{license.primaryText}};
    border: 1px solid {{license.primaryBg}};
    border-radius: 10px;
    min-height: 38px;
    max-height: 38px;
    padding: 0 18px;
    font-size: {{type.body.size}};
    font-weight: 600;
}
QPushButton#licensePrimary:hover {
    background: {{license.primaryBgHover}};
    border-color: {{license.primaryBgHover}};
}
QPushButton#licensePrimary:pressed {
    background: {{license.primaryBgPressed}};
    border-color: {{license.primaryBgPressed}};
}
QPushButton#licensePrimary[focusVisible="true"]:focus {
    border-color: {{license.focus}};
}
QPushButton#licensePrimary:disabled {
    background: {{disabled.bg}};
    color: {{disabled.text}};
    border-color: {{disabled.border}};
}
QPushButton#licenseGhost {
    background: transparent;
    color: {{license.textSecondary}};
    border: 1px solid transparent;
    border-radius: 10px;
    min-height: 38px;
    max-height: 38px;
    padding: 0 12px;
    font-size: {{type.body.size}};
}
QPushButton#licenseGhost:hover {
    background: {{license.ghostHover}};
    color: {{license.text}};
}
QPushButton#licenseGhost[focusVisible="true"]:focus {
    border-color: {{license.focus}};
}
QPushButton#licenseGhost:disabled {
    color: {{license.textMuted}};
    background: transparent;
}
QLabel#licenseFooterNote {
    color: {{license.textMuted}};
    font-size: {{type.caption.size}};
}
QLabel#licenseError {
    color: {{license.error}};
    background: {{license.errorBg}};
    border: 1px solid {{license.errorBorder}};
    border-radius: 8px;
    padding: 8px 10px;
    font-size: {{type.caption.size}};
}

/* -------------------------------------------------------------------------
   Shared frameless dialogs
   ------------------------------------------------------------------------- */
QDialog#messageDialog,
QDialog#previewDialog {
    background: transparent;
}
QFrame#dialogWindow,
QFrame#previewWindow {
    background: {{license.surface}};
    border: 1px solid {{license.borderStrong}};
    border-radius: 14px;
}
QLabel#dialogBadge {
    background: {{license.surfaceMuted}};
    color: {{license.text}};
    border: 1px solid {{license.border}};
    border-radius: 16px;
    font-size: {{type.title.size}};
    font-weight: 600;
}
QLabel#dialogBadge[level="error"] {
    background: {{license.errorBg}};
    color: {{license.error}};
    border-color: {{license.errorBorder}};
}
QLabel#dialogTitle {
    color: {{license.text}};
    font-size: {{type.title.size}};
    font-weight: 600;
}
QLabel#dialogBody {
    color: {{license.textSecondary}};
    font-size: {{type.body.size}};
}
QPushButton#dialogPrimary {
    background: {{license.primaryBg}};
    color: {{license.primaryText}};
    border: 1px solid {{license.primaryBg}};
    border-radius: 10px;
    min-height: 38px;
    max-height: 38px;
    padding: 0 18px;
    font-size: {{type.body.size}};
    font-weight: 600;
}
QPushButton#dialogPrimary:hover {
    background: {{license.primaryBgHover}};
    border-color: {{license.primaryBgHover}};
}
QPushButton#dialogPrimary:pressed {
    background: {{license.primaryBgPressed}};
    border-color: {{license.primaryBgPressed}};
}
QPushButton#dialogPrimary[focusVisible="true"]:focus {
    border-color: {{license.focus}};
}
QPushButton#dialogPrimary:disabled {
    background: {{disabled.bg}};
    color: {{disabled.text}};
    border-color: {{disabled.border}};
}
QPushButton#dialogGhost {
    background: transparent;
    color: {{license.textSecondary}};
    border: 1px solid transparent;
    border-radius: 10px;
    min-height: 38px;
    max-height: 38px;
    padding: 0 12px;
    font-size: {{type.body.size}};
}
QPushButton#dialogGhost:hover {
    background: {{license.ghostHover}};
    color: {{license.text}};
}
QPushButton#dialogGhost[focusVisible="true"]:focus {
    border-color: {{license.focus}};
}
QPushButton#dialogGhost:disabled {
    color: {{license.textMuted}};
    background: transparent;
}
QScrollArea#previewArea {
    background: {{license.surfaceMuted}};
    border: 1px solid {{license.border}};
    border-radius: 10px;
}
"""
