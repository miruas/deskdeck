from __future__ import annotations

from deskdeck.button_controller import ButtonController


def _configs():
    return {
        1: {
            "action": {"type": "launch", "path": "notepad.exe", "args": []},
        },
        2: {
            "action": {"type": "hotkey", "keys": ["ctrl", "a"]},
        },
        10: {
            "action": {"type": "none"},
        },
    }


def _controller():
    configs = _configs()
    return ButtonController(lambda button_id: configs.get(button_id, configs[10]))


def test_pressed_triggers_single_action():
    controller = _controller()

    outcome = controller.handle_event({"type": "button", "id": 1, "action": "pressed"})

    assert outcome.event_type == "pressed"
    assert outcome.action_config["type"] == "launch"


def test_released_only_clears_pressed_state():
    controller = _controller()

    controller.handle_event({"type": "button", "id": 1, "action": "pressed"})
    released = controller.handle_event({"type": "button", "id": 1, "action": "released"})

    assert released.event_type == "released"
    assert released.action_config is None


def test_two_buttons_at_same_time():
    controller = _controller()

    first = controller.handle_event({"type": "button", "id": 1, "action": "pressed"})
    second = controller.handle_event({"type": "button", "id": 2, "action": "pressed"})
    first_release = controller.handle_event({"type": "button", "id": 1, "action": "released"})
    second_release = controller.handle_event({"type": "button", "id": 2, "action": "released"})

    assert first.event_type == "pressed"
    assert second.event_type == "pressed"
    assert first_release.event_type == "released"
    assert second_release.event_type == "released"


def test_duplicate_pressed_warns():
    controller = _controller()

    controller.handle_event({"type": "button", "id": 1, "action": "pressed"})
    duplicate = controller.handle_event({"type": "button", "id": 1, "action": "pressed"})

    assert duplicate.event_type == "warning"
    assert "Duplicate" in duplicate.message


def test_released_without_pressed_warns():
    controller = _controller()

    released = controller.handle_event({"type": "button", "id": 1, "action": "released"})

    assert released.event_type == "warning"
    assert "without pressed" in released.message


def test_button_10_label_is_zero():
    assert ButtonController.gui_label(10) == "0"
