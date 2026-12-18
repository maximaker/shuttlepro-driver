# ShuttlePRO driver

A small driver for the Contour ShuttlePRO V2 (also ShuttleXpress) on Windows and macOS.
It turns the buttons, jog wheel and shuttle ring into keyboard shortcuts, with a
settings page in your browser and an icon in the tray / menu bar.

## Features
- Profiles, with **automatic switching** based on the window in front (e.g. any window whose title contains "riverside").
- A **Shift button**: hold it to give the other buttons and the jog wheel a second set of commands.
- **Macros**: one button can send several shortcuts in a row, with pauses.
- Shuttle ring in **repeat** mode (key repeats faster the further you turn) or **speed** mode (one press per notch), with a dead zone and a fix for worn ring sensors.
- **Test mode**: see what each control would do without sending keys.
- Undo/redo for setting changes, reset to defaults, export/import, printable cheat sheet.
- Tray icon: connection status, profile switching, test mode, quit. Connect/disconnect notifications (Windows).
- **Check for updates** pulls the latest version when installed from Git.

## Install (or update)
Windows, in PowerShell:

    irm https://raw.githubusercontent.com/maximaker/shuttlepro-driver/main/get.ps1 | iex

macOS, in Terminal:

    curl -fsSL https://raw.githubusercontent.com/maximaker/shuttlepro-driver/main/get.sh | bash

Both install into a `shuttlepro` folder in your home folder and keep your settings.
After that, **More → Check for updates** in the settings page updates it.

### Manual install
Windows (PowerShell, from this folder):

    powershell -ExecutionPolicy Bypass -File install-windows.ps1

macOS (Terminal, from this folder):

    bash install-mac.sh

macOS asks for **Input Monitoring** and **Accessibility** permission the first time.
For switching profiles by window title on macOS, also allow **Screen Recording**
(macOS only shares window titles with apps that have it).

## Files
- `shuttle.py`: the driver, settings server and tray icon
- `ui.html`: the settings page
- `default_config.json`: built-in profiles; your own settings live in `config.json` (not tracked)

## Landing page
`docs/` is the GitHub Pages site. Its device drawing is copied from the settings page:
after changing the drawing in `ui.html`, run `node tools/build-landing-device.js`.
