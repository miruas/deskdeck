from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from deskdeck.models import SerialPortInfo
from deskdeck.serial_worker import SerialWorker

try:
    from serial.tools import list_ports
except ImportError:  # pragma: no cover - runtime dependency
    list_ports = None


class SerialController(QObject):
    """Own the serial worker thread and expose GUI-safe signals."""

    connection_changed = Signal(bool, str)
    ready_changed = Signal(bool)
    log = Signal(str, str)
    button_event = Signal(dict)
    control_event = Signal(dict)
    menu_event = Signal(dict)
    device_ready = Signal(dict)
    diagnostic_line = Signal(str)
    stats_changed = Signal(dict)
    ports_refreshed = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self._thread: QThread | None = None
        self._worker: SerialWorker | None = None
        self._port: str | None = None
        self._baud_rate = 115200
        self._auto_reconnect = True
        self._reconnect_interval_seconds = 2
        self._desired_disconnect = False
        self._arduino_ready = False
        self._connected = False
        self._total_messages = 0
        self._invalid_json_count = 0
        self._unknown_message_count = 0
        self._outbound_message_count = 0
        self._display_tx_log_count = 0
        self._last_write_time: datetime | None = None
        self._last_message_time: datetime | None = None
        self._device_capabilities: dict[str, Any] = {}
        self._diagnostics: list[str] = []

        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.timeout.connect(self._attempt_reconnect)

    @property
    def current_port(self) -> str | None:
        return self._port if self._connected else None

    @property
    def baud_rate(self) -> int:
        return self._baud_rate

    @property
    def arduino_ready(self) -> bool:
        return self._arduino_ready

    @property
    def active(self) -> bool:
        return self._connected or self._thread is not None or self._worker is not None

    def refresh_ports(self) -> list[SerialPortInfo]:
        ports: list[SerialPortInfo] = []
        if list_ports is None:
            self.log.emit("ERROR", "pyserial list_ports is not available")
            self.ports_refreshed.emit(ports)
            return ports
        for port in list_ports.comports():
            ports.append(SerialPortInfo(port.device, port.description or "", port.hwid or ""))
        self.ports_refreshed.emit(ports)
        return ports

    def connect_to_port(
        self,
        port: str,
        baud_rate: int = 115200,
        *,
        auto_reconnect: bool = True,
        reconnect_interval_seconds: int = 2,
    ) -> None:
        if not port:
            self.log.emit("WARNING", "No serial port selected")
            return
        self.disconnect(wait=True)
        self._port = port
        self._baud_rate = int(baud_rate)
        self._auto_reconnect = bool(auto_reconnect)
        self._reconnect_interval_seconds = max(1, int(reconnect_interval_seconds))
        self._desired_disconnect = False
        self._arduino_ready = False
        self.ready_changed.emit(False)

        self._thread = QThread(self)
        self._worker = SerialWorker(port, self._baud_rate)
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.connected.connect(self._handle_connected)
        self._worker.disconnected.connect(self._handle_disconnected)
        self._worker.error.connect(self._handle_error)
        self._worker.raw_line.connect(self._handle_raw_line)
        self._worker.parsed_message.connect(self._handle_parsed_message)
        self._worker.button_event.connect(self.button_event)
        self._worker.control_event.connect(self.control_event)
        self._worker.menu_event.connect(self.menu_event)
        self._worker.device_ready.connect(self._handle_device_ready)
        self._worker.diagnostic_line.connect(self._handle_diagnostic_line)
        self._worker.arduino_ready.connect(self._handle_ready)
        self._worker.button_count.connect(self._handle_button_count)
        self._worker.invalid_json.connect(self._handle_invalid_json)
        self._worker.unknown_line.connect(self._handle_unknown_line)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._cleanup_thread)

        self.log.emit("INFO", f"Opening {port} at {self._baud_rate} baud")
        self._thread.start()

    def disconnect(self, *, wait: bool = True) -> None:
        self._desired_disconnect = True
        self._reconnect_timer.stop()
        if self._worker is not None:
            self._worker.stop()
        if self._thread is not None:
            self._thread.quit()
            if wait:
                self._thread.wait(1500)

    def shutdown(self) -> None:
        self.disconnect(wait=True)

    def stats(self) -> dict[str, Any]:
        return {
            "connected": self._connected,
            "port": self._port if self._connected else None,
            "baud_rate": self._baud_rate,
            "arduino_ready": self._arduino_ready,
            "last_message_time": self._last_message_time,
            "total_messages": self._total_messages,
            "outbound_message_count": self._outbound_message_count,
            "last_write_time": self._last_write_time,
            "invalid_json_count": self._invalid_json_count,
            "unknown_message_count": self._unknown_message_count,
            "device_capabilities": dict(self._device_capabilities),
            "diagnostics": list(self._diagnostics[-20:]),
        }

    def send_line(self, line: str) -> None:
        if not self._connected or self._worker is None:
            return
        self._worker.queue_line(line)
        self._outbound_message_count += 1
        self._last_write_time = datetime.now()
        self._emit_stats()

    def send_json(self, payload: dict[str, Any]) -> None:
        if payload.get("type") == "display_frame" and self._display_tx_log_count < 20:
            top = payload.get("top", {}) if isinstance(payload.get("top"), dict) else {}
            bottom = payload.get("bottom", {}) if isinstance(payload.get("bottom"), dict) else {}
            self._display_tx_log_count += 1
            self.log.emit(
                "DEBUG",
                f"TX display_frame top='{top.get('line1', '')}'/'{top.get('line2', '')}' "
                f"bottom='{bottom.get('line1', '')}'/'{bottom.get('line2', '')}'",
            )
        self.send_line(json.dumps(payload, separators=(",", ":"), ensure_ascii=True))

    def _handle_connected(self, port: str) -> None:
        self._connected = True
        self._port = port
        self._reconnect_timer.stop()
        self.connection_changed.emit(True, port)
        self.log.emit("INFO", f"{port} connection opened")
        self._emit_stats()

    def _handle_disconnected(self, port: str) -> None:
        was_connected = self._connected
        self._connected = False
        self._arduino_ready = False
        self.connection_changed.emit(False, port)
        self.ready_changed.emit(False)
        if was_connected:
            self.log.emit("WARNING" if not self._desired_disconnect else "INFO", f"{port} connection closed")
        self._emit_stats()
        if not self._desired_disconnect and self._auto_reconnect and self._port:
            self._schedule_reconnect()

    def _handle_error(self, message: str) -> None:
        self.log.emit("ERROR", message)
        self._emit_stats()

    def _handle_raw_line(self, _line: str) -> None:
        self._total_messages += 1
        self._last_message_time = datetime.now()
        self._emit_stats()

    def _handle_parsed_message(self, _payload: dict[str, Any]) -> None:
        self._emit_stats()

    def _handle_ready(self) -> None:
        self._arduino_ready = True
        self.ready_changed.emit(True)
        self.log.emit("INFO", "Arduino ready")
        self._emit_stats()

    def _handle_button_count(self, count: int) -> None:
        self.log.emit("INFO", f"Arduino button count: {count}")
        self._emit_stats()

    def _handle_device_ready(self, payload: dict[str, Any]) -> None:
        self._device_capabilities = dict(payload)
        firmware = payload.get("firmware_version", "?")
        self.log.emit("INFO", f"Device ready: firmware {firmware}")
        self.device_ready.emit(payload)
        self._emit_stats()

    def _handle_diagnostic_line(self, line: str) -> None:
        self._diagnostics.append(line)
        self.log.emit("INFO", line)
        self.diagnostic_line.emit(line)
        self._emit_stats()

    def _handle_invalid_json(self, line: str) -> None:
        self._invalid_json_count += 1
        self.log.emit("WARNING", f"Invalid JSON received: {line}")
        self._emit_stats()

    def _handle_unknown_line(self, line: str) -> None:
        self._unknown_message_count += 1
        self.log.emit("WARNING", f"Unknown serial message: {line}")
        self._emit_stats()

    def _schedule_reconnect(self) -> None:
        interval_ms = self._reconnect_interval_seconds * 1000
        self.log.emit("INFO", f"Reconnect scheduled in {self._reconnect_interval_seconds} seconds")
        self._reconnect_timer.start(interval_ms)

    def _attempt_reconnect(self) -> None:
        if self._port and not self._connected:
            self.connect_to_port(
                self._port,
                self._baud_rate,
                auto_reconnect=self._auto_reconnect,
                reconnect_interval_seconds=self._reconnect_interval_seconds,
            )

    def _emit_stats(self) -> None:
        self.stats_changed.emit(self.stats())

    def _cleanup_thread(self) -> None:
        self._thread = None
        self._worker = None
