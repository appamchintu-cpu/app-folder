#!/usr/bin/python3
"""
Lightweight, zero-daemon mobile-style app folder popup for Linux Mint (Cinnamon).
Launches fresh on click, spawns selected app in a detached session, and exits immediately.
"""

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Pango  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = BASE_DIR / "apps.json"
CSS_PATH = BASE_DIR / "style.css"


def load_config(path: Path) -> dict:
    if not path.exists():
        return {
            "title": "Apps",
            "columns": 3,
            "icon_size": 48,
            "position": "center",
            "apps": [],
        }
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_app_icon(icon_spec: str, size: int) -> Gtk.Image:
    """Load an icon from either a filesystem path or the active GTK icon theme."""
    expanded = os.path.expanduser(icon_spec or "")
    if expanded and os.path.isfile(expanded):
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                expanded, size, size, True
            )
            return Gtk.Image.new_from_pixbuf(pixbuf)
        except Exception:
            pass

    theme = Gtk.IconTheme.get_default()
    if icon_spec:
        try:
            pixbuf = theme.load_icon(icon_spec, size, Gtk.IconLookupFlags.FORCE_SIZE)
            if pixbuf:
                return Gtk.Image.new_from_pixbuf(pixbuf)
        except Exception:
            pass

    try:
        pixbuf = theme.load_icon(
            "application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE
        )
        return Gtk.Image.new_from_pixbuf(pixbuf)
    except Exception:
        return Gtk.Image.new_from_icon_name(
            "application-x-executable", Gtk.IconSize.DIALOG
        )


def launch_detached(command: str) -> None:
    """Spawn command in a completely detached session so it survives popup exit."""
    args = shlex.split(command)
    if not args:
        return
    subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


class AppFolderWindow(Gtk.Window):
    def __init__(self, config: dict):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config = config
        self._closing = False

        # Enable RGBA transparency for rounded corners on composited Cinnamon desktop
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)

        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)

        pos = config.get("position", "center")
        if pos == "mouse":
            self.set_position(Gtk.WindowPosition.MOUSE)
        else:
            self.set_position(Gtk.WindowPosition.CENTER)

        self.connect("key-press-event", self.on_key_press)
        self.connect("focus-out-event", self.on_focus_out)
        self.connect("destroy", Gtk.main_quit)

        self._build_ui()

    def _build_ui(self) -> None:
        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        container.get_style_context().add_class("folder-container")
        self.add(container)

        title_text = self.config.get("title", "Apps")
        if title_text:
            title_label = Gtk.Label(label=title_text)
            title_label.get_style_context().add_class("folder-title")
            title_label.set_halign(Gtk.Align.CENTER)
            container.pack_start(title_label, False, False, 0)

        apps = self.config.get("apps", [])
        if not apps:
            empty_label = Gtk.Label(label="No apps configured in apps.json")
            empty_label.get_style_context().add_class("empty-label")
            container.pack_start(empty_label, True, True, 0)
            return

        columns = max(1, int(self.config.get("columns", 3)))
        icon_size = int(self.config.get("icon_size", 48))

        flowbox = Gtk.FlowBox()
        flowbox.get_style_context().add_class("app-grid")
        flowbox.set_valign(Gtk.Align.START)
        flowbox.set_selection_mode(Gtk.SelectionMode.NONE)
        flowbox.set_homogeneous(True)
        flowbox.set_min_children_per_line(min(columns, len(apps)))
        flowbox.set_max_children_per_line(columns)
        flowbox.set_row_spacing(10)
        flowbox.set_column_spacing(10)

        for app in apps:
            btn = self._create_app_button(app, icon_size)
            flowbox.add(btn)

        container.pack_start(flowbox, True, True, 0)

    def _create_app_button(self, app: dict, icon_size: int) -> Gtk.Button:
        name = app.get("name", "App")
        icon_spec = app.get("icon", "")
        command = app.get("command", "")

        btn = Gtk.Button()
        btn.get_style_context().add_class("app-button")
        btn.set_size_request(96, 92)
        btn.set_tooltip_text(name)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)

        image = load_app_icon(icon_spec, icon_size)
        image.set_halign(Gtk.Align.CENTER)

        label = Gtk.Label(label=name)
        label.get_style_context().add_class("app-label")
        label.set_halign(Gtk.Align.CENTER)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(12)

        box.pack_start(image, False, False, 0)
        box.pack_start(label, False, False, 0)
        btn.add(box)

        btn.connect("clicked", self.on_app_clicked, command)
        return btn

    def _quit_cleanly(self) -> None:
        if not self._closing:
            self._closing = True
            Gtk.main_quit()

    def on_app_clicked(self, _button: Gtk.Button, command: str) -> None:
        if command:
            try:
                launch_detached(command)
            except Exception as exc:
                print(f"Failed to launch '{command}': {exc}", file=sys.stderr)
        self._quit_cleanly()

    def on_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            self._quit_cleanly()
            return True
        return False

    def on_focus_out(self, _widget: Gtk.Widget, _event: Gdk.EventFocus) -> bool:
        self._quit_cleanly()
        return False


def apply_css(css_path: Path) -> None:
    if not css_path.exists():
        return
    provider = Gtk.CssProvider()
    provider.load_from_path(str(css_path))
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="App Folder Popup")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Path to folder JSON config",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    apply_css(CSS_PATH)

    win = AppFolderWindow(config)
    win.show_all()
    win.present()
    Gtk.main()


if __name__ == "__main__":
    main()
