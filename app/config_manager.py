"""Manajer konfigurasi untuk memuat, menyimpan, mengekspor, dan memulihkan pengaturan aplikasi."""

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
    """Membuat pengaturan bawaan baru saat aplikasi pertama kali dijalankan."""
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
    """Memastikan path file log tetap aman dan berada di lokasi default."""
    if not isinstance(value, str) or not value.strip():
        return DEFAULT_LOG_FILE
    candidate = value.strip()
    if os.path.isabs(candidate) or ".." in Path(candidate).parts:
        return DEFAULT_LOG_FILE
    return candidate


def _normalize_categories(raw: Any) -> list[dict[str, Any]]:
    """Merapikan format daftar kategori, mengabaikan data yang tidak lengkap atau tidak aman."""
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
    """Menyelaraskan data masukan acak agar menjadi konfigurasi yang aman dan valid.

    Berfungsi mendeteksi data yang korup atau versi lama, lalu memperbaruinya 
    ke struktur terbaru yang aman.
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
    """Mengelola pembacaan, penyimpanan, ekspor, dan pemulihan berkas konfigurasi."""

    def __init__(self, config_path: str | Path | None = None) -> None:
        self.config_path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    def ensure_exists(self) -> None:
        """Memastikan file config.json selalu ada, jika belum ada maka akan dibuat default-nya."""
        if not self.config_path.exists():
            self.save(build_default_config(), create_backup=False)

    def load(self) -> dict[str, Any]:
        """Membaca konfigurasi dari disk.

        Jika file rusak atau tidak terbaca, aplikasi akan mencadangkan file rusak tersebut
        dan otomatis menggantinya dengan pengaturan bawaan agar aplikasi tidak crash.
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
        """Memindahkan berkas konfigurasi yang rusak agar tidak mengganggu pembuatan konfigurasi baru."""
        try:
            quarantine = self.config_path.with_name(
                f"config_corrupt_{time.strftime('%Y%m%d_%H%M%S')}.json"
            )
            self.config_path.replace(quarantine)
        except OSError:
            pass

    def save(self, config: dict[str, Any], create_backup: bool = True) -> None:
        """Menyimpan konfigurasi ke disk dan membuat salinan cadangan terlebih dahulu."""
        if create_backup and self.config_path.exists():
            self.create_backup()
        with self.config_path.open("w", encoding="utf-8") as file:
            json.dump(config, file, indent=2)

    def create_backup(self) -> Path:
        """Membuat salinan cadangan berstempel waktu dari konfigurasi saat ini."""
        self.ensure_exists()
        backup_path = BACKUP_DIR / f"config_{time.strftime('%Y%m%d_%H%M%S')}.json"
        backup_path.write_text(self.config_path.read_text(encoding="utf-8"), encoding="utf-8")
        return backup_path

    def list_backups(self) -> list[str]:
        """Mengembalikan daftar nama berkas cadangan, diurutkan dari yang terbaru."""
        return sorted((path.name for path in BACKUP_DIR.glob("*.json")), reverse=True)

    def restore_backup(self, filename: str) -> None:
        """Mengganti konfigurasi saat ini dengan berkas cadangan pilihan setelah divalidasi."""
        if not is_safe_folder_name(filename):
            raise ValueError(f"Nama berkas cadangan tidak valid: {filename!r}")
        backup_path = resolve_within(BACKUP_DIR, filename)
        if backup_path is None or not backup_path.exists():
            raise FileNotFoundError(f"Berkas cadangan tidak ditemukan: {filename}")
        raw = json.loads(backup_path.read_text(encoding="utf-8"))
        self.save(normalize_config(raw))

    def import_config(self, json_text: str) -> dict[str, Any]:
        """Membaca teks JSON mentah lalu menyelaraskannya menjadi format konfigurasi yang aman."""
        return normalize_config(json.loads(json_text))

    def export_config(self, config: dict[str, Any]) -> str:
        """Mengubah kamus konfigurasi menjadi teks JSON agar mudah diekspor."""
        return json.dumps(config, indent=2)

    def clone(self, config: dict[str, Any]) -> dict[str, Any]:
        """Membuat salinan mendalam (deep copy) dari konfigurasi."""
        return deepcopy(config)
