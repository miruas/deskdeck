from __future__ import annotations

import copy
import os
import time
from typing import Any

from PySide6.QtCore import QEvent, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from deskdeck.action_executor import ActionExecutor
from deskdeck.button_controller import ButtonController
from deskdeck.config_manager import ConfigManager
from deskdeck.constants import (
    ACTION_COMMAND,
    ACTION_NONE,
    APP_NAME,
    APP_VERSION,
    DEFAULT_PROFILE_ID,
    DEVICE_NAME,
)
from deskdeck.display_formatter import build_display_frame
from deskdeck.display_protocol import (
    display_backlight_payload,
    display_notification_payload,
    display_frame_payload,
    page_name,
)
from deskdeck.homeserver_telemetry import HomeserverCollector, settings_from_config
from deskdeck.logger import LogStore
from deskdeck.menu_controller import MenuController
from deskdeck.models import ActionExecutionResult, ButtonOutcome, SerialPortInfo, button_gui_label, summarize_action
from deskdeck.pages.connection_page import ConnectionPage
from deskdeck.pages.device_page import DevicePage
from deskdeck.pages.homeserver_page import HomeserverPage
from deskdeck.pages.keymap_page import KeymapPage
from deskdeck.pages.logs_page import LogsPage
from deskdeck.pages.profiles_page import ProfilesPage
from deskdeck.pages.settings_page import SettingsPage
from deskdeck.pages.telemetry_page import TelemetryPage
from deskdeck.profile_manager import ProfileManager
from deskdeck.serial_controller import SerialController
from deskdeck.telemetry import TelemetryCollector
from deskdeck.theme import Theme
from deskdeck.widgets.sidebar import Sidebar
from deskdeck.widgets.toast_widget import ToastWidget

AUTO_PORT_SCAN_INTERVAL_MS = 3000


class MainWindow(QMainWindow):
    action_finished = Signal(object)

    def __init__(self, config_manager: ConfigManager) -> None:
        super().__init__()
        self.config_manager = config_manager
        self.config = config_manager.config
        self.log_store = LogStore()
        self.profile_manager = ProfileManager(self.config, self._save_config)
        self.button_controller = ButtonController(self.profile_manager.get_button_config)
        self.action_executor = ActionExecutor(logger=self._log)
        self.serial_controller = SerialController()
        self.telemetry_collector = TelemetryCollector(self)
        self.homeserver_collector = HomeserverCollector(self)
        self.menu_controller = MenuController(parent=self)
        self._latest_telemetry: dict[str, Any] = {}
        self._latest_homeserver: dict[str, Any] = {"status": "offline", "online": False}
        self._last_display_frame: dict[str, Any] | None = None
        self._last_action_context: tuple[int, str] | None = None
        self._bottom_notification: tuple[str, str] | None = None
        self._homeserver_seen_online = False
        self._homeserver_last_status: str | None = None
        self._display_debug_log_count = 0
        self._display_serial_ready = False
        self._display_frame_in_flight = False
        self._last_display_serial_send = 0.0
        self._pending_display_payload: dict[str, Any] | None = None
        self._last_event = "None"
        self._connected = False
        self._current_port: str | None = None
        self._available_ports: list[SerialPortInfo] = []
        self._force_exit = False
        self._startup_connect_attempted = False
        self._manual_disconnect_requested = False
        self._tray_notice_shown = False
        self.tray: QSystemTrayIcon | None = None
        self._port_watch_timer = QTimer(self)
        self._port_watch_timer.setInterval(AUTO_PORT_SCAN_INTERVAL_MS)
        self._port_watch_timer.timeout.connect(self._auto_refresh_ports)
        self._notification_timer = QTimer(self)
        self._notification_timer.setSingleShot(True)
        self._notification_timer.timeout.connect(self._clear_bottom_notification)
        self._display_rate_timer = QTimer(self)
        self._display_rate_timer.setSingleShot(True)
        self._display_rate_timer.timeout.connect(self._flush_pending_display_frame)
        self._display_ack_timer = QTimer(self)
        self._display_ack_timer.setSingleShot(True)
        self._display_ack_timer.timeout.connect(self._display_frame_timeout)

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setMinimumSize(1200, 760)
        self.resize(1280, 820)
        self._apply_theme()
        self._build_ui()
        self._connect_signals()
        self._setup_tray()
        self._refresh_all()
        self._configure_menu()
        self._configure_telemetry()
        self._configure_homeserver()

        if self.config_manager.last_error:
            self._log("ERROR", self.config_manager.last_error)
            self.toast.show_message("Config error, defaults loaded")

        if self.config.get("application", {}).get("auto_connect_on_startup", True):
            self._log("INFO", "Auto connect is enabled")
        self._update_port_watch()
        self.serial_controller.refresh_ports()

    def closeEvent(self, event: QCloseEvent) -> None:
        if (
            not self._force_exit
            and self.config.get("application", {}).get("minimize_to_tray", True)
            and self.tray is not None
            and self.tray.isVisible()
        ):
            self.hide_to_tray()
            event.ignore()
            return
        self._port_watch_timer.stop()
        self.telemetry_collector.shutdown()
        self.homeserver_collector.shutdown()
        self.serial_controller.shutdown()
        event.accept()

    def changeEvent(self, event) -> None:  # type: ignore[override]
        super().changeEvent(event)
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and self.config.get("application", {}).get("minimize_to_tray", True)
            and self.tray is not None
            and self.tray.isVisible()
        ):
            QTimer.singleShot(0, self.hide_to_tray)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast._move_to_corner()

    def _apply_theme(self) -> None:
        accent = self.config.get("application", {}).get("accent_color", "#5B8CFF")
        self.setStyleSheet(Theme(accent).qss())

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 10)
        root.setSpacing(12)

        self.header = QFrame()
        self.header.setObjectName("HeaderBar")
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(18, 12, 18, 12)
        header_layout.setSpacing(18)
        self.title_label = QLabel(APP_NAME)
        self.title_label.setObjectName("AppTitle")
        self.device_label = QLabel("No Device")
        self.device_label.setObjectName("StatusText")
        self.connection_label = QLabel("Disconnected")
        self.connection_label.setObjectName("StatusText")
        self.profile_label = QLabel("Profile: Default")
        self.profile_label.setObjectName("StatusText")
        header_layout.addWidget(self.title_label)
        header_layout.addStretch(1)
        header_layout.addWidget(self.device_label)
        header_layout.addWidget(self.connection_label)
        header_layout.addWidget(self.profile_label)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.sidebar = Sidebar()
        self.stack = QStackedWidget()

        self.device_page = DevicePage()
        self.keymap_page = KeymapPage()
        self.profiles_page = ProfilesPage()
        self.connection_page = ConnectionPage()
        self.telemetry_page = TelemetryPage()
        self.homeserver_page = HomeserverPage()
        self.logs_page = LogsPage(self.log_store)
        self.settings_page = SettingsPage(self.config_manager.path)

        self.pages = {
            "device": self.device_page,
            "keymap": self.keymap_page,
            "profiles": self.profiles_page,
            "connection": self.connection_page,
            "telemetry": self.telemetry_page,
            "homeserver": self.homeserver_page,
            "logs": self.logs_page,
            "settings": self.settings_page,
        }
        for page in self.pages.values():
            self.stack.addWidget(page)

        body.addWidget(self.sidebar)
        body.addWidget(self.stack, 1)

        self.status_bar = QFrame()
        self.status_bar.setObjectName("StatusBar")
        status_layout = QHBoxLayout(self.status_bar)
        status_layout.setContentsMargins(14, 8, 14, 8)
        self.status_label = QLabel("")
        self.status_label.setObjectName("StatusText")
        status_layout.addWidget(self.status_label)

        root.addWidget(self.header)
        root.addLayout(body, 1)
        root.addWidget(self.status_bar)

        self.toast = ToastWidget(central)

    def _connect_signals(self) -> None:
        self.sidebar.page_selected.connect(self._switch_page)
        self.keymap_page.edit_key_requested.connect(self._edit_key_from_keymap)

        self.device_page.save_key_requested.connect(self._save_key)
        self.device_page.reset_key_requested.connect(self._reset_key)
        self.profiles_page.create_requested.connect(self._create_profile)
        self.profiles_page.rename_requested.connect(self._rename_profile)
        self.profiles_page.duplicate_requested.connect(self._duplicate_profile)
        self.profiles_page.delete_requested.connect(self._delete_profile)
        self.profiles_page.activate_requested.connect(self._activate_profile)

        self.connection_page.refresh_requested.connect(self.serial_controller.refresh_ports)
        self.connection_page.connect_requested.connect(self._connect_serial)
        self.connection_page.disconnect_requested.connect(self._disconnect_serial)
        self.connection_page.settings_changed.connect(self._connection_settings_changed)

        self.settings_page.save_settings_requested.connect(self._save_settings)
        self.settings_page.open_config_dir_requested.connect(self._open_config_dir)
        self.settings_page.reload_config_requested.connect(self._reload_config)
        self.settings_page.reset_settings_requested.connect(self._reset_application_settings)

        self.serial_controller.log.connect(self._log)
        self.serial_controller.button_event.connect(self._serial_button_event)
        self.serial_controller.control_event.connect(self._serial_control_event)
        self.serial_controller.menu_event.connect(self._serial_menu_event)
        self.serial_controller.connection_changed.connect(self._connection_changed)
        self.serial_controller.ready_changed.connect(lambda _ready: self._refresh_status())
        self.serial_controller.diagnostic_line.connect(self._serial_diagnostic_line)
        self.serial_controller.stats_changed.connect(self._serial_stats_changed)
        self.serial_controller.ports_refreshed.connect(self._ports_refreshed)
        self.telemetry_collector.telemetry_ready.connect(self._send_telemetry)
        self.telemetry_collector.error.connect(lambda message: self._log("ERROR", message))
        self.telemetry_collector.running_changed.connect(self.telemetry_page.set_telemetry_running)
        self.menu_controller.state_changed.connect(lambda _state: self._menu_state_changed())
        self.menu_controller.backlight_changed.connect(self._send_backlight)
        self.menu_controller.force_frame_requested.connect(self._send_display_frame)
        self.telemetry_page.manual_page_requested.connect(self.menu_controller.set_active_page)
        self.telemetry_page.lcd_test_requested.connect(self._send_lcd_test)
        self.telemetry_page.backlight_toggle_requested.connect(self.menu_controller.toggle_backlight)
        self.telemetry_page.telemetry_toggle_requested.connect(self._set_telemetry_enabled)
        self.telemetry_page.force_refresh_requested.connect(self.telemetry_collector.force_refresh)
        self.telemetry_page.refresh_interval_changed.connect(self._telemetry_interval_changed)
        self.homeserver_page.test_connection_requested.connect(self._test_homeserver_connection)
        self.homeserver_page.open_terminal_requested.connect(self._open_homeserver_terminal)
        self.homeserver_page.force_refresh_requested.connect(self.homeserver_collector.force_refresh)
        self.homeserver_page.save_settings_requested.connect(lambda values: self._apply_homeserver_settings(values, save=True))
        self.homeserver_collector.telemetry_ready.connect(self._homeserver_telemetry_ready)
        self.homeserver_collector.status_changed.connect(self._homeserver_status_changed)
        self.homeserver_collector.error.connect(lambda message: self._log("WARNING", f"Homeserver: {message}"))
        self.serial_controller.device_ready.connect(self._device_ready)

        self.action_finished.connect(self._action_finished)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._log("WARNING", "System tray is not available")
            return
        self.tray = QSystemTrayIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon), self)
        self.tray.setToolTip("DeskDeck")
        self.tray.activated.connect(self._tray_activated)
        self._rebuild_tray_menu()
        self.tray.show()

    def _rebuild_tray_menu(self) -> None:
        if self.tray is None:
            return
        menu = QMenu()
        open_action = QAction("Open DeskDeck", self)
        connect_action = QAction("Connect", self)
        disconnect_action = QAction("Disconnect", self)
        profiles_menu = QMenu("Active Profile", menu)
        exit_action = QAction("Exit", self)

        open_action.triggered.connect(self.show_from_tray)
        connect_action.triggered.connect(self._connect_serial_from_config)
        disconnect_action.triggered.connect(self._disconnect_serial)
        exit_action.triggered.connect(self._exit_from_tray)

        for profile_id, name in self.profile_manager.list_profiles():
            action = QAction(name, self)
            action.setCheckable(True)
            action.setChecked(profile_id == self.profile_manager.active_profile_id())
            action.triggered.connect(lambda checked=False, pid=profile_id: self._activate_profile(pid))
            profiles_menu.addAction(action)

        menu.addAction(open_action)
        menu.addAction(connect_action)
        menu.addAction(disconnect_action)
        menu.addMenu(profiles_menu)
        menu.addSeparator()
        menu.addAction(exit_action)
        self.tray.setContextMenu(menu)

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in {
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        }:
            self.show_from_tray()

    def show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def hide_to_tray(self) -> None:
        self.hide()
        self.show_tray_notice("DeskDeck is still running in the system tray.")

    def show_tray_notice(self, message: str) -> None:
        if self.tray is None or not self.tray.isVisible() or self._tray_notice_shown:
            return
        self._tray_notice_shown = True
        self.tray.showMessage(APP_NAME, message, QSystemTrayIcon.MessageIcon.Information, 1800)

    def _switch_page(self, page_id: str) -> None:
        page = self.pages.get(page_id)
        if page is not None:
            self.stack.setCurrentWidget(page)

    def _edit_key_from_keymap(self, button_id: int) -> None:
        self.sidebar.select_page("device")
        self.device_page.select_key(button_id)

    def _refresh_all(self) -> None:
        active_profile = self.profile_manager.active_profile()
        self.device_page.set_profile(active_profile)
        self.keymap_page.set_profile(active_profile)
        self.profiles_page.set_profiles(self.profile_manager.list_profiles(), self.profile_manager.active_profile_id())
        self.connection_page.set_serial_config(self.config.get("serial", {}))
        self.connection_page.set_auto_connect_startup(self.config.get("application", {}).get("auto_connect_on_startup", False))
        self.connection_page.set_stats(self.serial_controller.stats())
        self.telemetry_page.set_refresh_interval(int(self.config.get("telemetry", {}).get("refresh_interval_ms", 1000)))
        self.homeserver_page.set_settings(settings_from_config(self.config.get("homeserver", {})).as_config())
        self.homeserver_page.set_status(self._latest_homeserver)
        self.settings_page.load_config(self.config)
        self._refresh_header()
        self._refresh_status()
        self._rebuild_tray_menu()
        self._update_port_watch()

    def _auto_connect_enabled(self) -> bool:
        return bool(self.config.get("application", {}).get("auto_connect_on_startup", True))

    def _update_port_watch(self) -> None:
        if self._auto_connect_enabled() and not self._manual_disconnect_requested:
            if not self._port_watch_timer.isActive():
                self._port_watch_timer.start()
        else:
            self._port_watch_timer.stop()

    def _auto_refresh_ports(self) -> None:
        if self._manual_disconnect_requested or self.serial_controller.active:
            return
        if not self._auto_connect_enabled():
            self._update_port_watch()
            return
        self.serial_controller.refresh_ports()

    def _configure_menu(self) -> None:
        telemetry = self.config.get("telemetry", {})
        self.menu_controller.configure(telemetry)
        self.telemetry_page.set_state(self.menu_controller.snapshot())

    def _configure_telemetry(self) -> None:
        telemetry = self.config.get("telemetry", {})
        self.telemetry_collector.configure(
            bool(telemetry.get("enabled", True)),
            int(telemetry.get("refresh_interval_ms", 1000)),
            str(telemetry.get("disk_path", "C:\\")),
        )

    def _configure_homeserver(self) -> None:
        settings = self.homeserver_collector.configure(
            bool(self.config.get("homeserver", {}).get("enabled", True)),
            self.config.get("homeserver", {}),
        )
        self.config["homeserver"] = settings.as_config()
        self.homeserver_page.set_settings(self.config["homeserver"])

    def _refresh_header(self) -> None:
        profile_name = self.profile_manager.active_profile_name()
        connected = self.serial_controller.stats().get("connected", False)
        ready = self.serial_controller.arduino_ready
        self.device_label.setText(DEVICE_NAME if connected else "No Device")
        self.connection_label.setText("Connected" if connected else "Disconnected")
        self.connection_label.setStyleSheet(f"color: {'#37C978' if connected else '#F05252'};")
        self.profile_label.setText(f"Profile: {profile_name}")
        self.status_label.setText(self._status_text(ready))

    def _refresh_status(self) -> None:
        self.status_label.setText(self._status_text(self.serial_controller.arduino_ready))
        self._refresh_header()

    def _status_text(self, ready: bool) -> str:
        stats = self.serial_controller.stats()
        port = stats.get("port") or "No COM"
        baud = stats.get("baud_rate", 115200)
        ready_text = "Arduino Ready" if ready else "Arduino Not Ready"
        profile_name = self.profile_manager.active_profile_name()
        return f"{port} - {baud} - {ready_text} | Last Event: {self._last_event} | Profile: {profile_name} | v{APP_VERSION}"

    def _save_config(self) -> None:
        self.config_manager.save(self.config)
        self.config = self.config_manager.config
        self.profile_manager.config = self.config

    def _save_key(self, button_id: int, button_config: dict[str, Any]) -> None:
        self.profile_manager.update_button_config(button_id, button_config)
        self._refresh_all()
        self.toast.show_message("Config saved")
        self._log("INFO", f"Key {button_id} configuration saved")

    def _reset_key(self, button_id: int) -> None:
        self.profile_manager.reset_button(button_id)
        self._refresh_all()
        self.toast.show_message("Key reset")
        self._log("INFO", f"Key {button_id} reset")

    def _serial_button_event(self, payload: dict[str, Any]) -> None:
        outcome = self.button_controller.handle_event(payload)
        self._handle_button_outcome(outcome)

    def _handle_button_outcome(self, outcome: ButtonOutcome) -> None:
        if outcome.event_type == "pressed" and outcome.button_id is not None:
            self.device_page.set_key_pressed(outcome.button_id, True)
            self._last_event = f"Key {outcome.gui_label} Pressed"
            self._log("INFO", outcome.message)
            self._refresh_status()
            self._run_action(outcome)
            return

        if outcome.event_type == "released" and outcome.button_id is not None:
            self.device_page.set_key_pressed(outcome.button_id, False)
            self._last_event = f"Key {outcome.gui_label} Released"
            self._log("DEBUG", outcome.message)
            self._refresh_status()
            return

        if outcome.event_type == "warning":
            if outcome.button_id is not None and "Released" in outcome.message:
                self.device_page.set_key_pressed(outcome.button_id, False)
            self._log("WARNING", outcome.message)
            return

    def _run_action(self, outcome: ButtonOutcome) -> None:
        action = outcome.action_config or {"type": ACTION_NONE}
        if action.get("type") == ACTION_NONE:
            self._log("DEBUG", f"No action configured for key {outcome.gui_label}")
            return

        name = self.profile_manager.get_button_config(outcome.button_id or 1).get("name", summarize_action(action))
        if (
            action.get("type") == ACTION_COMMAND
            and action.get("requires_confirmation")
            and self.config.get("application", {}).get("confirm_dangerous_actions", True)
        ):
            program = action.get("program", "")
            answer = QMessageBox.question(
                self,
                "Confirm command action",
                f"Run action '{name}'?\n\nProgram: {program}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self._log("WARNING", f"Action cancelled: {name}")
                self._send_action_notification(outcome.button_id or 1, str(name), "CANCELLED")
                return

        self._last_action_context = (outcome.button_id or 1, str(name))
        self._send_action_notification(outcome.button_id or 1, str(name), "STARTED")
        self.action_executor.execute_async(
            action,
            action_name=str(name),
            confirm_dangerous_actions=False,
            finished_callback=lambda result: self.action_finished.emit(result),
        )

    def _action_finished(self, result: ActionExecutionResult) -> None:
        level = "INFO" if result.success else "ERROR"
        self._log(level, result.message)
        if self._last_action_context is not None:
            button_id, name = self._last_action_context
            self._send_action_notification(button_id, name, "LAUNCHED" if result.success else "FAILED")
        self.toast.show_message("Action started" if result.success else "Action failed")

    def _create_profile(self, name: str) -> None:
        profile_id = self.profile_manager.create_profile(name)
        self.profile_manager.set_active_profile(profile_id)
        self._refresh_all()
        self.toast.show_message("Profile changed")
        self._log("INFO", f"Profile created: {name}")

    def _rename_profile(self, profile_id: str, name: str) -> None:
        self.profile_manager.rename_profile(profile_id, name)
        self._refresh_all()
        self.toast.show_message("Profile renamed")
        self._log("INFO", f"Profile renamed: {name}")

    def _duplicate_profile(self, profile_id: str, name: str) -> None:
        new_id = self.profile_manager.duplicate_profile(profile_id, name)
        self.profile_manager.set_active_profile(new_id)
        self._refresh_all()
        self.toast.show_message("Profile changed")
        self._log("INFO", f"Profile duplicated: {name}")

    def _delete_profile(self, profile_id: str) -> None:
        deleted = self.profile_manager.delete_profile(profile_id)
        self._refresh_all()
        if deleted:
            self.toast.show_message("Profile deleted")
            self._log("INFO", f"Profile deleted: {profile_id}")
        else:
            self.toast.show_message("Profile cannot be deleted")
            self._log("WARNING", f"Profile delete refused: {profile_id}")

    def _activate_profile(self, profile_id: str) -> None:
        self.profile_manager.set_active_profile(profile_id)
        self._refresh_all()
        self.toast.show_message("Profile changed")
        self._log("INFO", f"Active profile: {self.profile_manager.active_profile_name()}")

    def _ports_refreshed(self, ports: list[SerialPortInfo]) -> None:
        self._available_ports = list(ports)
        selected = self.config.get("serial", {}).get("port")
        best_port = self._choose_serial_port(ports, selected)
        self.connection_page.set_ports(ports, best_port)

        if best_port and best_port != selected:
            self.config["serial"]["port"] = best_port
            self._save_config()

        if (
            self._auto_connect_enabled()
            and not self._manual_disconnect_requested
            and best_port
            and not self.serial_controller.active
        ):
            self._startup_connect_attempted = True
            self._connect_serial(
                best_port,
                int(self.config.get("serial", {}).get("baud_rate", 115200)),
                bool(self.config.get("serial", {}).get("auto_reconnect", True)),
                int(self.config.get("serial", {}).get("reconnect_interval_seconds", 2)),
            )

    @staticmethod
    def _choose_serial_port(ports: list[SerialPortInfo], configured_port: str | None) -> str | None:
        available = {port.port for port in ports}
        markers = ("arduino", "mega", "ch340", "wch", "usb-serial", "usb serial", "2341", "2a03", "1a86")
        configured_info = next((port for port in ports if port.port == configured_port), None)
        if configured_info is not None:
            haystack = f"{configured_info.port} {configured_info.description} {configured_info.hwid}".lower()
            if any(marker in haystack for marker in markers):
                return configured_info.port

        for port in ports:
            haystack = f"{port.port} {port.description} {port.hwid}".lower()
            if any(marker in haystack for marker in markers):
                return port.port

        if configured_port in available:
            return configured_port

        return ports[0].port if len(ports) == 1 else None

    def _connect_serial_from_config(self) -> None:
        serial_config = self.config.get("serial", {})
        port = serial_config.get("port")
        if not port:
            self.toast.show_message("No COM port selected")
            self._log("WARNING", "No COM port selected")
            return
        self._connect_serial(
            str(port),
            int(serial_config.get("baud_rate", 115200)),
            bool(serial_config.get("auto_reconnect", True)),
            int(serial_config.get("reconnect_interval_seconds", 2)),
        )

    def _connect_serial(self, port: str, baud_rate: int, auto_reconnect: bool, reconnect_interval_seconds: int) -> None:
        if not port:
            self.toast.show_message("No COM port selected")
            self._log("WARNING", "No COM port selected")
            return
        preferred_port = self._choose_serial_port(self._available_ports, port) if self._available_ports else port
        if preferred_port and preferred_port != port:
            self._log("INFO", f"Using Arduino port {preferred_port} instead of {port}")
            port = preferred_port
        self._manual_disconnect_requested = False
        self._update_port_watch()
        self.config["serial"]["port"] = port
        self.config["serial"]["baud_rate"] = baud_rate
        self.config["serial"]["auto_reconnect"] = auto_reconnect
        self.config["serial"]["reconnect_interval_seconds"] = reconnect_interval_seconds
        self._save_config()
        self.serial_controller.connect_to_port(
            port,
            baud_rate,
            auto_reconnect=auto_reconnect,
            reconnect_interval_seconds=reconnect_interval_seconds,
        )

    def _disconnect_serial(self) -> None:
        self._manual_disconnect_requested = True
        self._update_port_watch()
        self.serial_controller.disconnect()

    def _connection_changed(self, connected: bool, port: str) -> None:
        self._connected = connected
        self._current_port = port if connected else None
        self._refresh_status()
        self.toast.show_message(f"Connected to {port}" if connected else "Connection lost")
        if connected:
            self._display_serial_ready = False
            self._display_frame_in_flight = False
            self._send_display_frame()
        else:
            self._display_serial_ready = False
            self._display_frame_in_flight = False
            self._display_ack_timer.stop()

    def _send_telemetry(self, payload: dict[str, Any]) -> None:
        self._latest_telemetry = payload
        self.telemetry_page.set_telemetry(payload)
        self._send_display_frame()

    def _device_ready(self, _payload: dict[str, Any]) -> None:
        self._display_serial_ready = True
        QTimer.singleShot(1200, self._schedule_display_frame_resends)

    def _schedule_display_frame_resends(self) -> None:
        self._send_display_frame()
        for delay_ms in (500, 1500, 3000, 5000, 8000):
            QTimer.singleShot(delay_ms, self._send_display_frame)

    def _send_display_frame(self) -> None:
        state = self.menu_controller.snapshot()
        stats = self.serial_controller.stats()
        capabilities = stats.get("device_capabilities", {}) if isinstance(stats.get("device_capabilities"), dict) else {}
        state.update(
            {
                "app_version": APP_VERSION,
                "firmware_version": capabilities.get("firmware_version"),
                "serial_connected": bool(stats.get("connected")),
            }
        )
        telemetry = dict(self._latest_telemetry)
        telemetry["server"] = dict(self._latest_homeserver)
        payload = build_display_frame(telemetry, state)
        self._last_display_frame = payload
        self.telemetry_page.set_preview(self._preview_payload(payload))
        if self._display_debug_log_count < 20:
            self._display_debug_log_count += 1
            top = payload.get("top", {})
            bottom = payload.get("bottom", {})
            self._log(
                "DEBUG",
                f"Display frame built top='{top.get('line1', '')}'/'{top.get('line2', '')}' "
                f"bottom='{bottom.get('line1', '')}'/'{bottom.get('line2', '')}'",
            )
        self._queue_display_frame_payload(payload)

    def _queue_display_frame_payload(self, payload: dict[str, Any]) -> None:
        if not self._display_serial_ready or not self.serial_controller.arduino_ready:
            self._pending_display_payload = payload
            return
        if self._display_frame_in_flight:
            self._pending_display_payload = payload
            return
        now = time.monotonic()
        elapsed_ms = (now - self._last_display_serial_send) * 1000
        if elapsed_ms >= 300:
            self._pending_display_payload = None
            self._send_serial_display_payload(payload)
            return
        self._pending_display_payload = payload
        if not self._display_rate_timer.isActive():
            self._display_rate_timer.start(max(1, int(300 - elapsed_ms)))

    def _flush_pending_display_frame(self) -> None:
        payload = self._pending_display_payload
        if payload is None:
            return
        if not self._display_serial_ready or not self.serial_controller.arduino_ready:
            return
        if self._display_frame_in_flight:
            return
        now = time.monotonic()
        elapsed_ms = (now - self._last_display_serial_send) * 1000
        if elapsed_ms < 300:
            self._display_rate_timer.start(max(1, int(300 - elapsed_ms)))
            return
        self._pending_display_payload = None
        self._send_serial_display_payload(payload)

    def _send_serial_display_payload(self, payload: dict[str, Any]) -> None:
        self._last_display_serial_send = time.monotonic()
        self._display_frame_in_flight = True
        self._display_ack_timer.start(2500)
        self.serial_controller.send_json(payload)

    def _display_frame_timeout(self) -> None:
        self._display_frame_in_flight = False
        if self._pending_display_payload is not None:
            self._display_rate_timer.start(1)

    def _serial_diagnostic_line(self, line: str) -> None:
        if line == "DISPLAY_FRAME_OK" or line.startswith("DISPLAY_JSON_ERROR="):
            self._display_frame_in_flight = False
            self._display_ack_timer.stop()
            if self._pending_display_payload is not None:
                self._display_rate_timer.start(100)

    def _send_backlight(self, enabled: bool) -> None:
        self.serial_controller.send_json(display_backlight_payload("both", enabled))

    def _send_lcd_test(self) -> None:
        self.serial_controller.send_json(display_frame_payload("LCD TEST TOP", "1234567890ABCDEF", "LCD TEST BOTTOM", "FEDCBA0987654321"))

    def _send_action_notification(self, button_id: int, action_name: str, status: str) -> None:
        timeout = int(self.config.get("telemetry", {}).get("notification_timeout_ms", 2500))
        label = button_gui_label(button_id)
        self._send_bottom_notification(f"K{label} {action_name.upper()}", status, timeout)

    def _send_bottom_notification(self, line1: str, line2: str, timeout_ms: int = 1000) -> None:
        payload = display_notification_payload("bottom", line1, line2, timeout_ms)
        self.serial_controller.send_json(payload)
        self._bottom_notification = (payload["line1"], payload["line2"])
        self._notification_timer.start(max(1, int(timeout_ms)))
        if self._last_display_frame is not None:
            self.telemetry_page.set_preview(self._preview_payload(self._last_display_frame))

    def _preview_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._bottom_notification is None:
            return payload
        preview = copy.deepcopy(payload)
        preview["bottom"] = {"line1": self._bottom_notification[0], "line2": self._bottom_notification[1]}
        return preview

    def _clear_bottom_notification(self) -> None:
        self._bottom_notification = None
        if self._last_display_frame is not None:
            self.telemetry_page.set_preview(self._last_display_frame)

    def _serial_control_event(self, payload: dict[str, Any]) -> None:
        result = self.menu_controller.handle_control_event(payload)
        if result:
            self._log("INFO", f"Control event: {result}")
            self._send_control_notification(result)

    def _serial_menu_event(self, payload: dict[str, Any]) -> None:
        if self.menu_controller.handle_pot_event(payload):
            self._log("INFO", f"Pot page event: page {payload.get('page')}")

    def _menu_state_changed(self) -> None:
        self.telemetry_page.set_state(self.menu_controller.snapshot())

    def _send_control_notification(self, result: str) -> None:
        state = self.menu_controller.snapshot()
        if result == "select_short":
            self._send_bottom_notification(
                "DETAIL MODE",
                "ENABLED" if state.get("detail_mode") else "DISABLED",
                1000,
            )
        elif result == "select_long":
            if state.get("pinned"):
                self._send_bottom_notification("PAGE PINNED", page_name(int(state.get("active_page", 0))).upper(), 1000)
            else:
                self._send_bottom_notification("PAGE UNPINNED", "POT ACTIVE", 1000)
        elif result == "back_short":
            self._send_bottom_notification("HOME", "OVERVIEW", 1000)
        elif result == "back_long":
            self._send_bottom_notification("MENU RESET", "OVERVIEW", 1000)
        elif result == "mode_short":
            self._send_bottom_notification(
                "AUTO ROTATE",
                "ENABLED" if state.get("auto_rotate") else "DISABLED",
                1000,
            )

    def _set_telemetry_enabled(self, enabled: bool) -> None:
        self.config["telemetry"]["enabled"] = bool(enabled)
        self._save_config()
        self._configure_telemetry()

    def _telemetry_interval_changed(self, interval_ms: int) -> None:
        self.config["telemetry"]["refresh_interval_ms"] = int(interval_ms)
        self._save_config()
        self._configure_telemetry()

    def _homeserver_telemetry_ready(self, payload: dict[str, Any]) -> None:
        self._latest_homeserver = payload
        self.homeserver_page.set_status(payload)
        self._send_display_frame()

    def _homeserver_status_changed(self, payload: dict[str, Any]) -> None:
        status = str(payload.get("status") or "offline")
        previous = self._homeserver_last_status
        self._homeserver_last_status = status
        if status == "online":
            if self._homeserver_seen_online and previous not in {None, "online"}:
                self._send_bottom_notification("SERVER BACK", "TELEMETRY LIVE", 2500)
            elif not self._homeserver_seen_online:
                self._send_bottom_notification("SERVER ONLINE", "TELEMETRY LIVE", 2500)
            self._homeserver_seen_online = True
        elif status in {"offline", "auth_required", "authentication_required"} and previous == "online":
            self._send_bottom_notification("SERVER OFFLINE", "RETRYING", 2500)

    def _test_homeserver_connection(self) -> None:
        self._apply_homeserver_settings(self.homeserver_page.settings(), save=False)
        self.homeserver_collector.force_refresh()

    def _apply_homeserver_settings(self, values: dict[str, Any], *, save: bool) -> None:
        self.config["homeserver"].update(values)
        settings = self.homeserver_collector.configure(True, self.config.get("homeserver", {}))
        self.config["homeserver"] = settings.as_config()
        self.homeserver_page.set_settings(self.config["homeserver"])
        if save:
            self._save_config()
            self.toast.show_message("Homeserver settings saved")
            self._log("INFO", "Homeserver settings saved")

    def _open_homeserver_terminal(self) -> None:
        path = self.config.get("homeserver", {}).get("shortcut_path") or ""
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except OSError as exc:
            self._log("ERROR", f"Could not open homeserver shortcut: {exc}")
            self.toast.show_message("Homeserver shortcut failed")

    def _serial_stats_changed(self, stats: dict[str, Any]) -> None:
        self.connection_page.set_stats(stats)
        self.telemetry_page.set_diagnostics([str(line) for line in stats.get("diagnostics", [])])
        self._refresh_status()

    def _connection_settings_changed(self, values: dict[str, Any]) -> None:
        self.config["serial"]["baud_rate"] = values.get("baud_rate", self.config["serial"].get("baud_rate", 115200))
        self.config["serial"]["auto_reconnect"] = values.get("auto_reconnect", self.config["serial"].get("auto_reconnect", True))
        self.config["serial"]["reconnect_interval_seconds"] = values.get(
            "reconnect_interval_seconds",
            self.config["serial"].get("reconnect_interval_seconds", 2),
        )
        self.config["application"]["auto_connect_on_startup"] = values.get(
            "auto_connect_on_startup",
            self.config["application"].get("auto_connect_on_startup", True),
        )
        self._save_config()
        self._manual_disconnect_requested = False
        self._update_port_watch()

    def _save_settings(self, values: dict[str, Any]) -> None:
        self.config["application"].update(values.get("application", {}))
        self.config["telemetry"].update(values.get("telemetry", {}))
        self.config["input"].update(values.get("input", {}))
        self._save_config()
        self._configure_menu()
        self._configure_telemetry()
        self._configure_homeserver()
        self._manual_disconnect_requested = False
        self._update_port_watch()
        self._apply_theme()
        self._refresh_all()
        self.toast.show_message("Config saved")
        self._log("INFO", "Application settings saved")

    def _open_config_dir(self) -> None:
        try:
            os.startfile(self.config_manager.path.parent)  # type: ignore[attr-defined]
        except OSError as exc:
            self._log("ERROR", f"Could not open config directory: {exc}")

    def _reload_config(self) -> None:
        old_active = self.profile_manager.active_profile_id()
        self.config = self.config_manager.reload()
        self.profile_manager.config = self.config
        self.button_controller = ButtonController(self.profile_manager.get_button_config)
        self._configure_menu()
        self._configure_telemetry()
        self._configure_homeserver()
        self._manual_disconnect_requested = False
        self._update_port_watch()
        self._apply_theme()
        self._refresh_all()
        self.toast.show_message("Config reloaded")
        self._log("INFO", f"Config reloaded; active profile was {old_active}")

    def _reset_application_settings(self) -> None:
        default = ConfigManager.default_config()
        self.config["application"] = copy.deepcopy(default["application"])
        self.config["telemetry"] = copy.deepcopy(default["telemetry"])
        self.config["homeserver"] = copy.deepcopy(default["homeserver"])
        self.config["input"] = copy.deepcopy(default["input"])
        self._save_config()
        self._configure_menu()
        self._configure_telemetry()
        self._configure_homeserver()
        self._manual_disconnect_requested = False
        self._update_port_watch()
        self._apply_theme()
        self._refresh_all()
        self.toast.show_message("Settings reset")
        self._log("INFO", "Application settings reset")

    def _log(self, level: str, message: str) -> None:
        self.log_store.add(level, message)

    def _exit_from_tray(self) -> None:
        self._force_exit = True
        self._port_watch_timer.stop()
        self.telemetry_collector.shutdown()
        self.homeserver_collector.shutdown()
        self.serial_controller.shutdown()
        QApplication.quit()
