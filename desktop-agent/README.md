# DeskDeck Desktop Agent

DeskDeck Desktop Agent is the Windows configuration and runtime app for the DeskDeck Arduino controller.

The Arduino sends physical button state. The desktop app connects to the serial port, displays the 10-key device, stores profiles, executes local actions when physical key presses arrive, and sends local Windows telemetry back to the Arduino LCD menu.

## Requirements

- Windows 11
- Python 3.11 or newer
- Arduino Mega 2560 running the DeskDeck firmware
- USB serial connection at 115200 baud

## Install

PowerShell:

```powershell
cd desktop-agent
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
python main.py
```

## Run Hidden in System Tray

```powershell
python main.py --tray
```

When DeskDeck is minimized or closed, it remains running in the Windows system tray. Use the tray icon to reopen it. Use `Exit` from the tray menu to fully quit.

## Test

```powershell
pytest
```

## Connection Flow

1. Connect the Arduino Mega 2560 over USB.
2. Close Arduino Serial Monitor or PlatformIO monitor if they are open.
3. Start DeskDeck.
4. DeskDeck tries to auto-detect Arduino-like serial ports.
5. If auto-connect does not pick the right port, open `Connection`, select the COM port, and click `Connect`.

Baud rate is fixed at:

```text
115200
```

When auto-connect is enabled, DeskDeck keeps scanning for the Arduino while disconnected. If the Arduino is plugged in after the app is already running, the app connects automatically when the COM port appears.

## GUI Layout

The GUI mirrors the physical 2 x 5 button layout:

```text
1 2 3 4 5
6 7 8 9 0
```

Arduino ID `10` is displayed as `0` in the GUI. The config key remains `"10"`.

## Action Behavior

Each key has exactly one action.

Mouse-clicking a keycap in the GUI only selects the key for editing. It does not run the action. Actions run only when the Arduino sends a physical `pressed` event.

Supported action types:

- None
- Launch Program
- Open URL
- Hotkey
- Run Command

## Config File

Default location:

```text
desktop-agent/config.json
```

`config.json` is created automatically on first run and is intentionally ignored by Git because it stores local COM ports and user-specific application paths. Use `config.example.json` as a clean reference template.

Example:

```json
{
  "name": "Notepad",
  "action": {
    "type": "launch",
    "path": "notepad.exe",
    "args": []
  }
}
```

Older configs that contain `short_press` are migrated to the new single `action` field when loaded.

## Profiles

Profiles are stored in the same JSON config file. Every profile owns its own 10-key mapping. The `Default` profile is protected from deletion.

## Logs

The `Logs` page shows:

- Serial connection events
- Arduino ready messages
- Received button events
- Invalid JSON warnings
- Unknown serial messages
- Action start/failure messages

## Local Telemetry

DeskDeck monitors only the Windows computer running the desktop app in this release. It sends rendered LCD frames to the Arduino while the serial connection is open:

- CPU usage
- CPU cores and frequency
- Memory usage
- Swap usage
- Disk usage for the configured path
- Disk read/write rate
- Network download/upload rate
- Windows uptime
- Host name
- OS information

## LCD Menu

Menu state is owned by the desktop app. Arduino only reports physical controls and renders frames.

Pages:

- Overview
- CPU
- GPU
- Memory
- Disk
- Network
- System

Controls:

- SELECT short: detail mode
- SELECT long: pinned mode
- BACK short: Overview
- BACK long: reset menu state
- MODE short: auto rotate
- MODE long: backlight

Pinned mode prevents potentiometer page changes and auto rotate. Auto rotate advances every 5 seconds.

Telemetry settings are available on the `Settings` page. Homeserver integration is intentionally not part of this version.

## Background Startup

DeskDeck can be started at Windows logon through the current user's Run registry key:

```text
HKCU\Software\Microsoft\Windows\CurrentVersion\Run\DeskDeck
```

The command should point to:

```text
pythonw.exe main.py --tray
```

This is preferred over a Windows Service because DeskDeck has an interactive GUI and a tray icon.

## Troubleshooting

### Serial port is busy

Close Arduino Serial Monitor, PlatformIO monitor, or any other app that may be using the COM port.

### Arduino is not detected

Use `Connection > Refresh Ports`, then select the COM port manually.

### Action does not run

Check the `Logs` page. For launch actions, verify the executable path and arguments. For Discord, use `Update.exe` with `--processStart Discord.exe`.
