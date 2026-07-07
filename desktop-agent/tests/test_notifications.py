from __future__ import annotations

from types import SimpleNamespace

from deskdeck.main_window import MainWindow


class PreviewSink:
    def __init__(self) -> None:
        self.payloads = []

    def set_preview(self, payload):
        self.payloads.append(payload)


def test_action_notification_uses_k0_for_id_10():
    sent = []
    window = SimpleNamespace(config={"telemetry": {"notification_timeout_ms": 2500}})
    window._send_bottom_notification = lambda line1, line2, timeout: sent.append((line1, line2, timeout))

    MainWindow._send_action_notification(window, 10, "Notepad", "STARTED")

    assert sent == [("K0 NOTEPAD", "STARTED", 2500)]


def test_homeserver_online_offline_state_notifications():
    sent = []
    window = SimpleNamespace(
        _homeserver_seen_online=False,
        _homeserver_last_status=None,
        _send_bottom_notification=lambda line1, line2, timeout: sent.append((line1, line2, timeout)),
    )

    MainWindow._homeserver_status_changed(window, {"status": "online"})
    MainWindow._homeserver_status_changed(window, {"status": "offline"})
    MainWindow._homeserver_status_changed(window, {"status": "online"})

    assert sent == [
        ("SERVER ONLINE", "TELEMETRY LIVE", 2500),
        ("SERVER OFFLINE", "RETRYING", 2500),
        ("SERVER BACK", "TELEMETRY LIVE", 2500),
    ]


def test_notification_preview_returns_to_normal_menu():
    sink = PreviewSink()
    normal = {
        "type": "display_frame",
        "top": {"line1": "TOP1            ", "line2": "TOP2            "},
        "bottom": {"line1": "> OVERVIEW      ", "line2": "1/10 LIVE       "},
    }
    window = SimpleNamespace(
        _bottom_notification=("DETAIL MODE    ", "ENABLED         "),
        _last_display_frame=normal,
        telemetry_page=sink,
    )

    preview = MainWindow._preview_payload(window, normal)
    assert preview["bottom"]["line1"] == "DETAIL MODE    "

    MainWindow._clear_bottom_notification(window)
    assert window._bottom_notification is None
    assert sink.payloads[-1] == normal


def test_control_notifications_for_select_back_mode_and_pinned():
    sent = []
    state = {"active_page": 1, "detail_mode": True, "pinned": True, "auto_rotate": True}
    window = SimpleNamespace(
        menu_controller=SimpleNamespace(snapshot=lambda: state),
        _send_bottom_notification=lambda line1, line2, timeout: sent.append((line1, line2, timeout)),
    )

    MainWindow._send_control_notification(window, "select_short")
    MainWindow._send_control_notification(window, "select_long")
    MainWindow._send_control_notification(window, "back_short")
    MainWindow._send_control_notification(window, "back_long")
    MainWindow._send_control_notification(window, "mode_short")

    assert ("DETAIL MODE", "ENABLED", 1000) in sent
    assert ("PAGE PINNED", "PC CPU", 1000) in sent
    assert ("HOME", "OVERVIEW", 1000) in sent
    assert ("MENU RESET", "OVERVIEW", 1000) in sent
    assert ("AUTO ROTATE", "ENABLED", 1000) in sent
