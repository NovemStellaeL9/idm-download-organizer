# Download Organizer UI

A local desktop app to automatically organize your Downloads folder into configurable categories — with IDM-friendly workflow, watcher mode, presets, and backup support.

Built with [NiceGUI](https://nicegui.io/) and Python.

---

## Features

- **Configurable categories** — define file types and destination folders per category
- **Priority-based sorting** — control which category wins when a file matches multiple rules
- **Run Once mode** — organize your Downloads folder on demand
- **Watcher mode** — monitor your Downloads folder and organize files as they arrive
- **IDM-friendly workflow** — designed to work smoothly alongside Internet Download Manager
- **Preset manager** — save, load, and switch between category configurations
- **Backup & restore** — snapshot your config before making changes
- **Legacy folder cleanup** — remove old empty category folders
- **Theme toggle** — light and dark mode
- **Cross-platform** — Windows and macOS/Linux support
- **Native folder picker** — browse for your Downloads folder directly in the UI

---

## Installation

Requires Python 3.10+. Both launchers create a virtual environment, install dependencies, and start the app automatically — nothing to configure by hand.

### Windows

Double-click `scripts\run_windows.bat` (or run it from a terminal).

### macOS / Linux

```bash
chmod +x scripts/run_mac.sh   # first time only
./scripts/run_mac.sh
```

### Manual setup (any OS)

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m ui.dashboard
```

Either way, the app serves its UI at `http://127.0.0.1:8080` — loopback only, never exposed to your network.

### Run at startup (Windows)

```bat
scripts\enable_startup_windows.bat    :: register
scripts\disable_startup_windows.bat   :: unregister
```

### Development

```bash
pip install -r requirements-dev.txt
pytest            # run the test suite
ruff check .      # lint
black --check .   # formatting
pip-audit -r requirements.txt   # dependency vulnerability audit
```

---

## Usage

1. Open the app
2. Set your **Downloads folder** path in Settings
3. Configure categories and their file extensions
4. Click **Run Once** to organize immediately, or enable **Watcher** to organize automatically

---

## Build EXE (Windows)

To package the app as a standalone `.exe`:

```bash
scripts/build_exe_windows.bat
```

The build installs the development dependencies (which include PyInstaller) from `requirements-dev.txt`.
To install them manually:

```bash
pip install -r requirements-dev.txt
```

---

## Project Structure

```
download-organizer-ui/
├── app/                    # Core logic
│   ├── config_manager.py   # Load/save config
│   ├── organizer.py        # File categorization and moving
│   ├── presets.py          # Preset save/load
│   ├── platform_paths.py   # Cross-platform Downloads path detection
│   ├── file_dialogs.py     # Native folder picker helper
│   ├── validator.py        # Config validation
│   ├── utils.py
│   └── defaults.py
├── ui/
│   └── dashboard.py        # NiceGUI app and all UI pages
├── data/
│   ├── config.json         # User configuration (categories, settings)
│   ├── backups/            # Config backups (git-ignored)
│   └── presets/            # Saved presets (git-ignored)
├── logs/                   # App logs (git-ignored)
├── scripts/
│   ├── run_windows.bat     # Windows launcher with auto-venv
│   ├── run_mac.sh          # macOS launcher
│   ├── build_exe_windows.bat
│   ├── enable_startup_windows.bat
│   └── disable_startup_windows.bat
├── tests/                 # pytest suite (organizer, validator, config)
├── .github/workflows/     # CI: lint + test + pip-audit
├── pyproject.toml         # ruff / black / pytest config
├── requirements.txt       # runtime dependencies (pinned)
├── requirements-dev.txt   # dev / build / test dependencies
├── CHANGELOG.md
└── LICENSE
```

---

## Development Roadmap

### Near-term
- [ ] Duplicate extension auto-resolve — warn when the same extension appears in multiple categories
- [x] Config schema versioning — safe migration when config format changes
- [x] Improve watcher stability for large or slow downloads (debounced, non-blocking)

### UI
- [ ] Drag-and-drop category priority reordering
- [ ] Extension conflict helper in the category editor
- [ ] Better table filtering and search

### Packaging
- [ ] System tray app 
- [ ] Windows installer (NSIS or similar)
- [ ] Pre-built EXE release on GitHub Releases
- [ ] Startup integration improvements

### Testing
- [x] Expand test coverage for organizer logic
- [x] Add edge case tests (no-extension, hidden files, duplicate filenames, traversal, symlinks)

---

## Security

This app moves, renames, and deletes real files and runs a local web server, so it treats every path, filename, and config value as untrusted input:

- **Localhost only** — the UI binds to `127.0.0.1`, never `0.0.0.0`, so it cannot be reached from your network.
- **Path-traversal safe** — category folder names are sanitized (no `..`, slashes, drive letters, or reserved names) and every move is confined to the managed Downloads folder.
- **Symlink & TOCTOU aware** — symlinks are never followed, and the source is re-checked immediately before each move.
- **Config is validated** — a corrupt or malicious `config.json` is quarantined and replaced with safe defaults rather than crashing or being trusted.
- **No silent overwrites** — filename collisions are resolved deterministically by appending ` (1)`, ` (2)`, ...
- **Pinned dependencies** — `requirements.txt` is version-pinned and audited with `pip-audit` in CI.

---

## License

This software is free to use, copy, modify, and distribute for personal and non-commercial purposes.
Selling this software or including it in a paid product is not permitted without written permission.
See [LICENSE](LICENSE) for full terms.
