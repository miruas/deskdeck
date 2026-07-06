from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from deskdeck.logger import LogStore
from deskdeck.widgets.log_widget import LogWidget


class LogsPage(QWidget):
    def __init__(self, log_store: LogStore) -> None:
        super().__init__()
        panel = QFrame()
        panel.setObjectName("Panel")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(panel)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        title = QLabel("Logs")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        layout.addWidget(LogWidget(log_store), 1)

