"""Preset management helpers for saving and loading rule sets."""

from __future__ import annotations

import json
from pathlib import Path

from app.config_manager import build_default_config, normalize_config
from app.validator import is_safe_folder_name, resolve_within

PRESET_DIR = Path(__file__).resolve().parents[1] / "data" / "presets"


def _preset_path(name: str) -> Path:
    """Resolve a preset file path, rejecting unsafe or escaping names."""
    clean = name.strip()
    if not is_safe_folder_name(clean):
        raise ValueError(f"Invalid preset name: {name!r}")
    path = resolve_within(PRESET_DIR, f"{clean}.json")
    if path is None:
        raise ValueError(f"Invalid preset name: {name!r}")
    return path


def idm_preset(download_path: str) -> dict:
    """Return the default IDM-friendly preset using the given download path."""
    preset = build_default_config()
    preset["download_path"] = download_path
    return preset


def list_presets() -> list[str]:
    """List user-saved preset names without the .json extension."""
    PRESET_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(path.stem for path in PRESET_DIR.glob("*.json"))


def save_preset(name: str, config: dict) -> Path:
    """Save a preset file into data/presets."""
    PRESET_DIR.mkdir(parents=True, exist_ok=True)
    path = _preset_path(name)
    path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return path


def load_preset(name: str) -> dict:
    """Load a preset by name, normalized to the current safe schema."""
    path = _preset_path(name)
    return normalize_config(json.loads(path.read_text(encoding="utf-8")))


def delete_preset(name: str) -> None:
    """Delete a preset by name if it exists."""
    path = _preset_path(name)
    if path.exists():
        path.unlink()
