from __future__ import annotations

import asyncio
import importlib.util
import pkgutil
import queue as queue_module
import sys
from pathlib import Path

# Fix for Windows ConnectionResetError [WinError 10054] on Uvicorn
if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Compat shim: `pkgutil.find_loader` was deprecated in Python 3.4 and removed in
# 3.12. NiceGUI's `vbuild` dependency still calls it at import time, which
# crashes `import nicegui` outright on Python 3.12+. Restore a drop-in
# replacement before importing nicegui; this is a no-op on Python <3.12 where
# the real function still exists.
if not hasattr(pkgutil, "find_loader"):

    def _find_loader_shim(name: str):
        return importlib.util.find_spec(name)

    pkgutil.find_loader = _find_loader_shim  # type: ignore[attr-defined]

from nicegui import run, ui

from app.config_manager import ConfigManager
from app.file_dialogs import LocalFolderPicker
from app.organizer import Organizer
from app.platform_paths import get_default_download_path, normalize_user_path
from app.presets import delete_preset, idm_preset, list_presets, load_preset, save_preset
from app.validator import parse_extensions, validate_config

manager = ConfigManager()
state = manager.load()
organizer: Organizer | None = None

dark_mode = ui.dark_mode(value=state.get("theme", "dark") == "dark")
ui.colors(primary="#2563eb", secondary="#64748b", accent="#0ea5e9")


def apply_theme() -> None:
    state["theme"] = "dark" if dark_mode.value else "light"


def notify_errors(errors: list[str]) -> bool:
    if not errors:
        return False
    for error in errors[:8]:
        ui.notify(error, type="negative")
    if len(errors) > 8:
        ui.notify(f"More errors: {len(errors) - 8}", type="warning")
    return True


def build_runtime_config() -> dict:
    state["download_path"] = normalize_user_path(download_path_input.value or "")
    state["idm_mode"] = bool(idm_mode_switch.value)
    state["watch_recursive"] = bool(recursive_switch.value)
    apply_theme()
    return state


def refresh_categories_table() -> None:
    rows = []
    for index, category in enumerate(
        sorted(state["categories"], key=lambda x: int(x.get("priority", 999))), start=1
    ):
        rows.append(
            {
                "index": index,
                "name": category["name"],
                "folder_name": category["folder_name"],
                "enabled": "Yes" if category.get("enabled", True) else "No",
                "priority": category.get("priority", 999),
                "extensions": ", ".join(category.get("extensions", [])[:10])
                + (" ..." if len(category.get("extensions", [])) > 10 else ""),
            }
        )
    category_table.rows[:] = rows
    category_table.update()


def refresh_backup_options() -> None:
    backup_select.options = manager.list_backups()
    backup_select.update()


def refresh_preset_options() -> None:
    preset_select.options = list_presets()
    preset_select.update()


def refresh_all() -> None:
    refresh_categories_table()
    refresh_backup_options()
    refresh_preset_options()


def save_config() -> None:
    current = build_runtime_config()
    errors = validate_config(current)
    if notify_errors(errors):
        return
    manager.save(current)
    ui.notify("Config saved", type="positive")
    refresh_all()


def reload_config() -> None:
    global state
    state = manager.load()
    download_path_input.value = state["download_path"]
    idm_mode_switch.value = state.get("idm_mode", True)
    recursive_switch.value = state.get("watch_recursive", False)
    dark_mode.value = state.get("theme", "dark") == "dark"
    refresh_all()
    ui.notify("Config reloaded", type="positive")


def set_default_download_path() -> None:
    download_path_input.value = get_default_download_path()
    ui.notify("Default Downloads path detected", type="positive")


def browse_download_path() -> None:
    def on_select(selected_path: str) -> None:
        download_path_input.value = selected_path
        ui.notify(f"Folder selected: {selected_path}", type="positive")

    picker = LocalFolderPicker(download_path_input.value, on_select=on_select)
    picker.open()


def export_config() -> None:
    export_box.value = manager.export_config(state)
    ui.notify("Config exported", type="positive")


def import_config() -> None:
    global state
    try:
        imported = manager.import_config(import_box.value)
    except Exception as exc:
        ui.notify(f"Invalid JSON: {exc}", type="negative")
        return

    errors = validate_config(imported)
    if notify_errors(errors):
        return

    state = imported
    manager.save(state)
    reload_config()
    ui.notify("Config imported", type="positive")


def add_or_update_category(existing_name: str | None = None) -> None:
    initial = {"name": "", "folder_name": "", "enabled": True, "priority": 999, "extensions": []}
    if existing_name:
        initial = next(
            (item for item in state["categories"] if item["name"] == existing_name), initial
        )

    def submit() -> None:
        name = name_input.value.strip()
        folder_name = folder_input.value.strip()
        enabled = bool(enabled_switch.value)
        priority = int(priority_input.value or 999)
        extensions = parse_extensions(ext_input.value)

        if not name or not folder_name:
            ui.notify("Name and folder name are required", type="negative")
            return

        category = {
            "name": name,
            "folder_name": folder_name,
            "enabled": enabled,
            "priority": priority,
            "extensions": extensions,
        }

        if existing_name:
            for index, item in enumerate(state["categories"]):
                if item["name"] == existing_name:
                    state["categories"][index] = category
                    break
        else:
            state["categories"].append(category)

        errors = validate_config(build_runtime_config())
        if notify_errors(errors):
            return

        save_config()
        dialog.close()

    with ui.dialog() as dialog, ui.card().classes("w-[760px]"):
        ui.label("Category Editor").classes("text-xl font-bold")
        with ui.row().classes("w-full gap-4"):
            name_input = ui.input("Category name", value=initial["name"]).classes("w-1/2")
            folder_input = ui.input("Folder name", value=initial["folder_name"]).classes("w-1/2")
        with ui.row().classes("w-full gap-4 items-center"):
            priority_input = ui.number(
                "Priority", value=int(initial["priority"]), min=1, precision=0
            ).classes("w-1/3")
            enabled_switch = ui.switch("Enabled", value=bool(initial["enabled"]))
        ext_input = ui.textarea(
            "Extensions",
            value=", ".join(initial["extensions"]),
            placeholder="pdf, docx, jpg, png",
        ).classes("w-full h-48")
        with ui.row().classes("justify-end w-full"):
            ui.button("Cancel", on_click=dialog.close)
            ui.button("Save", on_click=submit, color="positive")
    dialog.open()


def edit_selected_category() -> None:
    selected = category_table.selected
    if not selected:
        ui.notify("Select one category first", type="warning")
        return
    add_or_update_category(existing_name=selected[0]["name"])


def delete_selected_category() -> None:
    selected = category_table.selected
    if not selected:
        ui.notify("Select one category first", type="warning")
        return
    name = selected[0]["name"]
    state["categories"] = [item for item in state["categories"] if item["name"] != name]
    save_config()


def move_selected_up() -> None:
    selected = category_table.selected
    if not selected:
        ui.notify("Select one category first", type="warning")
        return
    name = selected[0]["name"]
    categories = sorted(state["categories"], key=lambda x: int(x.get("priority", 999)))
    index = next((i for i, item in enumerate(categories) if item["name"] == name), None)
    if index is None or index == 0:
        return
    categories[index]["priority"], categories[index - 1]["priority"] = (
        categories[index - 1]["priority"],
        categories[index]["priority"],
    )
    state["categories"] = categories
    save_config()


def move_selected_down() -> None:
    selected = category_table.selected
    if not selected:
        ui.notify("Select one category first", type="warning")
        return
    name = selected[0]["name"]
    categories = sorted(state["categories"], key=lambda x: int(x.get("priority", 999)))
    index = next((i for i, item in enumerate(categories) if item["name"] == name), None)
    if index is None or index >= len(categories) - 1:
        return
    categories[index]["priority"], categories[index + 1]["priority"] = (
        categories[index + 1]["priority"],
        categories[index]["priority"],
    )
    state["categories"] = categories
    save_config()


async def run_once_now() -> None:
    current = build_runtime_config()
    errors = validate_config(current)
    if notify_errors(errors):
        return
    ui.notify("Organizing...", type="info")
    results_box.value = ""
    progress_label.set_text("Starting...")

    # Progress messages cross from the worker thread to this coroutine through a
    # thread-safe queue; a plain callback can't touch UI elements directly since
    # it doesn't run on the NiceGUI event loop.
    progress_queue: "queue_module.Queue[tuple[str, int, int]]" = queue_module.Queue()

    def on_progress(message: str, index: int, total: int) -> None:
        progress_queue.put((message, index, total))

    # Run off the event loop: the stability check can sleep for seconds, which
    # would otherwise freeze the whole UI.
    task = asyncio.create_task(
        run.io_bound(lambda: Organizer(current).run_once(on_progress=on_progress))
    )

    seen: list[str] = []
    while not task.done():
        latest = _drain_progress(progress_queue, seen)
        if latest is not None:
            message, index, total = latest
            results_box.value = "\n".join(seen[-300:])
            progress_label.set_text(f"Processing {index} / {total}: {message}")
        await asyncio.sleep(0.25)

    _drain_progress(progress_queue, seen)
    results = task.result()
    results_box.value = "\n".join(results[-300:]) if results else "No action"
    progress_label.set_text(f"Done: {len(results)} file(s) processed")
    ui.notify("Run once completed", type="positive")


def _drain_progress(
    progress_queue: "queue_module.Queue[tuple[str, int, int]]",
    seen: list[str],
) -> tuple[str, int, int] | None:
    """Pull all currently-queued progress updates into ``seen``.

    Returns the most recent update (if any) so the caller can refresh a
    single-line status label without re-rendering it once per queued item.
    """
    latest: tuple[str, int, int] | None = None
    while True:
        try:
            latest = progress_queue.get_nowait()
        except queue_module.Empty:
            break
        seen.append(latest[0])
    return latest


async def cleanup_legacy() -> None:
    current = build_runtime_config()
    errors = validate_config(current)
    if notify_errors(errors):
        return
    results = await run.io_bound(lambda: Organizer(current).cleanup_legacy_folders())
    results_box.value = "\n".join(results) if results else "No legacy folders found"
    ui.notify("Legacy cleanup completed", type="positive")


def test_rule() -> None:
    current = build_runtime_config()
    errors = validate_config(current)
    if notify_errors(errors):
        return
    filename = test_filename_input.value.strip()
    if not filename:
        ui.notify("Enter a sample filename", type="warning")
        return
    category = Organizer(current).detect_category(filename)
    rule_result.value = category["folder_name"] if category else "No match"
    ui.notify("Rule tested", type="positive")


def start_watcher() -> None:
    global organizer
    current = build_runtime_config()
    errors = validate_config(current)
    if notify_errors(errors):
        return
    organizer = Organizer(current)
    message = organizer.start_watch()
    watcher_status.set_text(message)
    ui.notify(message, type="positive")


def stop_watcher() -> None:
    global organizer
    if organizer is None:
        ui.notify("Watcher is not running", type="warning")
        return
    message = organizer.stop_watch()
    watcher_status.set_text(message)
    organizer = None
    ui.notify(message, type="positive")


def create_backup() -> None:
    path = manager.create_backup()
    refresh_backup_options()
    ui.notify(f"Backup created: {path.name}", type="positive")


def restore_backup() -> None:
    if not backup_select.value:
        ui.notify("Select a backup first", type="warning")
        return
    manager.restore_backup(backup_select.value)
    reload_config()
    ui.notify("Backup restored", type="positive")


def save_current_as_preset() -> None:
    if not preset_name_input.value.strip():
        ui.notify("Enter preset name", type="warning")
        return
    current = build_runtime_config()
    errors = validate_config(current)
    if notify_errors(errors):
        return
    save_preset(preset_name_input.value.strip(), current)
    refresh_preset_options()
    ui.notify("Preset saved", type="positive")


def load_selected_preset() -> None:
    global state
    if not preset_select.value:
        ui.notify("Select a preset first", type="warning")
        return
    state = load_preset(preset_select.value)
    manager.save(state)
    reload_config()
    ui.notify("Preset loaded", type="positive")


def delete_selected_preset() -> None:
    if not preset_select.value:
        ui.notify("Select a preset first", type="warning")
        return
    delete_preset(preset_select.value)
    refresh_preset_options()
    ui.notify("Preset deleted", type="positive")


def load_idm_preset() -> None:
    global state
    state = idm_preset(download_path_input.value.strip() or get_default_download_path())
    manager.save(state)
    reload_config()
    ui.notify("IDM preset loaded", type="positive")


ui.page_title("Download Organizer UI v4")

with ui.header().classes("items-center justify-between"):
    ui.label("Download Organizer UI v4").classes("text-xl font-bold")
    with ui.row().classes("items-center gap-2"):
        ui.switch(
            "Dark",
            value=dark_mode.value,
            on_change=lambda e: (setattr(dark_mode, "value", e.value), apply_theme()),
        )
        ui.button("Reload", on_click=reload_config)
        ui.button("Save", on_click=save_config, color="positive")

with ui.tabs().classes("w-full") as tabs:
    settings_tab = ui.tab("Settings")
    categories_tab = ui.tab("Categories")
    tools_tab = ui.tab("Tools")
    presets_tab = ui.tab("Presets")
    backups_tab = ui.tab("Backups")
    io_tab = ui.tab("Import/Export")

with ui.tab_panels(tabs, value=settings_tab).classes("w-full"):
    with ui.tab_panel(settings_tab):
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.card().classes("w-[520px]"):
                ui.label("Global Settings").classes("text-lg font-bold")
                download_path_input = ui.input(
                    "Download path", value=state["download_path"]
                ).classes("w-full")
                with ui.row():
                    ui.button("Browse Folder", on_click=browse_download_path)
                    ui.button("Use Default Downloads", on_click=set_default_download_path)
                idm_mode_switch = ui.switch("IDM mode", value=state.get("idm_mode", True))
                recursive_switch = ui.switch(
                    "Recursive watch", value=state.get("watch_recursive", False)
                )
                with ui.row():
                    ui.button("Load IDM Preset", on_click=load_idm_preset)
                    ui.button("Run Once", on_click=run_once_now)
                progress_label = ui.label("")
                with ui.row():
                    ui.button("Start Watcher", on_click=start_watcher, color="positive")
                    ui.button("Stop Watcher", on_click=stop_watcher, color="negative")
                watcher_status = ui.label("Watcher is not running")
            with ui.card().classes("flex-1"):
                ui.label("Recent Actions").classes("text-lg font-bold")
                results_box = ui.textarea(
                    "Results", value="", placeholder="Actions will appear here"
                ).classes("w-full h-80")
    with ui.tab_panel(categories_tab):
        with ui.card().classes("w-full"):
            ui.label("Categories").classes("text-lg font-bold")
            category_table = ui.table(
                columns=[
                    {"name": "index", "label": "#", "field": "index"},
                    {"name": "name", "label": "Name", "field": "name"},
                    {"name": "folder_name", "label": "Folder", "field": "folder_name"},
                    {"name": "enabled", "label": "Enabled", "field": "enabled"},
                    {"name": "priority", "label": "Priority", "field": "priority"},
                    {"name": "extensions", "label": "Extensions", "field": "extensions"},
                ],
                rows=[],
                row_key="name",
                selection="single",
                pagination=12,
            ).classes("w-full")
            with ui.row():
                ui.button("Add", on_click=lambda: add_or_update_category())
                ui.button("Edit", on_click=edit_selected_category)
                ui.button("Delete", on_click=delete_selected_category, color="negative")
                ui.button("Move Up", on_click=move_selected_up)
                ui.button("Move Down", on_click=move_selected_down)
    with ui.tab_panel(tools_tab):
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.card().classes("w-[420px]"):
                ui.label("Test Rule").classes("text-lg font-bold")
                test_filename_input = ui.input(
                    "Sample filename", placeholder="example.movie.srt"
                ).classes("w-full")
                ui.button("Test", on_click=test_rule)
                rule_result = (
                    ui.input("Matched folder", value="").props("readonly").classes("w-full")
                )
            with ui.card().classes("w-[420px]"):
                ui.label("Maintenance").classes("text-lg font-bold")
                ui.button("Cleanup Legacy Folders", on_click=cleanup_legacy)
    with ui.tab_panel(presets_tab):
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.card().classes("w-[420px]"):
                ui.label("Preset Manager").classes("text-lg font-bold")
                preset_name_input = ui.input("Preset name").classes("w-full")
                ui.button("Save Current as Preset", on_click=save_current_as_preset)
                preset_select = ui.select(options=[], label="Saved presets").classes("w-full")
                with ui.row():
                    ui.button("Load Selected", on_click=load_selected_preset)
                    ui.button("Delete Selected", on_click=delete_selected_preset, color="negative")
            with ui.card().classes("flex-1"):
                ui.label("Preset Notes").classes("text-lg font-bold")
                ui.markdown(
                    "Use presets to keep different category sets, for example **IDM**, **Work**, or **Media**."
                )
    with ui.tab_panel(backups_tab):
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.card().classes("w-[420px]"):
                ui.label("Backup Manager").classes("text-lg font-bold")
                ui.button("Create Backup", on_click=create_backup)
                backup_select = ui.select(options=[], label="Available backups").classes("w-full")
                ui.button("Restore Selected Backup", on_click=restore_backup)
            with ui.card().classes("flex-1"):
                ui.label("Backup Notes").classes("text-lg font-bold")
                ui.markdown("The app creates a backup automatically before saving config changes.")
    with ui.tab_panel(io_tab):
        with ui.row().classes("w-full gap-4 items-start"):
            with ui.card().classes("w-1/2"):
                ui.label("Import JSON").classes("text-lg font-bold")
                import_box = ui.textarea(
                    "Import JSON", value="", placeholder="Paste config JSON here"
                ).classes("w-full h-80")
                ui.button("Import", on_click=import_config)
            with ui.card().classes("w-1/2"):
                ui.label("Export JSON").classes("text-lg font-bold")
                ui.button("Export", on_click=export_config)
                export_box = ui.textarea(
                    "Export JSON", value="", placeholder="Exported config will appear here"
                ).classes("w-full h-80")

refresh_all()

# Security: bind to loopback only. This UI can move and delete real files, so it
# must never be reachable from the LAN. NiceGUI defaults to host="0.0.0.0" in
# non-native mode, so the host must be set explicitly. reload=False disables the
# dev/auto-reload machinery for release builds.
if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        host="127.0.0.1",
        port=8080,
        reload=False,
        native=False,
        show=True,
        title="Download Organizer UI v4",
    )
