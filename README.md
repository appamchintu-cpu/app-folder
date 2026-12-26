# App Folder Popup & Builder

A lightweight, **zero-daemon**, mobile-style app folder popup and GUI builder for **Linux Mint (Cinnamon)** and other X11/GTK 3 desktops.

Instead of running a background service or tray icon, each folder is a standard `.desktop` shortcut that opens a fast GTK 3 popup on click, launches your chosen app in a detached session, and exits immediately to free 100% of its memory.

---

## Features

- **Zero Background Resource Usage:** No daemon, no systemd service, no tray icon. Uses 0 MB RAM when closed.
- **Frameless Rounded Popup:** Native GTK 3 window with 32-bit RGBA transparency, dark CSS theme, and responsive grid (`Gtk.FlowBox`).
- **Detached App Launching:** Apps are spawned in a new session (`start_new_session=True`) so they keep running after the popup closes.
- **Instant Auto-Close:** Closes immediately after launching an app, pressing `Escape`, or clicking outside the window.
- **App Folder Builder GUI (`folder_manager.py`):**
  - Create and manage multiple custom app folders.
  - Customize each folder's icon (pick any PNG/SVG/JPG image or GTK theme icon).
  - Import apps directly from installed `.desktop` entries or add custom commands/scripts.
  - Reorder apps (`↑` / `↓`), configure grid columns, icon size, and popup position (`Center` or `At Mouse Cursor`).
  - Automatically creates and updates executable `.desktop` shortcuts on `~/Desktop`.

---

## Requirements

- **Linux** with **GTK 3** and **Python 3** (tested on Linux Mint / Cinnamon)
- **PyGObject (`python3-gi`)**

Install dependencies on **Linux Mint / Ubuntu / Debian**:
```bash
sudo apt update
sudo apt install -y python3 python3-gi gir1.2-gtk-3.0
```

On **Fedora**:
```bash
sudo dnf install -y python3 python3-gobject gtk3
```

On **Arch Linux**:
```bash
sudo pacman -S python python-gobject gtk3
```

> **Note:** On composited desktops (Cinnamon, GNOME, XFCE with compositor, KDE), rounded corners and transparency work out of the box.

---

## Quick Setup

### 1. Clone the repository
```bash
git clone https://github.com/appamchintu-cpu/app-folder.git
cd app-folder
chmod +x app_folder.py folder_manager.py
```

### 2. Launch the App Folder Builder GUI
```bash
/usr/bin/python3 folder_manager.py
```

Inside the Builder:
1. Click **`+ New`** to create a folder (or edit the default `Quick Apps` folder).
2. Set your **Folder Name**, **Folder Icon** (`Browse Image...` or `Theme Icon...`), **Columns**, **Icon Size**, and **Popup Position**.
3. Add apps using **`+ Installed App`** (searches your system apps) or **`+ Custom App`** (any command, script, or web app).
4. Click **`Save Folder & Update Shortcut`** — this saves the config in `folders/<name>.json` and creates an executable `.desktop` shortcut on your `~/Desktop`.
5. Double-click the new shortcut on your Desktop to open your popup!

### 3. (Optional) Add the Builder itself to your Desktop / App Menu
Create `~/.local/share/applications/app-folder-builder.desktop` (replace `/path/to/app-folder` with your actual clone path):
```ini
[Desktop Entry]
Version=1.0
Type=Application
Name=App Folder Builder
Comment=Create and customize desktop app folders
Exec=/usr/bin/python3 /path/to/app-folder/folder_manager.py
Icon=folder-new
Terminal=false
Categories=Utility;Settings;
StartupNotify=false
```

---

## Usage & CLI

You can also open any folder config directly from a terminal, panel launcher, or custom keyboard shortcut:
```bash
/usr/bin/python3 /path/to/app-folder/app_folder.py --config /path/to/app-folder/folders/my-folder.json
```

If `--config` is omitted, `app_folder.py` falls back to `apps.json` in the project root.

---

## Customization

### Folder Config (`folders/*.json` or `apps.json`)
```json
{
  "title": "Quick Apps",
  "folder_icon": "folder-visiting",
  "columns": 3,
  "icon_size": 48,
  "position": "center",
  "desktop_shortcut": true,
  "apps": [
    {
      "name": "Terminal",
      "icon": "utilities-terminal",
      "command": "gnome-terminal"
    }
  ]
}
```
- `icon`: Accepts either a GTK icon theme name (e.g. `firefox`, `utilities-terminal`) or a file path (e.g. `/path/to/icon.png`).
- `position`: `"center"` or `"mouse"`.

### Styling (`style.css` & `manager.css`)
Edit `style.css` to customize the popup's background color, transparency, border radius, tile hover effects, and typography.

---

## Project Structure

```text
app-folder/
├── app_folder.py      # Lightweight popup window & detached launcher
├── folder_manager.py  # GUI builder for creating/editing folders & shortcuts
├── style.css          # GTK CSS styling for the popup window
├── manager.css        # GTK CSS styling for the builder GUI
├── apps.json          # Default fallback config
└── folders/           # User-created folder configs (gitignored)
```

---

## How It Works Under the Hood

- **PyGObject (`gi`):** Binds Python directly to native `libgtk-3` via GObject Introspection (`#!/usr/bin/python3` ensures system `python3-gi` is used even if a virtualenv is active).
- **Rounded Corners:** Requests a 32-bit RGBA visual (`screen.get_rgba_visual()`), disables window decorations (`set_decorated(False)`), makes the outer `window` transparent in CSS, and styles an inner `.folder-container` with `border-radius: 24px`.
- **Detached Launch:** Uses `subprocess.Popen(..., start_new_session=True, stdin/stdout/stderr=DEVNULL, close_fds=True)` so `os.setsid()` detaches the launched app from the popup before `Gtk.main_quit()` exits the Python process.
