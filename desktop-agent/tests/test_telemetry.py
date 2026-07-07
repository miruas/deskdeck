from __future__ import annotations

from deskdeck.telemetry import CounterSample, NvidiaSmiProvider, RateCalculator, _clamp_percent, _format_uptime


def test_clamp_percent_limits_values():
    assert _clamp_percent(-10) == 0
    assert _clamp_percent(42.4) == 42
    assert _clamp_percent(120) == 100
    assert _clamp_percent("bad") == 0


def test_format_uptime_is_lcd_friendly():
    assert _format_uptime(60 * 7) == "7M"
    assert _format_uptime(60 * 65) == "1H 05M"
    assert _format_uptime(60 * 60 * 26 + 60 * 3) == "1D 02H 03M"


def test_nvidia_smi_parse():
    gpu = NvidiaSmiProvider.parse_csv_line("RTX 4090, 87, 64, 1234, 24576, 55, 312.4")

    assert gpu.available is True
    assert gpu.name == "RTX 4090"
    assert gpu.utilization_percent == 87
    assert gpu.temperature_c == 64
    assert gpu.vram_used_mb == 1234
    assert gpu.vram_total_mb == 24576
    assert gpu.fan_speed_percent == 55
    assert gpu.power_draw_w == 312.4


def test_gpu_unavailable_when_nvidia_smi_parse_invalid():
    gpu = NvidiaSmiProvider.parse_csv_line("")

    assert gpu.available is False


def test_disk_rate_calculation():
    calc = RateCalculator()
    calc.disk_rates(CounterSample(timestamp=1.0, read_bytes=100, write_bytes=200))

    rates = calc.disk_rates(CounterSample(timestamp=3.0, read_bytes=500, write_bytes=1000))

    assert rates["read_bps"] == 200
    assert rates["write_bps"] == 400


def test_network_rate_calculation():
    calc = RateCalculator()
    calc.network_rates(CounterSample(timestamp=1.0, sent_bytes=100, recv_bytes=200))

    rates = calc.network_rates(CounterSample(timestamp=3.0, sent_bytes=500, recv_bytes=1000))

    assert rates["upload_bps"] == 200
    assert rates["download_bps"] == 400
