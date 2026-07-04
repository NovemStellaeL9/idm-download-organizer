"""Web-based folder picker components for NiceGUI.

Avoids using tkinter's blocking UI dialogs, which freeze the asyncio event
loop and disconnect the WebSocket when run from a background service.
"""

from __future__ import annotations

import os
import string
from pathlib import Path
from nicegui import ui


def get_windows_drives() -> list[str]:
    """Return a list of available drive letters on Windows."""
    drives = []
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            drive = f"{letter}:\\"
            if os.path.exists(drive):
                drives.append(drive)
    return drives


class LocalFolderPicker(ui.dialog):
    """An asynchronous, web-based directory browser built with NiceGUI."""

    def __init__(self, initial_dir: str | None = None, on_select: callable = None) -> None:
        super().__init__()
        
        # Resolve initial directory or default to home folder
        path_str = str(initial_dir or "").strip()
        if path_str and os.path.exists(path_str) and os.path.isdir(path_str):
            self.path = Path(path_str).resolve()
        else:
            self.path = Path(Path.home() / "Downloads").resolve()
            if not self.path.exists():
                self.path = Path.home().resolve()

        self.on_select = on_select

        with self, ui.card().classes("w-[650px] h-[550px] flex flex-col p-4"):
            ui.label("Browse Folders").classes("text-lg font-bold mb-2")
            
            # Navigation bar
            with ui.row().classes("w-full items-center gap-2 mb-2"):
                ui.button(icon="arrow_upward", on_click=self.go_up).props("flat dense").tooltip("Go Up One Level")
                self.path_input = ui.input(
                    label="Current Path",
                    value=str(self.path)
                ).classes("flex-grow").on("keydown.enter", self.refresh)
                ui.button(icon="refresh", on_click=self.refresh).props("flat dense").tooltip("Refresh Folder")

            # Drives list for Windows
            drives = get_windows_drives()
            if drives:
                with ui.row().classes("w-full gap-1 mb-2 items-center"):
                    ui.label("Drives:").classes("text-xs font-semibold mr-1 text-slate-500")
                    for drive in drives:
                        ui.button(
                            drive.rstrip("\\"),
                            on_click=lambda _, d=drive: self.navigate_to(Path(d))
                        ).props("outline dense size=xs").classes("text-xs")

            # Folder listing scroll area
            self.list_container = ui.scroll_area().classes("flex-grow border rounded p-2 mb-4 bg-slate-50 dark:bg-slate-900")
            
            # Action buttons
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=self.close).props("flat")
                ui.button("Select This Folder", on_click=self.select, color="primary")

        self.refresh()

    def refresh(self) -> None:
        """Read files and update the directory display list."""
        input_val = str(self.path_input.value or "").strip()
        if input_val and os.path.exists(input_val) and os.path.isdir(input_val):
            self.path = Path(input_val).resolve()
        else:
            self.path_input.value = str(self.path)
            
        self.list_container.clear()
        with self.list_container:
            try:
                # Get and sort subdirectories (ignoring hidden folders starting with dot)
                subdirs = []
                for item in self.path.iterdir():
                    try:
                        if item.is_dir() and not item.name.startswith("."):
                            subdirs.append(item)
                    except (PermissionError, FileNotFoundError):
                        continue

                sorted_subdirs = sorted(subdirs, key=lambda x: x.name.lower())

                if not sorted_subdirs:
                    ui.label("This folder is empty or has no subdirectories.").classes("text-slate-400 text-sm p-4 italic")
                    return

                with ui.column().classes("w-full gap-1"):
                    for subdir in sorted_subdirs:
                        with ui.row().classes(
                            "items-center hover:bg-slate-200 dark:hover:bg-slate-800 rounded p-2 w-full cursor-pointer transition-colors"
                        ).on("click", lambda _, path=subdir: self.navigate_to(path)):
                            ui.icon("folder", color="warning").classes("mr-2")
                            ui.label(subdir.name).classes("text-sm font-medium text-slate-800 dark:text-slate-200")
            except PermissionError:
                ui.label("Permission Denied: Cannot access this folder.").classes("text-red-500 text-sm p-4 font-semibold")
            except Exception as e:
                ui.label(f"Error listing folder: {e}").classes("text-red-500 text-sm p-4")

    def go_up(self) -> None:
        """Navigate to parent directory."""
        parent = self.path.parent
        if parent != self.path:
            self.navigate_to(parent)

    def navigate_to(self, new_path: Path) -> None:
        """Navigate to a specified Path directory."""
        self.path = new_path
        self.path_input.value = str(self.path)
        self.refresh()

    def select(self) -> None:
        """Confirm selection and trigger callback."""
        if self.on_select:
            self.on_select(str(self.path))
        self.close()
