from __future__ import annotations

from PySide6.QtCore import QCoreApplication

from deskdeck.menu_controller import MenuController
from deskdeck.serial_worker import SerialWorker


def _app():
    return QCoreApplication.instance() or QCoreApplication([])


def _controller() -> MenuController:
    _app()
    return MenuController(long_press_threshold_ms=700, auto_rotate_interval_seconds=5)


def test_control_message_parsing():
    seen = []
    worker = SerialWorker("COM0")
    worker.control_event.connect(seen.append)

    worker._handle_line('{"type":"control","control":"select","action":"pressed"}')

    assert seen == [{"type": "control", "control": "select", "action": "pressed"}]


def test_pot_page_changed_parsing():
    seen = []
    worker = SerialWorker("COM0")
    worker.menu_event.connect(seen.append)

    worker._handle_line('{"type":"menu","control":"pot","action":"page_changed","page":2,"raw":348,"normalized":0.340}')

    assert seen[0]["page"] == 2
    assert seen[0]["raw"] == 348


def test_short_and_long_select():
    controller = _controller()

    controller.handle_control_event({"type": "control", "control": "select", "action": "pressed"}, now=10.0)
    assert controller.handle_control_event({"type": "control", "control": "select", "action": "released"}, now=10.2) == "select_short"
    assert controller.state.detail_mode is True
    controller.handle_control_event({"type": "control", "control": "select", "action": "pressed"}, now=11.0)
    assert controller.handle_control_event({"type": "control", "control": "select", "action": "released"}, now=11.8) == "select_long"
    assert controller.state.pinned is True


def test_short_and_long_back():
    controller = _controller()
    controller.state.active_page = 4

    controller.handle_control_event({"type": "control", "control": "back", "action": "pressed"}, now=10.0)
    assert controller.handle_control_event({"type": "control", "control": "back", "action": "released"}, now=10.2) == "back_short"
    assert controller.state.active_page == 0
    controller.state.active_page = 5
    controller.state.detail_mode = True
    controller.state.pinned = True
    controller.handle_control_event({"type": "control", "control": "back", "action": "pressed"}, now=11.0)
    assert controller.handle_control_event({"type": "control", "control": "back", "action": "released"}, now=11.8) == "back_long"
    assert controller.state.active_page == 0
    assert controller.state.detail_mode is False
    assert controller.state.pinned is False


def test_short_and_long_mode():
    controller = _controller()

    controller.handle_control_event({"type": "control", "control": "mode", "action": "pressed"}, now=10.0)
    assert controller.handle_control_event({"type": "control", "control": "mode", "action": "released"}, now=10.2) == "mode_short"
    assert controller.state.auto_rotate is True
    controller.handle_control_event({"type": "control", "control": "mode", "action": "pressed"}, now=11.0)
    assert controller.handle_control_event({"type": "control", "control": "mode", "action": "released"}, now=11.8) == "mode_long"
    assert controller.state.backlight_enabled is False


def test_pinned_blocks_page_changes():
    controller = _controller()
    controller.state.active_page = 1
    controller.state.pinned = True

    controller.handle_pot_event({"type": "menu", "control": "pot", "action": "page_changed", "page":4, "raw":700, "normalized":0.7})

    assert controller.state.active_page == 1


def test_pinned_blocks_auto_rotate():
    controller = _controller()
    controller.state.active_page = 1
    controller.state.auto_rotate = True
    controller.state.pinned = True

    controller._auto_rotate_tick()

    assert controller.state.active_page == 1


def test_auto_rotate_advances_when_unpinned():
    controller = _controller()
    controller.state.active_page = 1
    controller.state.auto_rotate = True

    controller._auto_rotate_tick()

    assert controller.state.active_page == 2
