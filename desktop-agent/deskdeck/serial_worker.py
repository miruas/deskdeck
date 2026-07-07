from __future__ import annotations

import json
from queue import Empty, Queue
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

try:
    import serial
except ImportError:  # pragma: no cover - runtime dependency
    serial = None


class SerialWorker(QObject):
    """Blocking serial reader intended to run inside a QThread."""

    connected = Signal(str)
    disconnected = Signal(str)
    error = Signal(str)
    raw_line = Signal(str)
    parsed_message = Signal(dict)
    button_event = Signal(dict)
    control_event = Signal(dict)
    menu_event = Signal(dict)
    device_ready = Signal(dict)
    diagnostic_line = Signal(str)
    arduino_ready = Signal()
    button_count = Signal(int)
    invalid_json = Signal(str)
    unknown_line = Signal(str)
    finished = Signal()

    def __init__(self, port: str, baud_rate: int = 115200, timeout_seconds: float = 0.2) -> None:
        super().__init__()
        self.port = port
        self.baud_rate = baud_rate
        self.timeout_seconds = timeout_seconds
        self._running = False
        self._serial: Any = None
        self._write_queue: Queue[str] = Queue()

    @Slot()
    def run(self) -> None:
        if serial is None:
            self.error.emit("pyserial is not installed")
            self.finished.emit()
            return

        self._running = True
        try:
            self._serial = serial.Serial(self.port, self.baud_rate, timeout=self.timeout_seconds)
            self.connected.emit(self.port)
            while self._running:
                self._flush_writes()
                try:
                    raw = self._serial.readline()
                except serial.SerialException as exc:
                    self.error.emit(f"Serial connection lost: {exc}")
                    break

                if not raw:
                    continue
                try:
                    line = raw.decode("utf-8", errors="replace").strip()
                except Exception as exc:  # pragma: no cover - defensive guard
                    self.error.emit(f"Serial decode failed: {exc}")
                    continue

                if not line:
                    continue
                self.raw_line.emit(line)
                self._handle_line(line)
            self._flush_writes()
        except serial.SerialException as exc:
            self.error.emit(f"Could not open {self.port}: {exc}")
        finally:
            self._close_serial()
            self.disconnected.emit(self.port)
            self.finished.emit()

    @Slot()
    def stop(self) -> None:
        self._running = False
        self._close_serial()

    def _close_serial(self) -> None:
        handle = self._serial
        self._serial = None
        if handle is not None:
            try:
                if handle.is_open:
                    handle.close()
            except Exception:
                pass

    def queue_line(self, line: str) -> None:
        text = str(line).strip()
        if text:
            self._write_queue.put(text)

    def _flush_writes(self) -> None:
        handle = self._serial
        if handle is None:
            return

        while True:
            try:
                line = self._write_queue.get_nowait()
            except Empty:
                return
            try:
                handle.write((line + "\n").encode("utf-8"))
            except serial.SerialException as exc:
                self.error.emit(f"Serial write failed: {exc}")
                return

    def _handle_line(self, line: str) -> None:
        if line == "STREAM_DECK_READY":
            self.arduino_ready.emit()
            return
        if line.startswith("BUTTON_COUNT="):
            value = line.split("=", 1)[1].strip()
            try:
                self.button_count.emit(int(value))
            except ValueError:
                self.unknown_line.emit(line)
            return
        if (
            line.startswith("I2C_DEVICE_FOUND=")
            or line.startswith("SOFTWARE_I2C_DEVICE_FOUND=")
            or line.startswith("LCD_TOP_READY=")
            or line.startswith("LCD_BOTTOM_READY=")
            or line.startswith("LCD_TOP_BUS=")
            or line.startswith("LCD_BOTTOM_BUS=")
            or line.startswith("LCD_DIAGNOSTIC=")
            or line.startswith("DISPLAY_FRAME_OK")
            or line.startswith("DISPLAY_RENDER_")
            or line.startswith("DISPLAY_WRITE_NOW")
            or line.startswith("DISPLAY_REINIT")
            or line.startswith("DISPLAY_TOP")
            or line.startswith("DISPLAY_BOTTOM")
            or line.startswith("DISPLAY_JSON_ERROR=")
        ):
            self.diagnostic_line.emit(line)
            return
        if not line.startswith("{"):
            self.unknown_line.emit(line)
            return

        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            self.invalid_json.emit(line)
            return

        if not isinstance(payload, dict):
            self.unknown_line.emit(line)
            return

        self.parsed_message.emit(payload)
        if payload.get("type") == "button":
            self.button_event.emit(payload)
        elif payload.get("type") == "control":
            self.control_event.emit(payload)
        elif payload.get("type") == "menu":
            self.menu_event.emit(payload)
        elif payload.get("type") == "device_ready":
            self.device_ready.emit(payload)
        else:
            self.unknown_line.emit(line)
