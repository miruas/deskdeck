from __future__ import annotations

from typing import Any, Callable

from deskdeck.constants import ACTION_NONE, BUTTON_IDS
from deskdeck.models import ButtonOutcome, button_gui_label


class ButtonController:
    """Convert Arduino button state events into single-action outcomes."""

    def __init__(self, button_config_provider: Callable[[int], dict[str, Any]]) -> None:
        self.button_config_provider = button_config_provider
        self.pressed_buttons: set[int] = set()

    def handle_event(self, payload: dict[str, Any]) -> ButtonOutcome:
        if not isinstance(payload, dict):
            return self._warning(None, "Invalid event payload")
        if payload.get("type") != "button":
            return self._warning(None, "Unsupported event type")

        try:
            button_id = int(payload.get("id"))
        except (TypeError, ValueError):
            return self._warning(None, "Invalid button id")

        if button_id not in BUTTON_IDS:
            return self._warning(button_id, f"Button id out of range: {button_id}")

        action = str(payload.get("action", "")).lower().strip()
        if action == "pressed":
            return self._pressed(button_id)
        if action == "released":
            return self._released(button_id)
        return self._warning(button_id, f"Unknown button action: {action}")

    @staticmethod
    def gui_label(button_id: int) -> str:
        return button_gui_label(button_id)

    def _pressed(self, button_id: int) -> ButtonOutcome:
        if button_id in self.pressed_buttons:
            return self._warning(button_id, f"Duplicate pressed event for key {button_gui_label(button_id)}")
        self.pressed_buttons.add(button_id)
        config = self.button_config_provider(button_id)
        return ButtonOutcome(
            event_type="pressed",
            button_id=button_id,
            gui_label=button_gui_label(button_id),
            action_config=config.get("action", {"type": ACTION_NONE}),
            message=f"Key {button_gui_label(button_id)} pressed",
        )

    def _released(self, button_id: int) -> ButtonOutcome:
        if button_id not in self.pressed_buttons:
            return self._warning(button_id, f"Released without pressed for key {button_gui_label(button_id)}")
        self.pressed_buttons.remove(button_id)
        return ButtonOutcome(
            event_type="released",
            button_id=button_id,
            gui_label=button_gui_label(button_id),
            message=f"Key {button_gui_label(button_id)} released",
        )

    def _warning(self, button_id: int | None, message: str) -> ButtonOutcome:
        return ButtonOutcome(
            event_type="warning",
            button_id=button_id,
            gui_label=button_gui_label(button_id) if isinstance(button_id, int) else "?",
            message=message,
        )
