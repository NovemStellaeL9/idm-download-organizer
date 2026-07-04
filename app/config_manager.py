"""Config manager for loading, saving, exporting, and restoring app configuration."""

from __future__ import annotations

import json
import os
import time
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.defaults import (
    CONFIG_VERSION,
    DEFAULT_CATEGORIES,
    DEFAULT_IDM_MODE,
    DEFAULT_LOG_FILE,
    DEFAULT_THEME,
    DEFAULT_WATCH_RECURSIVE,
)
from app.platform_paths import get_default_download_path
from app.validator import is_safe_folder_name, resolve_within

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
DEFAULT_CONFIG_PATH = DATA_DIR / "config.json"
BACKUP_DIR = DATA_DIR / "backups"


def build_default_config() -> dict[str, Any]:
    """Create a new default config for first run."""
    return {
        "version": CONFIG_VERSION,
        "download_path": get_default_download_path(),
        "idm_mode": DEFAULT_IDM_MODE,
        "watch_recursive": DEFAULT_WATCH_RECURSIVE,
        "theme": DEFAULT_THEME,
        "log_file": DEFAULT_LOG_FILE,
        "categories": deepcopy(DEFAULT_CATEGORIES),
    }


def _safe_log_file(value: Any) -> str:
    """Constrain the log path so a config value cannot redirect logs elsewhere."""
    if not isinstance(value, str) or not value.strip():
        return DEFAULT_LOG_FILE
    candidate = value.strip()
    if os.path.isabs(candidate) or ".." in Path(candidate).parts:
        return DEFAULT_LOG_FILE
    return candidate


def _normalize_categories(raw: Any) -> list[dict[str, Any]]:
    """Coerce the categories list, dropping malformed or unsafe entries."""
    if not isinstance(raw, list):
        return []
    result: list[dict[str, Any]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name", "")).strip()
        folder_name = str(entry.get("folder_name", "")).strip()
        if not name or not folder_name or not is_safe_folder_name(folder_name):
            continue
        try:
            priority = int(entry.get("priority", 999))
        except (TypeError, ValueError):
            priority = 999
        extensions_raw = entry.get("extensions", [])
        if not isinstance(extensions_raw, list):
            extensions_raw = []
        extensions: list[str] = []
        for ext in extensions_raw:
            normalized = str(ext).strip().lower().lstrip(".")
            if normalized and normalized not in extensions:
                extensions.append(normalized)
        result.append(
            {
                "name": name,
                "folder_name": folder_name,
                "enabled": bool(entry.get("enabled", True)),
                "priority": priority,
                "extensions": extensions,
            }
        )
    return result


def normalize_config(raw: Any) -> dict[str, Any]:
    """Coerce arbitrary loaded data into a well-formed, safe config.

    Config files are untrusted input. This never trusts the file's shape:
    non-dict input, missing keys, wrong types, unsafe folder names, and log-path
    redirection are all repaired against the defaults. Because it always stamps
    the current ``version`` and reshapes to the current schema, it doubles as the
    forward-migration path for older config files.
    """
    if not isinstance(raw, dict):
        return build_default_config()

    theme = raw.get("theme", DEFAULT_THEME)
    categories = _normalize_categories(raw.get("categories"))
    download_path = raw.get("download_path")
    return {
        "version": CONFIG_VERSION,
        "download_path": download_path if isinstance(download_path, str) else "",
        "idm_mode": bool(raw.get("idm_mode", DEFAULT_IDM_MODE)),
        "watch_recursive": bool(raw.get("watch_recursive", DEFAULT_WATCH_RECURSIVE)),
        "theme": theme if theme in {"dark", "light"} else DEFAULT_THEME,
        "log_file": _safe_log_file(raw.get("log_file", DEFAULT_LOG_FILE)),
        "categories": categories if categories else deepcopy(DEFAULT_CATEGORIES),
    }


class ConfigManager:
    """Read and write app config with automatic backups."""

    def __init__(self, config_path: str | Path | None = None) -> None:
        self.config_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    def ensure_exists(self) -> None:
        """Create config.json on first run if it does not exist."""
        if not self.config_path.exists():
            self.save(build_default_config(), create_backup=False)

    def load(self) -> dict[str, Any]:
        """Load config from disk, creating a default file when needed.

        Fails closed: a corrupt or unreadable file is quarantined and replaced by
        safe defaults rather than crashing the app or being trusted. All loaded
        data is normalized to the current schema before use.
        """
        self.ensure_exists()
        try:
            with self.config_path.open("r", encoding="utf-8") as file:
                raw = json.load(file)
        except (json.JSONDecodeError, OSError, ValueError):
            self._quarantine_bad_config()
            raw = build_default_config()

        config = normalize_config(raw)
        path_str = str(config.get("download_path", "")).strip()
        if not path_str or not os.path.exists(path_str):
            config["download_path"] = get_default_download_path()
        return config

    def _quarantine_bad_config(self) -> None:
        """Move an unreadable config aside so a fresh default can be written."""
        try:
            quarantine = self.config_path.with_name(
                f"config_corrupt_{time.strftime('%Y%m%d_%H%M%S')}.json"
            )
            self.config_path.replace(quarantine)
        except OSError:
            pass

    def save(self, config: dict[str, Any], create_backup: bool = True) -> None:
        """Save config to disk and optionally create a backup first."""
        if create_backup and self.config_path.exists():
            self.create_backup()
        with self.config_path.open("w", encoding="utf-8") as file:
            json.dump(config, file, indent=2)

    def create_backup(self) -> Path:
        """Create a timestamped backup of the current config."""
        self.ensure_exists()
        backup_path = BACKUP_DIR / f"config_{time.strftime('%Y%m%d_%H%M%S')}.json"
        backup_path.write_text(self.config_path.read_text(encoding="utf-8"), encoding="utf-8")
        return backup_path

    def list_backups(self) -> list[str]:
        """Return backup file names sorted newest first."""
        return sorted((path.name for path in BACKUP_DIR.glob("*.json")), reverse=True)

    def restore_backup(self, filename: str) -> None:
        """Replace the current config with a saved backup, after validating it.

        The backup filename must be a plain name inside the backups directory
        (no traversal), and its contents are normalized before being written so a
        tampered snapshot cannot reintroduce unsafe values.
        """
        if not is_safe_folder_name(filename):
            raise ValueError(f"Invalid backup name: {filename!r}")
        backup_path = resolve_within(BACKUP_DIR, filename)
        if backup_path is None or not backup_path.exists():
            raise FileNotFoundError(f"Backup not found: {filename}")
        raw = json.loads(backup_path.read_text(encoding="utf-8"))
        self.save(normalize_config(raw))

    def import_config(self, json_text: str) -> dict[str, Any]:
        """Parse raw JSON text into a normalized, safe config dictionary."""
        return normalize_config(json.loads(json_text))

    def export_config(self, config: dict[str, Any]) -> str:
        """Convert a config dictionary into pretty JSON text."""
        return json.dumps(config, indent=2)

    def clone(self, config: dict[str, Any]) -> dict[str, Any]:
        """Return a deep copy of the given config."""
        return deepcopy(config)
