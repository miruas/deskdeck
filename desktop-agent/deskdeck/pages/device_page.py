from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from deskdeck.constants import BUTTON_IDS
from deskdeck.widgets.action_editor import ActionEditor
from deskdeck.widgets.keycap_widget import KeycapWidget


class DevicePage(QWidget):
    save_key_requested = Signal(int, dict)
    reset_key_requested = Signal(int)
    key_selected = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._selected_button = 1
        self._keycaps: dict[int, KeycapWidget] = {}
        self._profile: dict[str, Any] = {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        preview_panel = QFrame()
        preview_panel.setObjectName("Panel")
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(22, 22, 22, 22)
        preview_layout.setSpacing(16)

        title = QLabel("Device Preview")
        title.setObjectName("PageTitle")
        caption = QLabel("Physical layout: 2 rows x 5 keys")
        caption.setObjectName("MutedText")

        grid_wrap = QWidget()
        grid = QGridLayout(grid_wrap)
        grid.setContentsMargins(0, 12, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(12)

        for index, button_id in enumerate(BUTTON_IDS):
            row = 0 if button_id <= 5 else 1
            col = index % 5
            keycap = KeycapWidget(button_id)
            keycap.clicked.connect(self._key_clicked)
            self._keycaps[button_id] = keycap
            grid.addWidget(keycap, row, col)

        preview_layout.addWidget(title)
        preview_layout.addWidget(caption)
        preview_layout.addStretch(1)
        preview_layout.addWidget(grid_wrap)
        preview_layout.addStretch(2)

        self.editor = ActionEditor()
        self.editor.save_requested.connect(self.save_key_requested)
        self.editor.reset_requested.connect(self.reset_key_requested)

        layout.addWidget(preview_panel, 3)
        layout.addWidget(self.editor, 2)

    def set_profile(self, profile: dict[str, Any]) -> None:
        self._profile = profile
        buttons = profile.get("buttons", {})
        for button_id, keycap in self._keycaps.items():
            keycap.set_button_config(buttons.get(str(button_id), {}))
        self.select_key(self._selected_button)

    def select_key(self, button_id: int) -> None:
        if button_id not in self._keycaps:
            return
        self._selected_button = button_id
        for key, widget in self._keycaps.items():
            widget.set_selected(key == button_id)
        button_config = self._profile.get("buttons", {}).get(str(button_id), {})
        self.editor.load_button(button_id, button_config)
        self.key_selected.emit(button_id)

    def set_key_pressed(self, button_id: int, pressed: bool) -> None:
        keycap = self._keycaps.get(button_id)
        if keycap is not None:
            keycap.set_physical_pressed(pressed)

    def _key_clicked(self, button_id: int) -> None:
        self.select_key(button_id)
