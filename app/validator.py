"""Validation and parsing helpers for config values."""

from __future__ import annotations

import os
from pathlib import Path

from app.platform_paths import normalize_user_path

# Characters Windows forbids in a path component, plus the separators that would
# let a name span directories. ":" also blocks drive-letter smuggling ("C:evil").
_INVALID_FOLDER_CHARS = frozenset('<>:"/\\|?*')

# Reserved device names on Windows. A folder named "CON" (or "con.txt") aliases a
# device and cannot be safely created.
_WINDOWS_RESERVED = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{index}" for index in range(1, 10)}
    | {f"lpt{index}" for index in range(1, 10)}
)


def is_safe_folder_name(folder_name: str) -> bool:
    """Return True only when ``folder_name`` is a single, safe path component.

    Category folder names become real directories inside the managed base. A
    hostile or careless value must never escape that base or hit a reserved
    device. This rejects path separators, parent/current refs (``..``/``.``),
    absolute paths, drive letters, UNC prefixes, control characters, reserved
    Windows device names, and trailing dot/space (which Windows silently trims,
    letting one name alias another).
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
    """Resolve ``base/component`` and return it only if it stays inside ``base``.

    Defense in depth behind :func:`is_safe_folder_name`: even if a bad component
    slips through, the resolved absolute path is confirmed to be the base itself
    or a descendant of it. Returns ``None`` when the target escapes the base.
    """
    base_resolved = base.resolve()
    candidate = (base_resolved / component).resolve()
    if candidate == base_resolved or base_resolved in candidate.parents:
        return candidate
    return None


def normalize_ext(ext: str) -> str:
    """Normalize a file extension for comparison and storage."""
    ext = ext.strip().lower()
    if ext.startswith("."):
        ext = ext[1:]
    return ext


def parse_extensions(value: str) -> list[str]:
    """Split comma or space separated extensions into a unique sorted list."""
    parts = [normalize_ext(item) for chunk in value.split(",") for item in chunk.split()]
    return sorted({part for part in parts if part})


def validate_config(config: dict) -> list[str]:
    """Validate the user config and return a list of readable errors."""
    errors: list[str] = []
    download_path = normalize_user_path(str(config.get("download_path", "")))

    if not download_path:
        errors.append("Download path is required.")
    elif not Path(download_path).exists():
        errors.append(f"Download path does not exist: {download_path}")

    categories = config.get("categories", [])
    if not categories:
        errors.append("At least one category is required.")

    seen_names: set[str] = set()
    ext_map: dict[str, str] = {}

    for index, category in enumerate(categories, start=1):
        name = str(category.get("name", "")).strip()
        folder_name = str(category.get("folder_name", "")).strip()

        if not name:
            errors.append(f"Category #{index}: name is required.")
        elif name.lower() in seen_names:
            errors.append(f"Duplicate category name: {name}")
        else:
            seen_names.add(name.lower())

        if not folder_name:
            errors.append(f"Category '{name or index}': folder_name is required.")

        if folder_name and not is_safe_folder_name(folder_name):
            errors.append(
                f"Category '{name or index}': unsafe folder name '{folder_name}'. "
                "It must be a single folder without slashes, '..', drive letters, "
                "or reserved names."
            )

        try:
            int(category.get("priority", 999))
        except Exception:
            errors.append(f"Category '{name or index}': priority must be a number.")

        extensions = category.get("extensions", [])
        if not isinstance(extensions, list):
            errors.append(f"Category '{name or index}': extensions must be a list.")
            continue

        for ext in extensions:
            normalized_ext = normalize_ext(str(ext))
            if not normalized_ext:
                continue
            if normalized_ext in ext_map:
                errors.append(
                    f"Duplicate extension '{normalized_ext}' in '{name}' and '{ext_map[normalized_ext]}'."
                )
            else:
                ext_map[normalized_ext] = name

    return errors
