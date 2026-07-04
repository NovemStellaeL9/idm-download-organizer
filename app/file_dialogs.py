"""Optional native folder picker helpers.

The function returns None when tkinter is unavailable or when the dialog is cancelled.
"""

from __future__ import annotations


def pick_folder(initial_dir: str | None = None) -> str | None:
    """Open a native folder picker dialog and return the selected path."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception:
        return None

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    selected = filedialog.askdirectory(initialdir=initial_dir or "")
    root.destroy()
    return selected or None
