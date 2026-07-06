from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class StatusCard(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("StatusCard")
        self.setProperty("connected", False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(5)

        self.title = QLabel("Disconnected")
        self.title.setObjectName("SectionTitle")
        self.port = QLabel("No device connected")
        self.port.setObjectName("MutedText")
        self.details = QLabel("")
        self.details.setObjectName("MutedText")
        self.ready = QLabel("")
        self.ready.setObjectName("MutedText")

        layout.addWidget(self.title)
        layout.addWidget(self.port)
        layout.addWidget(self.details)
        layout.addWidget(self.ready)

    def set_status(self, connected: bool, port: str | None, baud_rate: int, arduino_ready: bool) -> None:
        self.setProperty("connected", connected)
        if connected:
            self.title.setText("Connected")
            self.port.setText(port or "Unknown port")
            self.details.setText(f"{baud_rate} baud")
            self.ready.setText("Arduino Ready" if arduino_ready else "Waiting for Arduino ready")
        else:
            self.title.setText("Disconnected")
            self.port.setText("No device connected")
            self.details.setText("")
            self.ready.setText("")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
