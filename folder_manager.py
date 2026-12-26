#!/usr/bin/python3
"""
GUI Builder & Manager for custom zero-daemon App Folders on Linux Mint (Cinnamon).
Create, edit, reorder, and customize app folders, their icons, and desktop shortcuts.
"""

import configparser
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Pango  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
FOLDERS_DIR = BASE_DIR / "folders"
POPUP_SCRIPT = BASE_DIR / "app_folder.py"
MANAGER_CSS = BASE_DIR / "manager.css"
DESKTOP_DIR = Path.home() / "Desktop"

COMMON_FOLDER_ICONS = [
    "folder",
    "folder-visiting",
    "folder-documents",
    "folder-download",
    "folder-music",
    "folder-pictures",
    "folder-videos",
    "folder-templates",
    "applications-accessories",
    "applications-development",
    "applications-education",
    "applications-games",
    "applications-graphics",
    "applications-internet",
    "applications-multimedia",
    "applications-office",
    "applications-science",
    "applications-system",
    "applications-utilities",
    "preferences-desktop",
    "utilities-terminal",
    "system-file-manager",
    "user-bookmarks",
    "emblem-favorite",
]


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "app-folder"


def load_pixbuf_icon(icon_spec: str, size: int) -> GdkPixbuf.Pixbuf:
    expanded = os.path.expanduser(icon_spec or "")
    if expanded and os.path.isfile(expanded):
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(
                expanded, size, size, True
            )
        except Exception:
            pass

    theme = Gtk.IconTheme.get_default()
    if icon_spec:
        try:
            pb = theme.load_icon(icon_spec, size, Gtk.IconLookupFlags.FORCE_SIZE)
            if pb:
                return pb
        except Exception:
            pass

    try:
        return theme.load_icon(
            "application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE
        )
    except Exception:
        return GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, size, size)


def make_image(icon_spec: str, size: int) -> Gtk.Image:
    return Gtk.Image.new_from_pixbuf(load_pixbuf_icon(icon_spec, size))


def choose_image_file(parent: Gtk.Window) -> str | None:
    dialog = Gtk.FileChooserDialog(
        title="Choose Icon Image",
        parent=parent,
        action=Gtk.FileChooserAction.OPEN,
    )
    dialog.add_buttons(
        Gtk.STOCK_CANCEL,
        Gtk.ResponseType.CANCEL,
        Gtk.STOCK_OPEN,
        Gtk.ResponseType.OK,
    )
    img_filter = Gtk.FileFilter()
    img_filter.set_name("Images (PNG, SVG, JPG, ICO, XPM)")
    for pat in ("*.png", "*.svg", "*.jpg", "*.jpeg", "*.ico", "*.xpm"):
        img_filter.add_pattern(pat)
    dialog.add_filter(img_filter)

    all_filter = Gtk.FileFilter()
    all_filter.set_name("All Files")
    all_filter.add_pattern("*")
    dialog.add_filter(all_filter)

    result = None
    if dialog.run() == Gtk.ResponseType.OK:
        result = dialog.get_filename()
    dialog.destroy()
    return result


def choose_executable_file(parent: Gtk.Window) -> str | None:
    dialog = Gtk.FileChooserDialog(
        title="Choose Executable or Script",
        parent=parent,
        action=Gtk.FileChooserAction.OPEN,
    )
    dialog.add_buttons(
        Gtk.STOCK_CANCEL,
        Gtk.ResponseType.CANCEL,
        Gtk.STOCK_OPEN,
        Gtk.ResponseType.OK,
    )
    result = None
    if dialog.run() == Gtk.ResponseType.OK:
        result = shlex.quote(dialog.get_filename())
    dialog.destroy()
    return result


def scan_installed_apps() -> list[dict]:
    """Read installed .desktop entries for quick import."""
    dirs = [
        Path("/usr/share/applications"),
        Path.home() / ".local/share/applications",
    ]
    seen = set()
    apps = []
    for d in dirs:
        if not d.exists():
            continue
        for path in sorted(d.glob("*.desktop")):
            cp = configparser.ConfigParser(interpolation=None)
            try:
                cp.read(path, encoding="utf-8")
            except Exception:
                continue
            if "Desktop Entry" not in cp:
                continue
            entry = cp["Desktop Entry"]
            if entry.get("NoDisplay", "").lower() == "true":
                continue
            if entry.get("Hidden", "").lower() == "true":
                continue
            name = entry.get("Name", "").strip()
            exec_cmd = entry.get("Exec", "").strip()
            icon = entry.get("Icon", "application-x-executable").strip()
            if not name or not exec_cmd:
                continue
            # Strip freedesktop field codes (%u, %U, %f, %F, %i, %c, %k)
            cleaned_cmd = re.sub(r"\s+%[uUfFdDnNickvm]", "", exec_cmd).strip()
            key = (name.lower(), cleaned_cmd)
            if key in seen:
                continue
            seen.add(key)
            apps.append({"name": name, "icon": icon, "command": cleaned_cmd})
    apps.sort(key=lambda a: a["name"].lower())
    return apps


class ThemeIconDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window, current_icon: str = ""):
        super().__init__(
            title="Pick Theme Icon",
            transient_for=parent,
            flags=Gtk.DialogFlags.MODAL,
        )
        self.set_default_size(520, 420)
        self.selected_icon = current_icon

        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self.add_button("Select", Gtk.ResponseType.OK)

        content = self.get_content_area()
        content.set_spacing(10)
        content.set_margin_top(12)
        content.set_margin_bottom(12)
        content.set_margin_start(12)
        content.set_margin_end(12)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text(
            "Type any GTK icon name (e.g. folder, firefox, code)..."
        )
        self.search_entry.set_text(current_icon)
        self.search_entry.connect("search-changed", self._on_filter_changed)
        content.pack_start(self.search_entry, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        content.pack_start(scrolled, True, True, 0)

        self.flowbox = Gtk.FlowBox()
        self.flowbox.set_valign(Gtk.Align.START)
        self.flowbox.set_max_children_per_line(4)
        self.flowbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.flowbox.set_row_spacing(8)
        self.flowbox.set_column_spacing(8)
        self.flowbox.connect("child-activated", self._on_child_activated)
        scrolled.add(self.flowbox)

        theme = Gtk.IconTheme.get_default()
        all_icons = set(COMMON_FOLDER_ICONS)
        for name in theme.list_icons(None):
            if name.startswith(("folder", "applications-", "emblem-", "user-")):
                all_icons.add(name)

        self._icon_names = sorted(all_icons)
        self._populate_icons("")
        self.show_all()

    def _populate_icons(self, query: str) -> None:
        for child in self.flowbox.get_children():
            self.flowbox.remove(child)
        q = query.strip().lower()
        matches = [n for n in self._icon_names if not q or q in n.lower()][:80]
        if q and q not in matches:
            matches.insert(0, query.strip())

        for icon_name in matches:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.set_size_request(105, 76)
            img = make_image(icon_name, 36)
            lbl = Gtk.Label(label=icon_name)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            lbl.set_max_width_chars(13)
            box.pack_start(img, False, False, 0)
            box.pack_start(lbl, False, False, 0)
            child = Gtk.FlowBoxChild()
            child.icon_name = icon_name
            child.add(box)
            self.flowbox.add(child)
        self.flowbox.show_all()

    def _on_filter_changed(self, entry: Gtk.SearchEntry) -> None:
        text = entry.get_text().strip()
        self.selected_icon = text
        self._populate_icons(text)

    def _on_child_activated(self, _flowbox, child: Gtk.FlowBoxChild) -> None:
        self.selected_icon = child.icon_name
        self.search_entry.set_text(child.icon_name)
        self.response(Gtk.ResponseType.OK)


class AppEditDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window, app: dict | None = None):
        super().__init__(
            title="Edit App" if app else "Add Custom App",
            transient_for=parent,
            flags=Gtk.DialogFlags.MODAL,
        )
        self.set_default_size(480, 240)
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self.add_button("Save", Gtk.ResponseType.OK)

        app = app or {"name": "", "icon": "application-x-executable", "command": ""}

        content = self.get_content_area()
        content.set_spacing(12)
        content.set_margin_top(14)
        content.set_margin_bottom(14)
        content.set_margin_start(14)
        content.set_margin_end(14)

        grid = Gtk.Grid(column_spacing=10, row_spacing=10)
        content.pack_start(grid, True, True, 0)

        # Name
        grid.attach(Gtk.Label(label="Name:", xalign=1), 0, 0, 1, 1)
        self.name_entry = Gtk.Entry()
        self.name_entry.set_text(app.get("name", ""))
        self.name_entry.set_hexpand(True)
        grid.attach(self.name_entry, 1, 0, 3, 1)

        # Command
        grid.attach(Gtk.Label(label="Command:", xalign=1), 0, 1, 1, 1)
        self.cmd_entry = Gtk.Entry()
        self.cmd_entry.set_text(app.get("command", ""))
        self.cmd_entry.set_hexpand(True)
        grid.attach(self.cmd_entry, 1, 1, 2, 1)
        browse_cmd_btn = Gtk.Button(label="Browse...")
        browse_cmd_btn.connect("clicked", self._on_browse_cmd)
        grid.attach(browse_cmd_btn, 3, 1, 1, 1)

        # Icon
        grid.attach(Gtk.Label(label="Icon:", xalign=1), 0, 2, 1, 1)
        icon_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.icon_preview = make_image(app.get("icon", ""), 32)
        self.icon_entry = Gtk.Entry()
        self.icon_entry.set_text(app.get("icon", ""))
        self.icon_entry.set_hexpand(True)
        self.icon_entry.connect("changed", self._on_icon_changed)
        browse_img_btn = Gtk.Button(label="Image...")
        browse_img_btn.connect("clicked", self._on_browse_img)
        theme_btn = Gtk.Button(label="Theme...")
        theme_btn.connect("clicked", self._on_pick_theme)

        icon_row.pack_start(self.icon_preview, False, False, 0)
        icon_row.pack_start(self.icon_entry, True, True, 0)
        icon_row.pack_start(browse_img_btn, False, False, 0)
        icon_row.pack_start(theme_btn, False, False, 0)
        grid.attach(icon_row, 1, 2, 3, 1)

        self.show_all()

    def _on_icon_changed(self, _entry: Gtk.Entry) -> None:
        pb = load_pixbuf_icon(self.icon_entry.get_text().strip(), 32)
        self.icon_preview.set_from_pixbuf(pb)

    def _on_browse_cmd(self, _btn: Gtk.Button) -> None:
        chosen = choose_executable_file(self)
        if chosen:
            self.cmd_entry.set_text(chosen)

    def _on_browse_img(self, _btn: Gtk.Button) -> None:
        chosen = choose_image_file(self)
        if chosen:
            self.icon_entry.set_text(chosen)

    def _on_pick_theme(self, _btn: Gtk.Button) -> None:
        dlg = ThemeIconDialog(self, self.icon_entry.get_text().strip())
        if dlg.run() == Gtk.ResponseType.OK and dlg.selected_icon:
            self.icon_entry.set_text(dlg.selected_icon)
        dlg.destroy()

    def get_app(self) -> dict:
        return {
            "name": self.name_entry.get_text().strip() or "App",
            "icon": self.icon_entry.get_text().strip() or "application-x-executable",
            "command": self.cmd_entry.get_text().strip(),
        }


class InstalledAppsDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window):
        super().__init__(
            title="Import Installed App",
            transient_for=parent,
            flags=Gtk.DialogFlags.MODAL,
        )
        self.set_default_size(520, 460)
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self.add_button("Add Selected", Gtk.ResponseType.OK)

        content = self.get_content_area()
        content.set_spacing(10)
        content.set_margin_top(12)
        content.set_margin_bottom(12)
        content.set_margin_start(12)
        content.set_margin_end(12)

        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search installed applications...")
        self.search_entry.connect("search-changed", self._on_search_changed)
        content.pack_start(self.search_entry, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        content.pack_start(scrolled, True, True, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-activated", lambda *_: self.response(Gtk.ResponseType.OK))
        scrolled.add(self.listbox)

        self._apps = scan_installed_apps()
        self._populate("")
        self.show_all()

    def _populate(self, query: str) -> None:
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        q = query.strip().lower()
        for app in self._apps:
            if q and q not in app["name"].lower() and q not in app["command"].lower():
                continue
            row = Gtk.ListBoxRow()
            row.app_data = app
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.set_margin_top(4)
            box.set_margin_bottom(4)
            box.set_margin_start(6)
            box.set_margin_end(6)

            box.pack_start(make_image(app["icon"], 28), False, False, 0)
            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            name_lbl = Gtk.Label(label=app["name"], xalign=0)
            cmd_lbl = Gtk.Label(label=app["command"], xalign=0)
            cmd_lbl.get_style_context().add_class("muted-text")
            cmd_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            vbox.pack_start(name_lbl, False, False, 0)
            vbox.pack_start(cmd_lbl, False, False, 0)
            box.pack_start(vbox, True, True, 0)
            row.add(box)
            self.listbox.add(row)
        self.listbox.show_all()

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._populate(entry.get_text())

    def get_selected_app(self) -> dict | None:
        row = self.listbox.get_selected_row()
        return dict(row.app_data) if row else None


class FolderManagerWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="App Folder Builder")
        self.set_default_size(940, 650)
        self.connect("destroy", Gtk.main_quit)

        FOLDERS_DIR.mkdir(parents=True, exist_ok=True)
        self.current_path: Path | None = None
        self.current_data: dict = {}
        self._loading = False

        self._build_ui()
        self._load_folders_list()

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add(root)

        # Left sidebar
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        sidebar.get_style_context().add_class("sidebar")
        sidebar.set_size_request(255, -1)
        root.pack_start(sidebar, False, False, 0)

        sb_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sb_title = Gtk.Label(label="App Folders", xalign=0)
        sb_title.get_style_context().add_class("sidebar-title")
        new_btn = Gtk.Button(label="+ New")
        new_btn.connect("clicked", self._on_new_folder)
        sb_header.pack_start(sb_title, True, True, 0)
        sb_header.pack_start(new_btn, False, False, 0)
        sidebar.pack_start(sb_header, False, False, 0)

        sb_scroll = Gtk.ScrolledWindow()
        sb_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.folder_listbox = Gtk.ListBox()
        self.folder_listbox.get_style_context().add_class("folder-list")
        self.folder_listbox.connect("row-selected", self._on_folder_selected)
        sb_scroll.add(self.folder_listbox)
        sidebar.pack_start(sb_scroll, True, True, 0)

        sb_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.preview_btn = Gtk.Button(label="Preview Popup")
        self.preview_btn.connect("clicked", self._on_preview_popup)
        self.delete_btn = Gtk.Button(label="Trash")
        self.delete_btn.get_style_context().add_class("danger-btn")
        self.delete_btn.connect("clicked", self._on_delete_folder)
        sb_actions.pack_start(self.preview_btn, True, True, 0)
        sb_actions.pack_start(self.delete_btn, False, False, 0)
        sidebar.pack_start(sb_actions, False, False, 0)

        # Right editor pane
        editor_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        editor_wrap.get_style_context().add_class("editor-pane")
        root.pack_start(editor_wrap, True, True, 0)

        editor_scroll = Gtk.ScrolledWindow()
        editor_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        editor_wrap.pack_start(editor_scroll, True, True, 0)

        editor_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        editor_scroll.add(editor_body)

        # Folder Settings Card
        settings_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        settings_card.get_style_context().add_class("section-card")
        editor_body.pack_start(settings_card, False, False, 0)

        sec1_lbl = Gtk.Label(label="Folder Settings", xalign=0)
        sec1_lbl.get_style_context().add_class("section-title")
        settings_card.pack_start(sec1_lbl, False, False, 0)

        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        settings_card.pack_start(grid, False, False, 0)

        # Title
        grid.attach(Gtk.Label(label="Folder Name:", xalign=1), 0, 0, 1, 1)
        self.title_entry = Gtk.Entry()
        self.title_entry.set_hexpand(True)
        grid.attach(self.title_entry, 1, 0, 5, 1)

        # Folder Icon
        grid.attach(Gtk.Label(label="Folder Icon:", xalign=1), 0, 1, 1, 1)
        icon_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.folder_icon_preview = make_image("folder-visiting", 36)
        self.folder_icon_entry = Gtk.Entry()
        self.folder_icon_entry.set_hexpand(True)
        self.folder_icon_entry.connect("changed", self._on_folder_icon_changed)
        browse_icon_btn = Gtk.Button(label="Browse Image...")
        browse_icon_btn.connect("clicked", self._on_browse_folder_icon)
        theme_icon_btn = Gtk.Button(label="Theme Icon...")
        theme_icon_btn.connect("clicked", self._on_pick_folder_theme_icon)

        icon_box.pack_start(self.folder_icon_preview, False, False, 0)
        icon_box.pack_start(self.folder_icon_entry, True, True, 0)
        icon_box.pack_start(browse_icon_btn, False, False, 0)
        icon_box.pack_start(theme_icon_btn, False, False, 0)
        grid.attach(icon_box, 1, 1, 5, 1)

        # Columns, Icon Size, Position
        grid.attach(Gtk.Label(label="Columns:", xalign=1), 0, 2, 1, 1)
        self.cols_spin = Gtk.SpinButton.new_with_range(1, 8, 1)
        grid.attach(self.cols_spin, 1, 2, 1, 1)

        grid.attach(Gtk.Label(label="Icon Size:", xalign=1), 2, 2, 1, 1)
        self.size_spin = Gtk.SpinButton.new_with_range(24, 96, 4)
        grid.attach(self.size_spin, 3, 2, 1, 1)

        grid.attach(Gtk.Label(label="Popup Position:", xalign=1), 4, 2, 1, 1)
        self.pos_combo = Gtk.ComboBoxText()
        self.pos_combo.append("center", "Center of Screen")
        self.pos_combo.append("mouse", "At Mouse Cursor")
        grid.attach(self.pos_combo, 5, 2, 1, 1)

        # Desktop Shortcut checkbox
        self.desktop_check = Gtk.CheckButton(
            label="Create / Update Desktop shortcut (~Desktop)"
        )
        self.desktop_check.set_active(True)
        grid.attach(self.desktop_check, 1, 3, 5, 1)

        # Apps Card
        apps_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        apps_card.get_style_context().add_class("section-card")
        editor_body.pack_start(apps_card, True, True, 0)

        apps_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sec2_lbl = Gtk.Label(label="Apps in Folder", xalign=0)
        sec2_lbl.get_style_context().add_class("section-title")
        add_custom_btn = Gtk.Button(label="+ Custom App")
        add_custom_btn.connect("clicked", self._on_add_custom_app)
        add_installed_btn = Gtk.Button(label="+ Installed App")
        add_installed_btn.connect("clicked", self._on_add_installed_app)

        apps_hdr.pack_start(sec2_lbl, True, True, 0)
        apps_hdr.pack_start(add_installed_btn, False, False, 0)
        apps_hdr.pack_start(add_custom_btn, False, False, 0)
        apps_card.pack_start(apps_hdr, False, False, 0)

        self.apps_listbox = Gtk.ListBox()
        self.apps_listbox.get_style_context().add_class("apps-list")
        self.apps_listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        apps_card.pack_start(self.apps_listbox, True, True, 0)

        # Footer
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.status_label = Gtk.Label(label="", xalign=0)
        self.status_label.get_style_context().add_class("status-ok")
        self.save_btn = Gtk.Button(label="Save Folder & Update Shortcut")
        self.save_btn.get_style_context().add_class("primary-btn")
        self.save_btn.connect("clicked", self._on_save_folder)

        footer.pack_start(self.status_label, True, True, 0)
        footer.pack_start(self.save_btn, False, False, 0)
        editor_wrap.pack_start(footer, False, False, 0)

    def _load_folders_list(self, select_path: Path | None = None) -> None:
        for child in self.folder_listbox.get_children():
            self.folder_listbox.remove(child)

        files = sorted(FOLDERS_DIR.glob("*.json"))
        if not files:
            default_file = FOLDERS_DIR / "quick-apps.json"
            default_data = {
                "title": "Quick Apps",
                "folder_icon": "folder-visiting",
                "columns": 3,
                "icon_size": 48,
                "position": "center",
                "desktop_shortcut": True,
                "apps": [],
            }
            default_file.write_text(json.dumps(default_data, indent=2), encoding="utf-8")
            files = [default_file]

        target_row = None
        for path in files:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            row = Gtk.ListBoxRow()
            row.folder_path = path
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            icon_spec = data.get("folder_icon", "folder-visiting")
            box.pack_start(make_image(icon_spec, 26), False, False, 0)

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            t_lbl = Gtk.Label(label=data.get("title", path.stem), xalign=0)
            t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            c_lbl = Gtk.Label(label=f"{len(data.get('apps', []))} apps", xalign=0)
            c_lbl.get_style_context().add_class("muted-text")
            vbox.pack_start(t_lbl, False, False, 0)
            vbox.pack_start(c_lbl, False, False, 0)
            box.pack_start(vbox, True, True, 0)

            row.add(box)
            self.folder_listbox.add(row)
            if select_path and path == select_path:
                target_row = row

        self.folder_listbox.show_all()
        if target_row is None:
            target_row = self.folder_listbox.get_row_at_index(0)
        if target_row is not None:
            self.folder_listbox.select_row(target_row)

    def _on_folder_selected(self, _lb, row: Gtk.ListBoxRow | None) -> None:
        if row is None:
            return
        self._load_folder(row.folder_path)

    def _load_folder(self, path: Path) -> None:
        self._loading = True
        self.current_path = path
        self.current_data = json.loads(path.read_text(encoding="utf-8"))

        self.title_entry.set_text(self.current_data.get("title", "Apps"))
        self.folder_icon_entry.set_text(
            self.current_data.get("folder_icon", "folder-visiting")
        )
        self.cols_spin.set_value(int(self.current_data.get("columns", 3)))
        self.size_spin.set_value(int(self.current_data.get("icon_size", 48)))
        self.pos_combo.set_active_id(self.current_data.get("position", "center"))
        self.desktop_check.set_active(bool(self.current_data.get("desktop_shortcut", True)))

        self._refresh_apps_list()
        self.status_label.set_text("")
        self._loading = False

    def _refresh_apps_list(self) -> None:
        for child in self.apps_listbox.get_children():
            self.apps_listbox.remove(child)

        apps = self.current_data.get("apps", [])
        for idx, app in enumerate(apps):
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.pack_start(make_image(app.get("icon", ""), 32), False, False, 0)

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            name_lbl = Gtk.Label(label=app.get("name", "App"), xalign=0)
            cmd_lbl = Gtk.Label(label=app.get("command", ""), xalign=0)
            cmd_lbl.get_style_context().add_class("muted-text")
            cmd_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            vbox.pack_start(name_lbl, False, False, 0)
            vbox.pack_start(cmd_lbl, False, False, 0)
            box.pack_start(vbox, True, True, 0)

            up_btn = Gtk.Button(label="↑")
            up_btn.set_sensitive(idx > 0)
            up_btn.connect("clicked", self._on_move_app, idx, -1)

            down_btn = Gtk.Button(label="↓")
            down_btn.set_sensitive(idx < len(apps) - 1)
            down_btn.connect("clicked", self._on_move_app, idx, 1)

            edit_btn = Gtk.Button(label="Edit")
            edit_btn.connect("clicked", self._on_edit_app, idx)

            rem_btn = Gtk.Button(label="Remove")
            rem_btn.get_style_context().add_class("danger-btn")
            rem_btn.connect("clicked", self._on_remove_app, idx)

            box.pack_start(up_btn, False, False, 0)
            box.pack_start(down_btn, False, False, 0)
            box.pack_start(edit_btn, False, False, 0)
            box.pack_start(rem_btn, False, False, 0)

            row.add(box)
            self.apps_listbox.add(row)

        self.apps_listbox.show_all()

    def _on_folder_icon_changed(self, _entry: Gtk.Entry) -> None:
        pb = load_pixbuf_icon(self.folder_icon_entry.get_text().strip(), 36)
        self.folder_icon_preview.set_from_pixbuf(pb)

    def _on_browse_folder_icon(self, _btn: Gtk.Button) -> None:
        chosen = choose_image_file(self)
        if chosen:
            self.folder_icon_entry.set_text(chosen)

    def _on_pick_folder_theme_icon(self, _btn: Gtk.Button) -> None:
        dlg = ThemeIconDialog(self, self.folder_icon_entry.get_text().strip())
        if dlg.run() == Gtk.ResponseType.OK and dlg.selected_icon:
            self.folder_icon_entry.set_text(dlg.selected_icon)
        dlg.destroy()

    def _on_move_app(self, _btn: Gtk.Button, idx: int, delta: int) -> None:
        apps = self.current_data.setdefault("apps", [])
        new_idx = idx + delta
        if 0 <= new_idx < len(apps):
            apps[idx], apps[new_idx] = apps[new_idx], apps[idx]
            self._refresh_apps_list()

    def _on_edit_app(self, _btn: Gtk.Button, idx: int) -> None:
        apps = self.current_data.setdefault("apps", [])
        dlg = AppEditDialog(self, apps[idx])
        if dlg.run() == Gtk.ResponseType.OK:
            apps[idx] = dlg.get_app()
            self._refresh_apps_list()
        dlg.destroy()

    def _on_remove_app(self, _btn: Gtk.Button, idx: int) -> None:
        apps = self.current_data.setdefault("apps", [])
        if 0 <= idx < len(apps):
            apps.pop(idx)
            self._refresh_apps_list()

    def _on_add_custom_app(self, _btn: Gtk.Button) -> None:
        dlg = AppEditDialog(self)
        if dlg.run() == Gtk.ResponseType.OK:
            self.current_data.setdefault("apps", []).append(dlg.get_app())
            self._refresh_apps_list()
        dlg.destroy()

    def _on_add_installed_app(self, _btn: Gtk.Button) -> None:
        dlg = InstalledAppsDialog(self)
        if dlg.run() == Gtk.ResponseType.OK:
            app = dlg.get_selected_app()
            if app:
                self.current_data.setdefault("apps", []).append(app)
                self._refresh_apps_list()
        dlg.destroy()

    def _desktop_path_for(self, json_path: Path) -> Path:
        if json_path.stem == "quick-apps":
            return DESKTOP_DIR / "QuickApps.desktop"
        return DESKTOP_DIR / f"app-folder-{json_path.stem}.desktop"

    def _write_desktop_shortcut(self, json_path: Path, data: dict) -> Path:
        DESKTOP_DIR.mkdir(parents=True, exist_ok=True)
        desktop_path = self._desktop_path_for(json_path)
        title = data.get("title", "App Folder")
        icon = os.path.expanduser(data.get("folder_icon", "folder-visiting"))
        content = (
            "[Desktop Entry]\n"
            "Version=1.0\n"
            "Type=Application\n"
            f"Name={title}\n"
            f"Comment=Open {title} app folder\n"
            f"Exec=/usr/bin/python3 {POPUP_SCRIPT} --config {json_path}\n"
            f"Icon={icon}\n"
            "Terminal=false\n"
            "Categories=Utility;\n"
            "StartupNotify=false\n"
        )
        desktop_path.write_text(content, encoding="utf-8")
        os.chmod(desktop_path, 0o755)
        return desktop_path

    def _on_save_folder(self, _btn: Gtk.Button) -> None:
        if not self.current_path:
            return
        self.current_data["title"] = self.title_entry.get_text().strip() or "Apps"
        self.current_data["folder_icon"] = (
            self.folder_icon_entry.get_text().strip() or "folder-visiting"
        )
        self.current_data["columns"] = int(self.cols_spin.get_value())
        self.current_data["icon_size"] = int(self.size_spin.get_value())
        self.current_data["position"] = self.pos_combo.get_active_id() or "center"
        self.current_data["desktop_shortcut"] = self.desktop_check.get_active()

        self.current_path.write_text(
            json.dumps(self.current_data, indent=2), encoding="utf-8"
        )

        if self.current_data["desktop_shortcut"]:
            shortcut = self._write_desktop_shortcut(self.current_path, self.current_data)
            self.status_label.set_text(
                f"Saved! Updated {shortcut.name} on Desktop."
            )
        else:
            self.status_label.set_text(f"Saved {self.current_path.name}.")

        self._load_folders_list(select_path=self.current_path)

    def _on_new_folder(self, _btn: Gtk.Button) -> None:
        dlg = Gtk.Dialog(
            title="New App Folder",
            transient_for=self,
            flags=Gtk.DialogFlags.MODAL,
        )
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button("Create", Gtk.ResponseType.OK)

        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.pack_start(Gtk.Label(label="Folder Name:", xalign=0), False, False, 0)
        entry = Gtk.Entry()
        entry.set_text("My Apps")
        entry.set_activates_default(True)
        dlg.set_default_response(Gtk.ResponseType.OK)
        box.pack_start(entry, False, False, 0)
        dlg.show_all()

        if dlg.run() == Gtk.ResponseType.OK:
            title = entry.get_text().strip() or "New Folder"
            base_slug = slugify(title)
            candidate = FOLDERS_DIR / f"{base_slug}.json"
            counter = 2
            while candidate.exists():
                candidate = FOLDERS_DIR / f"{base_slug}-{counter}.json"
                counter += 1

            data = {
                "title": title,
                "folder_icon": "folder-visiting",
                "columns": 3,
                "icon_size": 48,
                "position": "center",
                "desktop_shortcut": True,
                "apps": [],
            }
            candidate.write_text(json.dumps(data, indent=2), encoding="utf-8")
            self._write_desktop_shortcut(candidate, data)
            self._load_folders_list(select_path=candidate)
            self.status_label.set_text(f"Created '{title}' and Desktop shortcut.")
        dlg.destroy()

    def _on_preview_popup(self, _btn: Gtk.Button) -> None:
        if not self.current_path:
            return
        self._on_save_folder(_btn)
        subprocess.Popen(
            ["/usr/bin/python3", str(POPUP_SCRIPT), "--config", str(self.current_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )

    def _on_delete_folder(self, _btn: Gtk.Button) -> None:
        if not self.current_path:
            return
        title = self.current_data.get("title", self.current_path.stem)
        dlg = Gtk.MessageDialog(
            transient_for=self,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Move '{title}' and its Desktop shortcut to Trash?",
        )
        resp = dlg.run()
        dlg.destroy()
        if resp != Gtk.ResponseType.YES:
            return

        shortcut = self._desktop_path_for(self.current_path)
        if self.current_path.exists():
            subprocess.run(["gio", "trash", str(self.current_path)], check=False)
        if shortcut.exists():
            subprocess.run(["gio", "trash", str(shortcut)], check=False)

        self._load_folders_list()
        self.status_label.set_text(f"Moved '{title}' to Trash.")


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
    apply_css(MANAGER_CSS)
    win = FolderManagerWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
