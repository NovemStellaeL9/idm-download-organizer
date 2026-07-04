"""Modul untuk memvalidasi dan memproses nilai konfigurasi aplikasi."""

from __future__ import annotations

import os
from pathlib import Path

from app.platform_paths import normalize_user_path

# Karakter yang dilarang oleh Windows untuk nama folder, pemisah folder, atau huruf drive.
_INVALID_FOLDER_CHARS = frozenset('<>:"/\\|?*')

# Nama perangkat cadangan Windows yang dilarang untuk dijadikan nama folder.
_WINDOWS_RESERVED = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{index}" for index in range(1, 10)}
    | {f"lpt{index}" for index in range(1, 10)}
)


def is_safe_folder_name(folder_name: str) -> bool:
    """Memeriksa apakah nama folder aman dan valid digunakan.

    Menghindari folder kosong, folder dengan nama '.' atau '..', folder absolut,
    karakter khusus, dan nama terlarang Windows.
    """
    name = folder_name.strip()
    if not name or name in {".", ".."}:
        return False
    if any(char in _INVALID_FOLDER_CHARS for char in name):
        return False
    if any(ord(char) < 32 for char in name):
        return False
    if os.path.isabs(name):
        return False
    if name[-1] in {".", " "}:
        return False
    if name.split(".", 1)[0].lower() in _WINDOWS_RESERVED:
        return False
    return True


def resolve_within(base: Path, component: str) -> Path | None:
    """Menggabungkan path dasar dengan subfolder dan memastikan hasilnya tetap berada di dalam path dasar."""
    base_resolved = base.resolve()
    candidate = (base_resolved / component).resolve()
    if candidate == base_resolved or base_resolved in candidate.parents:
        return candidate
    return None


def normalize_ext(ext: str) -> str:
    """Merapikan ekstensi berkas (menghapus titik dan mengubah ke huruf kecil)."""
    ext = ext.strip().lower()
    if ext.startswith("."):
        ext = ext[1:]
    return ext


def parse_extensions(value: str) -> list[str]:
    """Mengubah teks pemisah koma atau spasi menjadi daftar ekstensi unik yang terurut."""
    parts = [normalize_ext(item) for chunk in value.split(",") for item in chunk.split()]
    return sorted({part for part in parts if part})


def validate_config(config: dict) -> list[str]:
    """Memvalidasi isi konfigurasi dan mengembalikan daftar pesan kesalahan jika ada."""
    errors: list[str] = []
    download_path = normalize_user_path(str(config.get("download_path", "")))

    if not download_path:
        errors.append("Path folder unduhan wajib diisi.")
    elif not Path(download_path).exists():
        errors.append(f"Folder unduhan tidak ditemukan: {download_path}")

    categories = config.get("categories", [])
    if not categories:
        errors.append("Minimal harus ada satu kategori folder.")

    seen_names: set[str] = set()
    ext_map: dict[str, str] = {}

    for index, category in enumerate(categories, start=1):
        name = str(category.get("name", "")).strip()
        folder_name = str(category.get("folder_name", "")).strip()

        if not name:
            errors.append(f"Kategori #{index}: Nama wajib diisi.")
        elif name.lower() in seen_names:
            errors.append(f"Nama kategori duplikat: {name}")
        else:
            seen_names.add(name.lower())

        if not folder_name:
            errors.append(f"Kategori '{name or index}': Nama folder tujuan wajib diisi.")

        if folder_name and not is_safe_folder_name(folder_name):
            errors.append(
                f"Kategori '{name or index}': Nama folder '{folder_name}' tidak aman. "
                "Gunakan nama folder biasa tanpa garis miring, titik-titik (..), atau nama sistem."
            )

        try:
            int(category.get("priority", 999))
        except Exception:
            errors.append(f"Kategori '{name or index}': Nilai prioritas harus berupa angka.")

        extensions = category.get("extensions", [])
        if not isinstance(extensions, list):
            errors.append(f"Kategori '{name or index}': Daftar ekstensi berkas tidak valid.")
            continue

        for ext in extensions:
            normalized_ext = normalize_ext(str(ext))
            if not normalized_ext:
                continue
            if normalized_ext in ext_map:
                errors.append(
                    f"Ekstensi berkas '.{normalized_ext}' duplikat di kategori '{name}' dan '{ext_map[normalized_ext]}'."
                )
            else:
                ext_map[normalized_ext] = name

    return errors
