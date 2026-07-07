from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QSizePolicy, QStyle, QToolButton, QVBoxLayout


class Sidebar(QFrame):
    page_selected = Signal(str)

    PAGES = (
        ("device", "Device", QStyle.StandardPixmap.SP_ComputerIcon),
        ("keymap", "Keymap", QStyle.StandardPixmap.SP_FileDialogDetailedView),
        ("profiles", "Profiles", QStyle.StandardPixmap.SP_DirIcon),
        ("connection", "Connection", QStyle.StandardPixmap.SP_DriveNetIcon),
        ("telemetry", "Telemetry", QStyle.StandardPixmap.SP_ComputerIcon),
        ("homeserver", "Homeserver", QStyle.StandardPixmap.SP_DriveHDIcon),
        ("logs", "Logs", QStyle.StandardPixmap.SP_FileDialogInfoView),
        ("settings", "Settings", QStyle.StandardPixmap.SP_FileDialogListView),
    )

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(210)
        self._buttons: dict[str, QToolButton] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(8)

        title = QLabel("DeskDeck")
        title.setObjectName("AppTitle")
        subtitle = QLabel("10-key controller")
        subtitle.setObjectName("MutedText")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(14)

        style = QApplication.style()
        for page_id, label, icon in self.PAGES:
            button = QToolButton()
            button.setObjectName("SidebarButton")
            button.setText(label)
            button.setIcon(style.standardIcon(icon))
            button.setCheckable(True)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.clicked.connect(lambda checked=False, page=page_id: self.select_page(page))
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._buttons[page_id] = button
            layout.addWidget(button)

        layout.addStretch(1)
        self.select_page("device")

    def select_page(self, page_id: str) -> None:
        for key, button in self._buttons.items():
            button.setChecked(key == page_id)
        self.page_selected.emit(page_id)
