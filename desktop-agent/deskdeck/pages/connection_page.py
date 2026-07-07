from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from deskdeck.models import SerialPortInfo
from deskdeck.widgets.status_card import StatusCard


class ConnectionPage(QWidget):
    refresh_requested = Signal()
    connect_requested = Signal(str, int, bool, int)
    disconnect_requested = Signal()
    settings_changed = Signal(dict)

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

        title = QLabel("Connection")
        title.setObjectName("PageTitle")
        self.status_card = StatusCard()

        self.port_combo = QComboBox()
        self.refresh_button = QPushButton("Refresh Ports")
        self.baud_rate = QSpinBox()
        self.baud_rate.setRange(1200, 2000000)
        self.baud_rate.setValue(115200)
        self.auto_reconnect = QCheckBox("Auto Reconnect")
        self.auto_reconnect.setChecked(True)
        self.reconnect_interval = QSpinBox()
        self.reconnect_interval.setRange(1, 60)
        self.reconnect_interval.setSuffix(" s")
        self.reconnect_interval.setValue(2)
        self.auto_connect_startup = QCheckBox("Auto Connect on Startup")

        port_row = QHBoxLayout()
        port_row.addWidget(self.port_combo, 1)
        port_row.addWidget(self.refresh_button)

        form = QFormLayout()
        form.setSpacing(9)
        form.addRow("COM port", port_row)
        form.addRow("Baud Rate", self.baud_rate)
        form.addRow("", self.auto_reconnect)
        form.addRow("Reconnect interval", self.reconnect_interval)
        form.addRow("", self.auto_connect_startup)

        buttons = QHBoxLayout()
        self.connect_button = QPushButton("Connect")
        self.connect_button.setObjectName("PrimaryButton")
        self.disconnect_button = QPushButton("Disconnect")
        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.disconnect_button)
        buttons.addStretch(1)

        stats = QFrame()
        stats.setObjectName("Card")
        stats_layout = QFormLayout(stats)
        stats_layout.setContentsMargins(16, 14, 16, 14)
        self.ready_value = QLabel("No")
        self.last_message_value = QLabel("Never")
        self.total_value = QLabel("0")
        self.outbound_value = QLabel("0")
        self.last_write_value = QLabel("Never")
        self.invalid_value = QLabel("0")
        self.unknown_value = QLabel("0")
        self.capabilities_value = QLabel("Unknown")
        for label in (
            self.ready_value,
            self.last_message_value,
            self.total_value,
            self.outbound_value,
            self.last_write_value,
            self.invalid_value,
            self.unknown_value,
            self.capabilities_value,
        ):
            label.setObjectName("MutedText")
        stats_layout.addRow("Arduino ready", self.ready_value)
        stats_layout.addRow("Last message", self.last_message_value)
        stats_layout.addRow("Total messages", self.total_value)
        stats_layout.addRow("Outbound messages", self.outbound_value)
        stats_layout.addRow("Last write", self.last_write_value)
        stats_layout.addRow("Invalid JSON", self.invalid_value)
        stats_layout.addRow("Unknown messages", self.unknown_value)
        stats_layout.addRow("Capabilities", self.capabilities_value)

        self.diagnostics = QPlainTextEdit()
        self.diagnostics.setReadOnly(True)
        self.diagnostics.setMaximumHeight(110)

        layout.addWidget(title)
        layout.addWidget(self.status_card)
        layout.addLayout(form)
        layout.addLayout(buttons)
        layout.addWidget(stats)
        layout.addWidget(QLabel("I2C / LCD Diagnostics"))
        layout.addWidget(self.diagnostics)
        layout.addStretch(1)

        self.refresh_button.clicked.connect(self.refresh_requested)
        self.connect_button.clicked.connect(self._connect)
        self.disconnect_button.clicked.connect(self.disconnect_requested)
        self.auto_connect_startup.stateChanged.connect(self._settings_changed)
        self.auto_reconnect.stateChanged.connect(self._settings_changed)
        self.reconnect_interval.valueChanged.connect(self._settings_changed)
        self.baud_rate.valueChanged.connect(self._settings_changed)

    def set_serial_config(self, config: dict) -> None:
        self.baud_rate.setValue(int(config.get("baud_rate", 115200)))
        self.auto_reconnect.setChecked(bool(config.get("auto_reconnect", True)))
        self.reconnect_interval.setValue(int(config.get("reconnect_interval_seconds", 2)))

    def set_auto_connect_startup(self, enabled: bool) -> None:
        self.auto_connect_startup.setChecked(enabled)

    def set_ports(self, ports: list[SerialPortInfo], selected_port: str | None = None) -> None:
        current = selected_port or self.current_port()
        self.port_combo.clear()
        for port in ports:
            label = f"{port.port} - {port.description}" if port.description else port.port
            self.port_combo.addItem(label, port.port)
        if current:
            index = self.port_combo.findData(current)
            if index >= 0:
                self.port_combo.setCurrentIndex(index)

    def current_port(self) -> str:
        return str(self.port_combo.currentData() or "")

    def set_status(self, connected: bool, port: str | None, baud_rate: int, arduino_ready: bool) -> None:
        self.status_card.set_status(connected, port, baud_rate, arduino_ready)

    def set_stats(self, stats: dict) -> None:
        self.ready_value.setText("Yes" if stats.get("arduino_ready") else "No")
        last = stats.get("last_message_time")
        if isinstance(last, datetime):
            self.last_message_value.setText(last.strftime("%H:%M:%S"))
        else:
            self.last_message_value.setText("Never")
        last_write = stats.get("last_write_time")
        if isinstance(last_write, datetime):
            self.last_write_value.setText(last_write.strftime("%H:%M:%S"))
        else:
            self.last_write_value.setText("Never")
        self.total_value.setText(str(stats.get("total_messages", 0)))
        self.outbound_value.setText(str(stats.get("outbound_message_count", 0)))
        self.invalid_value.setText(str(stats.get("invalid_json_count", 0)))
        self.unknown_value.setText(str(stats.get("unknown_message_count", 0)))
        capabilities = stats.get("device_capabilities") or {}
        if isinstance(capabilities, dict) and capabilities:
            self.capabilities_value.setText(
                f"{capabilities.get('device', 'Device')} fw {capabilities.get('firmware_version', '?')} | "
                f"macros {capabilities.get('macro_buttons', '?')} controls {capabilities.get('control_buttons', '?')} "
                f"LCD {capabilities.get('lcd_count', '?')}"
            )
        else:
            self.capabilities_value.setText("Unknown")
        diagnostics = stats.get("diagnostics", [])
        if isinstance(diagnostics, list):
            self.diagnostics.setPlainText("\n".join(str(line) for line in diagnostics[-20:]))
        self.set_status(
            bool(stats.get("connected")),
            stats.get("port"),
            int(stats.get("baud_rate", 115200)),
            bool(stats.get("arduino_ready")),
        )

    def _connect(self) -> None:
        self.connect_requested.emit(
            self.current_port(),
            int(self.baud_rate.value()),
            self.auto_reconnect.isChecked(),
            int(self.reconnect_interval.value()),
        )

    def _settings_changed(self) -> None:
        self.settings_changed.emit(
            {
                "baud_rate": int(self.baud_rate.value()),
                "auto_reconnect": self.auto_reconnect.isChecked(),
                "reconnect_interval_seconds": int(self.reconnect_interval.value()),
                "auto_connect_on_startup": self.auto_connect_startup.isChecked(),
            }
        )
