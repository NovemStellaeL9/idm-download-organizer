"""Core file organizing logic and watchdog integration."""

from __future__ import annotations

import os
import shutil
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from app.platform_paths import normalize_user_path
from app.utils import ensure_dir, get_logger
from app.validator import is_safe_folder_name, resolve_within

IGNORE_NAMES = {
    ".DS_Store",
    "desktop.ini",
    "Thumbs.db",
    ".organizer_log.txt",
    "organizer.log",
}
TEMP_DOWNLOAD_EXTENSIONS = {"crdownload", "download", "part", "opdownload", "tmp"}
TEMP_DOWNLOAD_KEYWORDS = {".com.google.chrome", ".tmp"}


class Organizer:
    """Organize files from the configured Downloads directory into category folders."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.download_path = Path(normalize_user_path(config["download_path"]))
        self.categories = sorted(
            [category for category in config["categories"] if category.get("enabled", True)],
            key=lambda item: int(item.get("priority", 999)),
        )
        self.idm_mode = bool(config.get("idm_mode", True))
        self.watch_recursive = bool(config.get("watch_recursive", False))
        self.logger = get_logger(config.get("log_file", "logs/organizer.log"))
        self.observer: Observer | None = None
        # Guards the critical move section so a watcher worker and a Run-Once pass
        # can never resolve a destination and move onto it at the same time.
        self.lock = threading.Lock()
        # Debounce: paths currently being handled by a worker thread. Repeated
        # watchdog events for the same path are ignored while one is in flight.
        self._inflight: set[str] = set()
        self._inflight_lock = threading.Lock()
        # Precompute an O(1) extension -> category lookup respecting priority
        # (categories are already sorted so the first owner of an extension wins),
        # plus the General fallback used for unknown extensions.
        self._ext_map = self._build_ext_map()
        self._fallback_category = next(
            (
                category
                for category in self.categories
                if category.get("name", "").lower() == "general"
            ),
            None,
        )

    def category_folder_names(self) -> set[str]:
        """Return the set of managed folder names."""
        return {str(category["folder_name"]).strip() for category in self.categories}

    def create_folders(self) -> None:
        """Ensure all configured target folders exist.

        Unsafe or escaping folder names are skipped rather than created so a
        crafted config can never materialize a directory outside the base.
        """
        ensure_dir(self.download_path)
        for category in self.categories:
            folder_name = str(category["folder_name"]).strip()
            if not is_safe_folder_name(folder_name):
                self.logger.warning("Skipping unsafe category folder name: %r", folder_name)
                continue
            target = resolve_within(self.download_path, folder_name)
            if target is None:
                self.logger.warning("Category folder escapes base, skipped: %r", folder_name)
                continue
            ensure_dir(target)

    def make_unique_path(self, destination_path: Path) -> Path:
        """Return a non-conflicting path by appending a numeric suffix when needed."""
        if not destination_path.exists():
            return destination_path

        base_name = destination_path.stem
        suffix = destination_path.suffix
        parent = destination_path.parent
        counter = 1

        while True:
            candidate = parent / f"{base_name} ({counter}){suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def _build_ext_map(self) -> dict[str, dict[str, Any]]:
        """Build an extension -> category map, first (highest-priority) owner wins."""
        ext_map: dict[str, dict[str, Any]] = {}
        for category in self.categories:
            for item in category.get("extensions", []):
                normalized = str(item).lower().lstrip(".")
                if normalized and normalized not in ext_map:
                    ext_map[normalized] = category
        return ext_map

    def detect_category(self, file_name: str) -> dict[str, Any] | None:
        """Match a file name against enabled category extensions (O(1) lookup)."""
        extension = Path(file_name).suffix.lower().lstrip(".")
        category = self._ext_map.get(extension)
        if category is not None:
            return category
        return self._fallback_category

    def file_is_stable(
        self,
        path: Path,
        checks: int = 3,
        interval: float = 1.0,
        quiet_period: float = 3.0,
    ) -> bool:
        """Check that a file size is no longer changing before moving it.

        Files whose modification time is older than ``quiet_period`` are treated
        as already stable and returned immediately: a file that has sat untouched
        in Downloads for any length of time cannot be a partial IDM/browser
        download in progress. This keeps Run Once fast on an existing backlog of
        thousands of files while still applying the full poll-and-wait check to
        anything that was written to moments ago.
        """
        if not path.exists() or not path.is_file():
            return False

        try:
            mtime = path.stat().st_mtime
        except FileNotFoundError:
            return False

        if time.time() - mtime > quiet_period:
            return True

        last_size = None
        stable_hits = 0

        for _ in range(checks + 1):
            try:
                current_size = path.stat().st_size
            except FileNotFoundError:
                return False

            if current_size == last_size:
                stable_hits += 1
            else:
                stable_hits = 0

            last_size = current_size
            time.sleep(interval)

        return stable_hits >= 2

    def should_skip(self, path: Path) -> bool:
        """Return True when the file should not be processed."""
        if path.name in IGNORE_NAMES:
            return True
        if path.is_dir():
            return True
        if self.idm_mode and path.parent.name in self.category_folder_names():
            return True

        extension = path.suffix.lower().lstrip(".")
        lowered_name = path.name.lower()

        if extension in TEMP_DOWNLOAD_EXTENSIONS:
            return True
        if any(keyword in lowered_name for keyword in TEMP_DOWNLOAD_KEYWORDS):
            return True

        return False

    @staticmethod
    def _atomic_move(source: Path, destination: Path) -> None:
        """Move ``source`` to ``destination`` atomically when possible.

        ``os.replace`` is an atomic rename on the same filesystem; on a
        cross-device move it raises ``OSError``, so fall back to ``shutil.move``.
        ``destination`` is pre-computed to be collision-free by the caller.
        """
        try:
            os.replace(source, destination)
        except OSError:
            shutil.move(str(source), str(destination))

    def move_file(self, path: Path) -> str:
        """Move one file to the correct category folder and return a readable status."""
        if self.should_skip(path):
            return f"Skipped: {path.name}"

        # Never follow symlinks: a symlink in Downloads could redirect the move to
        # an arbitrary target outside the managed area.
        if path.is_symlink():
            self.logger.warning("Skipped symlink: %s", path.name)
            return f"Skipped symlink: {path.name}"

        if not self.file_is_stable(path):
            return f"Skipped unstable: {path.name}"

        category = self.detect_category(path.name)
        if not category:
            return f"No category found: {path.name}"

        folder_name = str(category["folder_name"]).strip()
        if not is_safe_folder_name(folder_name):
            self.logger.warning("Rejected unsafe category folder name: %r", folder_name)
            return f"Skipped unsafe category: {path.name}"

        target_folder = resolve_within(self.download_path, folder_name)
        if target_folder is None:
            self.logger.warning("Category path escapes base, rejected: %r", folder_name)
            return f"Skipped unsafe category: {path.name}"

        target_folder.mkdir(parents=True, exist_ok=True)

        try:
            # Lock only the fast critical section: computing a collision-free name
            # and performing the move must be atomic w.r.t. other workers, but the
            # slow stability check above runs unlocked so the app stays responsive.
            with self.lock:
                # Re-check at move time (TOCTOU): the source must still be a real,
                # non-symlink file right before we act on it.
                if not path.is_file() or path.is_symlink():
                    return f"Skipped missing: {path.name}"
                destination = self.make_unique_path(target_folder / path.name)
                self._atomic_move(path, destination)
            self.logger.info("Moved %s -> %s", path.name, target_folder.name)
            return f"Moved: {path.name} -> {target_folder.name}"
        except PermissionError:
            self.logger.warning("Skipped in use: %s", path.name)
            return f"Skipped in use: {path.name}"
        except FileNotFoundError:
            return f"Skipped missing: {path.name}"
        except Exception as exc:
            self.logger.exception("Unexpected move error for %s", path.name)
            return f"Error moving {path.name}: {exc}"

    def run_once(self, on_progress: Callable[[str, int, int], None] | None = None) -> list[str]:
        """Process the current contents of the Downloads directory one time.

        ``on_progress``, when given, is called after each file with the result
        message, the 1-based index just completed, and the total count, so a
        caller (e.g. the UI) can report progress in real time instead of
        waiting for the whole batch to finish.
        """
        self.create_folders()
        # Snapshot the listing using os.scandir for high performance and low memory
        try:
            with os.scandir(self.download_path) as it:
                entries = [Path(entry.path) for entry in it]
        except OSError as exc:
            self.logger.error("Failed to scan directory: %s", exc)
            return [f"Failed to scan directory: {exc}"]

        total = len(entries)
        results: list[str] = []
        for index, entry in enumerate(entries, start=1):
            result = self.move_file(entry)
            results.append(result)
            if on_progress is not None:
                on_progress(result, index, total)
        return results

    def cleanup_legacy_folders(self) -> list[str]:
        """Move content from older folder names into the current naming convention."""
        legacy_map = {
            "videos": "Video",
            "documents": "Documents",
            "zipFiles": "Compressed",
            "others": "General",
            "photos": "Photos",
            "code": "General",
            "folders": "General",
            "music": "Music",
        }

        results: list[str] = []
        for old_name, new_name in legacy_map.items():
            source = resolve_within(self.download_path, old_name)
            target = resolve_within(self.download_path, new_name)
            if source is None or target is None:
                continue

            # Skip symlinked directories so cleanup never traverses out of base.
            if not source.exists() or not source.is_dir() or source.is_symlink():
                continue

            try:
                with os.scandir(source) as it:
                    items = [Path(entry.path) for entry in it]
            except OSError:
                continue

            target.mkdir(parents=True, exist_ok=True)
            for item in items:
                if item.is_symlink():
                    continue
                self._atomic_move(item, self.make_unique_path(target / item.name))

            try:
                source.rmdir()
                results.append(f"Cleaned legacy folder: {old_name} -> {new_name}")
            except OSError:
                results.append(f"Legacy folder not empty: {old_name}")

        return results

    def _schedule(self, path: Path) -> None:
        """Handle a watchdog event off the observer thread, once per path.

        The stability check can block for several seconds; running it on the
        observer's dispatch thread would stall event delivery and risk missed
        events. Each path is processed by a short-lived worker thread, and the
        in-flight set debounces the event storm a single download produces.
        """
        key = str(path)
        with self._inflight_lock:
            if key in self._inflight:
                return
            self._inflight.add(key)

        def worker() -> None:
            try:
                self.move_file(path)
            except Exception:  # pragma: no cover - defensive, worker must not die silently
                self.logger.exception("Watcher worker failed for %s", path.name)
            finally:
                with self._inflight_lock:
                    self._inflight.discard(key)

        threading.Thread(target=worker, name="organizer-move", daemon=True).start()

    def start_watch(self) -> str:
        """Start the watchdog observer for real-time organizing."""
        if self.observer is not None:
            return "Watcher already running."

        organizer = self

        class Handler(FileSystemEventHandler):
            """Watchdog callback wrapper that forwards file events to the organizer."""

            def on_created(self, event):
                if event.is_directory:
                    return
                organizer._schedule(Path(event.src_path))

            def on_modified(self, event):
                if event.is_directory:
                    return
                organizer._schedule(Path(event.src_path))

        self.create_folders()
        self.observer = Observer()
        self.observer.schedule(Handler(), str(self.download_path), recursive=self.watch_recursive)
        self.observer.start()
        self.logger.info("Watcher started at %s", self.download_path)
        return f"Watching: {self.download_path}"

    def stop_watch(self) -> str:
        """Stop the watchdog observer."""
        if self.observer is None:
            return "Watcher is not running."

        self.observer.stop()
        self.observer.join()
        self.observer = None
        self.logger.info("Watcher stopped")
        return "Watcher stopped."
