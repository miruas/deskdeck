from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget

from deskdeck.constants import BUTTON_IDS
from deskdeck.models import button_gui_label, summarize_action


class KeymapCard(QFrame):
    double_clicked = Signal(int)

    def __init__(self, button_id: int) -> None:
        super().__init__()
        self.button_id = button_id
        self.setObjectName("KeymapCard")
        self.setMinimumHeight(116)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        self.label = QLabel(button_gui_label(button_id))
        self.label.setObjectName("KeycapLabel")
        self.name = QLabel("Unassigned")
        self.name.setObjectName("SectionTitle")
        self.action = QLabel("None")
        self.action.setObjectName("MutedText")

        layout.addWidget(self.label)
        layout.addWidget(self.name)
        layout.addWidget(self.action)

    def set_config(self, config: dict[str, Any]) -> None:
        self.name.setText(str(config.get("name", "Unassigned")))
        self.action.setText(f"Action: {summarize_action(config.get('action'))}")

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self.double_clicked.emit(self.button_id)
        event.accept()


class KeymapPage(QWidget):
    edit_key_requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._cards: dict[int, KeymapCard] = {}

        root = QFrame()
        root.setObjectName("Panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(root)

        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(22, 22, 22, 22)
        root_layout.setSpacing(16)

        title = QLabel("Keymap")
        title.setObjectName("PageTitle")
        caption = QLabel("Double-click a key to edit it on the Device page.")
        caption.setObjectName("MutedText")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)

        for index, button_id in enumerate(BUTTON_IDS):
            row = 0 if button_id <= 5 else 1
            col = index % 5
            card = KeymapCard(button_id)
            card.double_clicked.connect(self.edit_key_requested)
            self._cards[button_id] = card
            grid.addWidget(card, row, col)

        root_layout.addWidget(title)
        root_layout.addWidget(caption)
        root_layout.addLayout(grid)
        root_layout.addStretch(1)

    def set_profile(self, profile: dict[str, Any]) -> None:
        buttons = profile.get("buttons", {})
        for button_id, card in self._cards.items():
            card.set_config(buttons.get(str(button_id), {}))
