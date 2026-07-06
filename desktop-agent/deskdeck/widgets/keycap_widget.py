from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout

from deskdeck.models import button_gui_label, summarize_action


class KeycapWidget(QFrame):
    clicked = Signal(int)

    def __init__(self, button_id: int, parent: QFrame | None = None) -> None:
        super().__init__(parent)
        self.button_id = button_id
        self._selected = False
        self._physical_pressed = False
        self._mouse_pressed = False
        self._button_config: dict[str, Any] = {}

        self.setObjectName("Keycap")
        self.setProperty("selected", False)
        self.setProperty("pressed", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(104, 124)
        self.setMaximumSize(148, 144)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(6)

        self.label = QLabel(button_gui_label(button_id))
        self.label.setObjectName("KeycapLabel")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name_label = QLabel("Unassigned")
        self.name_label.setObjectName("KeycapName")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setWordWrap(True)

        self.action_label = QLabel("None")
        self.action_label.setObjectName("KeycapAction")
        self.action_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.action_label.setWordWrap(True)

        layout.addWidget(self.label)
        layout.addStretch(1)
        layout.addWidget(self.name_label)
        layout.addWidget(self.action_label)

    def set_button_config(self, button_config: dict[str, Any]) -> None:
        self._button_config = button_config
        self.name_label.setText(str(button_config.get("name", "Unassigned")))
        self.action_label.setText(summarize_action(button_config.get("action")))

    def set_selected(self, selected: bool) -> None:
        self._selected = bool(selected)
        self.setProperty("selected", self._selected)
        self._refresh_style()

    def set_physical_pressed(self, pressed: bool) -> None:
        self._physical_pressed = bool(pressed)
        self._sync_pressed_property()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._mouse_pressed = True
            self._sync_pressed_property()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._mouse_pressed:
            self._mouse_pressed = False
            self._sync_pressed_property()
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit(self.button_id)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _sync_pressed_property(self) -> None:
        self.setProperty("pressed", self._physical_pressed or self._mouse_pressed)
        self._refresh_style()

    def _refresh_style(self) -> None:
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
