from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class SettingsPage(QWidget):
    save_settings_requested = Signal(dict)
    open_config_dir_requested = Signal()
    reload_config_requested = Signal()
    reset_settings_requested = Signal()

    def __init__(self, config_path: Path) -> None:
        super().__init__()
        self.config_path = config_path

        panel = QFrame()
        panel.setObjectName("Panel")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(panel)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        title = QLabel("Settings")
        title.setObjectName("PageTitle")

        self.theme = QComboBox()
        self.theme.addItem("Dark", "dark")
        self.accent = QLineEdit()
        self.start_minimized = QCheckBox("Start minimized")
        self.minimize_to_tray = QCheckBox("Minimize to tray")
        self.auto_connect = QCheckBox("Auto connect on startup")
        self.confirm_dangerous = QCheckBox("Confirm dangerous actions")
        self.telemetry_enabled = QCheckBox("Send local PC telemetry to Arduino")
        self.telemetry_interval = QSpinBox()
        self.telemetry_interval.setRange(250, 60000)
        self.telemetry_interval.setSingleStep(250)
        self.telemetry_interval.setSuffix(" ms")
        self.telemetry_disk_path = QLineEdit()
        self.config_location = QLineEdit(str(config_path))
        self.config_location.setReadOnly(True)

        form = QFormLayout()
        form.setSpacing(9)
        form.addRow("Theme", self.theme)
        form.addRow("Accent color", self.accent)
        form.addRow("", self.start_minimized)
        form.addRow("", self.minimize_to_tray)
        form.addRow("", self.auto_connect)
        form.addRow("", self.confirm_dangerous)
        form.addRow("", self.telemetry_enabled)
        form.addRow("Telemetry interval", self.telemetry_interval)
        form.addRow("Telemetry disk path", self.telemetry_disk_path)
        form.addRow("Config file location", self.config_location)

        buttons = QHBoxLayout()
        self.save = QPushButton("Save Settings")
        self.save.setObjectName("PrimaryButton")
        self.open_dir = QPushButton("Open config directory")
        self.reload = QPushButton("Reload config")
        self.reset = QPushButton("Reset application settings")
        self.reset.setObjectName("DangerButton")
        buttons.addWidget(self.save)
        buttons.addWidget(self.open_dir)
        buttons.addWidget(self.reload)
        buttons.addWidget(self.reset)
        buttons.addStretch(1)

        layout.addWidget(title)
        layout.addLayout(form)
        layout.addLayout(buttons)
        layout.addStretch(1)

        self.save.clicked.connect(self._save)
        self.open_dir.clicked.connect(self.open_config_dir_requested)
        self.reload.clicked.connect(self.reload_config_requested)
        self.reset.clicked.connect(self.reset_settings_requested)

    def load_config(self, config: dict) -> None:
        app = config.get("application", {})
        index = self.theme.findData(app.get("theme", "dark"))
        self.theme.setCurrentIndex(max(index, 0))
        self.accent.setText(str(app.get("accent_color", "#5B8CFF")))
        self.start_minimized.setChecked(bool(app.get("start_minimized", False)))
        self.minimize_to_tray.setChecked(bool(app.get("minimize_to_tray", False)))
        self.auto_connect.setChecked(bool(app.get("auto_connect_on_startup", False)))
        self.confirm_dangerous.setChecked(bool(app.get("confirm_dangerous_actions", True)))
        telemetry = config.get("telemetry", {})
        self.telemetry_enabled.setChecked(bool(telemetry.get("enabled", True)))
        self.telemetry_interval.setValue(int(telemetry.get("refresh_interval_ms", 1000)))
        self.telemetry_disk_path.setText(str(telemetry.get("disk_path", "C:\\")))
        self.config_location.setText(str(self.config_path))

    def _save(self) -> None:
        self.save_settings_requested.emit(
            {
                "application": {
                    "theme": self.theme.currentData(),
                    "accent_color": self.accent.text().strip() or "#5B8CFF",
                    "start_minimized": self.start_minimized.isChecked(),
                    "minimize_to_tray": self.minimize_to_tray.isChecked(),
                    "auto_connect_on_startup": self.auto_connect.isChecked(),
                    "confirm_dangerous_actions": self.confirm_dangerous.isChecked(),
                },
                "telemetry": {
                    "enabled": self.telemetry_enabled.isChecked(),
                    "refresh_interval_ms": int(self.telemetry_interval.value()),
                    "disk_path": self.telemetry_disk_path.text().strip() or "C:\\",
                },
                "input": {},
            }
        )
