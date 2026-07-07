from __future__ import annotations

from deskdeck.main_window import MainWindow
from deskdeck.models import SerialPortInfo


def test_choose_serial_port_prefers_arduino_marker_over_configured_com1():
    ports = [
        SerialPortInfo("COM1", "Communications Port", "ACPI\\PNP0501\\0"),
        SerialPortInfo("COM3", "USB-SERIAL CH340", "USB VID:PID=1A86:7523"),
    ]

    assert MainWindow._choose_serial_port(ports, "COM1") == "COM3"


def test_choose_serial_port_keeps_configured_port_when_it_is_arduino():
    ports = [
        SerialPortInfo("COM3", "USB-SERIAL CH340", "USB VID:PID=1A86:7523"),
        SerialPortInfo("COM4", "USB Serial Device", "USB VID:PID=2341:0042"),
    ]

    assert MainWindow._choose_serial_port(ports, "COM3") == "COM3"
