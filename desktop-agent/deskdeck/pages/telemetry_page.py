from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from deskdeck.display_protocol import MENU_PAGES


class LcdPreviewBox(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        self.title = QLabel(title)
        self.title.setObjectName("SectionTitle")
        self.line1 = QLabel(" " * 16)
        self.line2 = QLabel(" " * 16)
        for label in (self.line1, self.line2):
            label.setStyleSheet('font-family: Consolas, "Courier New"; font-size: 20px; letter-spacing: 0px;')
        layout.addWidget(self.title)
        layout.addWidget(self.line1)
        layout.addWidget(self.line2)

    def set_lines(self, line1: str, line2: str) -> None:
        self.line1.setText(line1)
        self.line2.setText(line2)


class TelemetryPage(QWidget):
    manual_page_requested = Signal(int)
    lcd_test_requested = Signal()
    backlight_toggle_requested = Signal()
    telemetry_toggle_requested = Signal(bool)
    force_refresh_requested = Signal()
    refresh_interval_changed = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        panel = QFrame()
        panel.setObjectName("Panel")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(panel)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        title = QLabel("Telemetry")
        title.setObjectName("PageTitle")

        preview_row = QHBoxLayout()
        self.top_preview = LcdPreviewBox("Top LCD")
        self.bottom_preview = LcdPreviewBox("Bottom LCD")
        preview_row.addWidget(self.top_preview)
        preview_row.addWidget(self.bottom_preview)

        state_grid = QGridLayout()
        self.values: dict[str, QLabel] = {}
        labels = [
            "Active page",
            "Pot raw value",
            "Pot normalized value",
            "SELECT",
            "BACK",
            "MODE",
            "Detail mode",
            "Pinned mode",
            "Auto Rotate",
            "Backlight",
        ]
        for index, label in enumerate(labels):
            name = QLabel(label)
            value = QLabel("-")
            value.setObjectName("MutedText")
            self.values[label] = value
            row = index // 2
            col = (index % 2) * 2
            state_grid.addWidget(name, row, col)
            state_grid.addWidget(value, row, col + 1)

        controls = QHBoxLayout()
        self.manual_page = QComboBox()
        for index, name in enumerate(MENU_PAGES):
            self.manual_page.addItem(name, index)
        self.refresh_interval = QSpinBox()
        self.refresh_interval.setRange(250, 60000)
        self.refresh_interval.setSingleStep(250)
        self.refresh_interval.setSuffix(" ms")
        self.telemetry_enabled = QCheckBox("Telemetry running")
        self.lcd_test = QPushButton("LCD test")
        self.backlight = QPushButton("Backlight toggle")
        self.force_refresh = QPushButton("Force refresh")
        controls.addWidget(QLabel("Manual page"))
        controls.addWidget(self.manual_page)
        controls.addWidget(QLabel("Refresh interval"))
        controls.addWidget(self.refresh_interval)
        controls.addWidget(self.telemetry_enabled)
        controls.addWidget(self.lcd_test)
        controls.addWidget(self.backlight)
        controls.addWidget(self.force_refresh)
        controls.addStretch(1)

        telemetry_frame = QFrame()
        telemetry_frame.setObjectName("Card")
        telemetry_form = QFormLayout(telemetry_frame)
        telemetry_form.setContentsMargins(16, 14, 16, 14)
        self.telemetry_summary = QLabel("No telemetry yet")
        self.telemetry_summary.setObjectName("MutedText")
        telemetry_form.addRow("Latest metrics", self.telemetry_summary)

        self.diagnostics = QPlainTextEdit()
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setMaximumHeight(120)

        layout.addWidget(title)
        layout.addLayout(preview_row)
        layout.addLayout(state_grid)
        layout.addLayout(controls)
        layout.addWidget(telemetry_frame)
        layout.addWidget(QLabel("Last I2C diagnostics"))
        layout.addWidget(self.diagnostics)
        layout.addStretch(1)

        self.manual_page.activated.connect(lambda _index: self.manual_page_requested.emit(int(self.manual_page.currentData())))
        self.lcd_test.clicked.connect(self.lcd_test_requested)
        self.backlight.clicked.connect(self.backlight_toggle_requested)
        self.telemetry_enabled.toggled.connect(self.telemetry_toggle_requested)
        self.force_refresh.clicked.connect(self.force_refresh_requested)
        self.refresh_interval.valueChanged.connect(self.refresh_interval_changed)

    def set_preview(self, payload: dict[str, Any]) -> None:
        top = payload.get("top", {}) if isinstance(payload, dict) else {}
        bottom = payload.get("bottom", {}) if isinstance(payload, dict) else {}
        self.top_preview.set_lines(str(top.get("line1", "")), str(top.get("line2", "")))
        self.bottom_preview.set_lines(str(bottom.get("line1", "")), str(bottom.get("line2", "")))

    def set_state(self, state: dict[str, Any]) -> None:
        page = int(state.get("active_page", 0))
        if self.manual_page.currentData() != page:
            index = self.manual_page.findData(page)
            if index >= 0:
                self.manual_page.blockSignals(True)
                self.manual_page.setCurrentIndex(index)
                self.manual_page.blockSignals(False)
        controls = state.get("control_states", {})
        self.values["Active page"].setText(MENU_PAGES[page] if 0 <= page < len(MENU_PAGES) else "Overview")
        self.values["Pot raw value"].setText(str(state.get("last_pot_value", 0)))
        self.values["Pot normalized value"].setText(f"{float(state.get('last_pot_normalized', 0.0)):.3f}")
        self.values["SELECT"].setText("Pressed" if controls.get("select") else "Released")
        self.values["BACK"].setText("Pressed" if controls.get("back") else "Released")
        self.values["MODE"].setText("Pressed" if controls.get("mode") else "Released")
        self.values["Detail mode"].setText("On" if state.get("detail_mode") else "Off")
        self.values["Pinned mode"].setText("On" if state.get("pinned") else "Off")
        self.values["Auto Rotate"].setText("On" if state.get("auto_rotate") else "Off")
        self.values["Backlight"].setText("On" if state.get("backlight_enabled") else "Off")

    def set_telemetry(self, telemetry: dict[str, Any]) -> None:
        cpu = telemetry.get("cpu", {})
        mem = telemetry.get("memory", {})
        gpu = telemetry.get("gpu", {})
        self.telemetry_summary.setText(
            f"CPU {cpu.get('percent', 'N/A')}% | RAM {mem.get('used_gb', 'N/A')}/{mem.get('total_gb', 'N/A')}G | "
            f"GPU {gpu.get('utilization_percent') if gpu.get('available') else 'N/A'}"
        )

    def set_diagnostics(self, lines: list[str]) -> None:
        self.diagnostics.setPlainText("\n".join(lines[-20:]))

    def set_refresh_interval(self, interval_ms: int) -> None:
        self.refresh_interval.blockSignals(True)
        self.refresh_interval.setValue(int(interval_ms))
        self.refresh_interval.blockSignals(False)

    def set_telemetry_running(self, running: bool) -> None:
        self.telemetry_enabled.blockSignals(True)
        self.telemetry_enabled.setChecked(bool(running))
        self.telemetry_enabled.blockSignals(False)
