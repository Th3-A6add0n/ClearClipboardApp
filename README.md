# ⚠️ CuckCoded Project ⚠️

# <img src="https://raw.githubusercontent.com/Th3-A6add0n/ClearClipboardApp/main/assets/icon.svg" alt="ClearClipboardApp" height="60"> ClearClipboardApp — One-Click Clipboard Clearer for Windows

A tiny Windows system tray applet that clears your clipboard with a single
left-click — the same action as **Settings → System → Clipboard → Clear
clipboard data** — without opening any app or settings window.

## What it does

- **Left-click** the tray icon → clipboard is cleared instantly
  (tooltip flashes *"Clipboard cleared!"* as feedback).
- **Right-click** the tray icon → menu with *Clear Clipboard* and *Exit*.
- Clears the **current clipboard** via the Win32 `EmptyClipboard()` API
  (with retries, since other apps can momentarily lock the clipboard).
- Also deletes the **persisted clipboard-history store** (Win+V history)
  if it exists on the machine.

Pure Win32 via `ctypes` — **zero runtime dependencies**.

## Download

Grab the latest `ClearClipboard.exe` from the
[Releases](https://github.com/Th3-A6add0n/ClearClipboardApp/releases) page
and run it. No installation required.

> Note: Windows SmartScreen may warn about unsigned executables.
> Click **More info → Run anyway**, or build it yourself (below).

## Build from source

Requires Python 3.10+ and PyInstaller (`pip install pyinstaller`):

```bash
pyinstaller --noconfirm --onefile --windowed \
  --name ClearClipboard \
  --icon assets/icon.ico \
  --add-data "assets/icon.ico;assets" \
  clear_clipboard_tray.py
```

Or use the bundled spec: `pyinstaller ClearClipboard.spec`

The exe appears in `dist/ClearClipboard.exe`.

### Auto-start with Windows (optional)

Press `Win+R`, type `shell:startup`, and drop a shortcut to
`ClearClipboard.exe` into that folder.

## License

Unlicensed / do whatever, but remember: ⚠️ CuckCoded ⚠️
