from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class HomeserverPage(QWidget):
    test_connection_requested = Signal()
    open_terminal_requested = Signal()
    force_refresh_requested = Signal()
    save_settings_requested = Signal(dict)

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

        title = QLabel("Homeserver")
        title.setObjectName("PageTitle")

        form_frame = QFrame()
        form_frame.setObjectName("Card")
        form = QFormLayout(form_frame)
        form.setContentsMargins(16, 14, 16, 14)

        self.shortcut_path = QLineEdit()
        self.resolved_target = QLineEdit()
        self.resolved_arguments = QLineEdit()
        self.ssh_host = QLineEdit()
        self.ssh_user = QLineEdit()
        self.ssh_port = QSpinBox()
        self.ssh_port.setRange(1, 65535)
        self.identity_file = QLineEdit()
        self.refresh_interval = QSpinBox()
        self.refresh_interval.setRange(500, 60000)
        self.refresh_interval.setSuffix(" ms")
        self.timeout_seconds = QSpinBox()
        self.timeout_seconds.setRange(1, 60)
        self.timeout_seconds.setSuffix(" s")
        self.primary_disk_path = QLineEdit()
        self.secondary_disk_path = QLineEdit()
        self.services = QPlainTextEdit()
        self.services.setMaximumHeight(72)

        for widget in (self.resolved_target, self.resolved_arguments):
            widget.setReadOnly(True)

        form.addRow("Shortcut path", self.shortcut_path)
        form.addRow("Resolved target", self.resolved_target)
        form.addRow("Resolved arguments", self.resolved_arguments)
        form.addRow("SSH host", self.ssh_host)
        form.addRow("SSH user", self.ssh_user)
        form.addRow("SSH port", self.ssh_port)
        form.addRow("Identity file", self.identity_file)
        form.addRow("Refresh interval", self.refresh_interval)
        form.addRow("Timeout", self.timeout_seconds)
        form.addRow("Primary disk path", self.primary_disk_path)
        form.addRow("Secondary disk path", self.secondary_disk_path)
        form.addRow("Service list", self.services)

        controls = QHBoxLayout()
        self.test_connection = QPushButton("Test Connection")
        self.open_terminal = QPushButton("Open Homeserver Terminal")
        self.force_refresh = QPushButton("Force Refresh")
        self.save_settings = QPushButton("Save Settings")
        controls.addWidget(self.test_connection)
        controls.addWidget(self.open_terminal)
        controls.addWidget(self.force_refresh)
        controls.addWidget(self.save_settings)
        controls.addStretch(1)

        status_frame = QFrame()
        status_frame.setObjectName("Card")
        status_grid = QGridLayout(status_frame)
        status_grid.setContentsMargins(16, 14, 16, 14)
        self.values: dict[str, QLabel] = {}
        labels = [
            "Status",
            "Last update",
            "Latency",
            "CPU",
            "Temperature",
            "RAM",
            "Load",
            "Uptime",
            "Root disk",
            "Data disk",
            "Failed services",
            "Docker containers",
            "IP",
            "Last error",
        ]
        for index, label in enumerate(labels):
            name = QLabel(label)
            value = QLabel("-")
            value.setObjectName("MutedText")
            value.setWordWrap(True)
            self.values[label] = value
            row = index // 2
            col = (index % 2) * 2
            status_grid.addWidget(name, row, col)
            status_grid.addWidget(value, row, col + 1)

        layout.addWidget(title)
        layout.addWidget(form_frame)
        layout.addLayout(controls)
        layout.addWidget(status_frame)
        layout.addStretch(1)

        self.test_connection.clicked.connect(self.test_connection_requested)
        self.open_terminal.clicked.connect(self.open_terminal_requested)
        self.force_refresh.clicked.connect(self.force_refresh_requested)
        self.save_settings.clicked.connect(lambda: self.save_settings_requested.emit(self.settings()))

    def set_settings(self, settings: dict[str, Any]) -> None:
        self.shortcut_path.setText(str(settings.get("shortcut_path") or ""))
        self.resolved_target.setText(str(settings.get("resolved_target") or ""))
        self.resolved_arguments.setText(str(settings.get("resolved_arguments") or ""))
        self.ssh_host.setText(str(settings.get("ssh_host") or ""))
        self.ssh_user.setText(str(settings.get("ssh_user") or ""))
        self.ssh_port.setValue(int(settings.get("ssh_port") or 22))
        self.identity_file.setText(str(settings.get("identity_file") or ""))
        self.refresh_interval.setValue(int(settings.get("refresh_interval_ms") or 3000))
        self.timeout_seconds.setValue(int(settings.get("timeout_seconds") or 5))
        self.primary_disk_path.setText(str(settings.get("primary_disk_path") or "/"))
        self.secondary_disk_path.setText(str(settings.get("secondary_disk_path") or "/mnt/data"))
        services = settings.get("services") or ["ssh", "docker"]
        self.services.setPlainText("\n".join(str(item) for item in services))

    def settings(self) -> dict[str, Any]:
        return {
            "shortcut_path": self.shortcut_path.text().strip(),
            "resolved_target": self.resolved_target.text().strip(),
            "resolved_arguments": self.resolved_arguments.text().strip(),
            "ssh_host": self.ssh_host.text().strip(),
            "ssh_user": self.ssh_user.text().strip(),
            "ssh_port": self.ssh_port.value(),
            "identity_file": self.identity_file.text().strip(),
            "refresh_interval_ms": self.refresh_interval.value(),
            "timeout_seconds": self.timeout_seconds.value(),
            "primary_disk_path": self.primary_disk_path.text().strip() or "/",
            "secondary_disk_path": self.secondary_disk_path.text().strip() or "/mnt/data",
            "services": [line.strip() for line in self.services.toPlainText().splitlines() if line.strip()],
        }

    def set_status(self, payload: dict[str, Any]) -> None:
        status = str(payload.get("status") or "offline").upper()
        self.values["Status"].setText(status)
        self.values["Last update"].setText(str(payload.get("last_update") or "-"))
        latency = payload.get("latency_ms")
        self.values["Latency"].setText(f"{latency} ms" if latency is not None else "-")
        cpu = payload.get("cpu", {}) if isinstance(payload.get("cpu"), dict) else {}
        mem = payload.get("memory", {}) if isinstance(payload.get("memory"), dict) else {}
        docker = payload.get("docker", {}) if isinstance(payload.get("docker"), dict) else {}
        disks = payload.get("disks", {}) if isinstance(payload.get("disks"), dict) else {}
        root = disks.get("primary", {}) if isinstance(disks.get("primary"), dict) else {}
        data = disks.get("secondary", {}) if isinstance(disks.get("secondary"), dict) else {}
        self.values["CPU"].setText(f"{cpu.get('percent', 'N/A')}%")
        self.values["Temperature"].setText(f"{cpu.get('temperature_c', 'N/A')}C")
        self.values["RAM"].setText(f"{mem.get('used_gb', 'N/A')}/{mem.get('total_gb', 'N/A')}G")
        load = payload.get("load") or []
        self.values["Load"].setText(" ".join(str(item) for item in load[:3]) if isinstance(load, list) else "N/A")
        self.values["Uptime"].setText(str(payload.get("uptime") or "-"))
        self.values["Root disk"].setText(self._disk_text(root))
        self.values["Data disk"].setText(self._disk_text(data))
        self.values["Failed services"].setText(str(payload.get("failed_systemd_services", "N/A")))
        self.values["Docker containers"].setText(
            f"{docker.get('running')}/{docker.get('total')}" if docker.get("available") else "N/A"
        )
        self.values["IP"].setText(str(payload.get("primary_ip") or "N/A"))
        self.values["Last error"].setText(str(payload.get("last_error") or "-"))

    @staticmethod
    def _disk_text(disk: dict[str, Any]) -> str:
        if not disk.get("available"):
            return "N/A"
        total = int(disk.get("total_bytes") or 0) / (1024**3)
        used = int(disk.get("used_bytes") or 0) / (1024**3)
        return f"{used:.1f}/{total:.1f}G {disk.get('percent', 0)}%"
