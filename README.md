# App Folder Popup & Builder (Linux Mint / Cinnamon)

A lightweight, zero-daemon, mobile-style app folder popup and GUI builder for Linux Mint (Cinnamon).

## Features

- **Zero Background Resource Usage:** No daemon, no systemd service, no tray icon. Launches fresh from a `.desktop` shortcut and exits immediately after launching your chosen app.
- **Frameless Rounded Popup:** Native GTK 3 window with 32-bit RGBA transparency, CSS dark theme, and `Gtk.FlowBox` grid layout.
- **Detached App Launching:** Spawns apps in a new session (`start_new_session=True`, `DEVNULL`, `close_fds=True`) so they keep running after the popup closes.
- **App Folder Builder GUI:** Create multiple custom app folders, customize folder icons (image file or GTK theme icon), import installed `.desktop` apps, add custom commands/scripts, reorder tiles, and auto-generate Desktop shortcuts.

## Tech Stack

- **Python 3** (`/usr/bin/python3` with `python3-gi`)
- **GTK 3 (PyGObject)** via GObject Introspection (`Gtk`, `Gdk`, `GdkPixbuf`, `Pango`)
- **GTK CSS** (`style.css`, `manager.css`)
- **JSON** (`folders/*.json`)
- **Freedesktop `.desktop` entries**

## Usage

### Open the Builder GUI
```bash
/usr/bin/python3 folder_manager.py
```

### Open a Folder Popup directly
```bash
/usr/bin/python3 app_folder.py --config folders/quick-apps.json
```
