"""Utilities for resolving platform-specific user folders."""

from __future__ import annotations

import os
import platform
from pathlib import Path


def get_windows_downloads_path() -> str:
    """Read the Windows Downloads path from the registry when available.

    This handles cases where the user moved Downloads to another drive.
    Falls back to the standard home-based Downloads path.
    """
    try:
        import winreg  # Available only on Windows

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
        ) as key:
            return winreg.QueryValueEx(
                key,
                "{374DE290-123F-4565-9164-39C4925E467B}",
            )[0]
    except Exception:
        return str(Path.home() / "Downloads")


def get_default_download_path() -> str:
    """Return the current user's Downloads path for the running platform."""
    system = platform.system()
    if system == "Windows":
        return get_windows_downloads_path()
    return str(Path.home() / "Downloads")


def normalize_user_path(path_value: str) -> str:
    """Expand user variables and return a normalized string path."""
    return os.path.normpath(os.path.expandvars(os.path.expanduser(path_value.strip())))
