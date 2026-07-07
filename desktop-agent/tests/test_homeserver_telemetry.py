from __future__ import annotations

from deskdeck.homeserver_telemetry import HomeserverProvider, HomeserverSettings, parse_ssh_arguments


def test_parse_homeserver_shortcut_ssh_arguments():
    args = (
        "-NoExit -Command \"ssh -i 'C:\\Users\\Administrator\\.ssh\\homeserver_ed25519' "
        "-o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new miruas@192.168.1.163\""
    )

    parsed = parse_ssh_arguments(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", args)

    assert parsed["ssh_user"] == "miruas"
    assert parsed["ssh_host"] == "192.168.1.163"
    assert parsed["ssh_port"] == 22
    assert parsed["identity_file"] == r"C:\Users\Administrator\.ssh\homeserver_ed25519"


def test_homeserver_output_parse_online_server_disk_and_services():
    provider = HomeserverProvider(HomeserverSettings())
    output = "\n".join(
        [
            "HOSTNAME\tdebian",
            "OS\tDebian GNU/Linux",
            "KERNEL\t6.1.0",
            "PRIMARY_IP\t192.168.1.163",
            "CPU_PERCENT\t12",
            "CPU_CORES\t4",
            "LOAD\t0.10 0.20 0.15",
            "CPU_TEMP\t45",
            "MemTotal:\t16777216",
            "MemAvailable:\t13421772",
            "SwapTotal:\t8388608",
            "SwapFree:\t7864320",
            "UPTIME_SECONDS\t1045440",
            "DISK_PRIMARY_AVAILABLE\t1",
            "DISK_PRIMARY_MOUNT\t/",
            "DISK_PRIMARY_TOTAL\t128849018880",
            "DISK_PRIMARY_USED\t45097156608",
            "DISK_PRIMARY_FREE\t83751862272",
            "DISK_PRIMARY_PERCENT\t35",
            "DISK_SECONDARY_AVAILABLE\t0",
            "NET_RX\t100",
            "NET_TX\t200",
            "DOCKER_AVAILABLE\t1",
            "DOCKER_RUNNING\t12",
            "DOCKER_TOTAL\t12",
            "SYSTEMD_FAILED\t0",
            "SERVICE_ssh\tactive",
            "SERVICE_docker\tactive",
        ]
    )

    payload = provider._parse_output(output, 123)

    assert payload["status"] == "online"
    assert payload["hostname"] == "debian"
    assert payload["cpu"]["percent"] == 12
    assert payload["cpu"]["temperature_c"] == 45
    assert payload["disks"]["primary"]["percent"] == 35
    assert payload["disks"]["secondary"]["available"] is False
    assert payload["docker"]["running"] == 12
    assert payload["services"] == {"ssh": "ACTIVE", "docker": "ACTIVE"}
