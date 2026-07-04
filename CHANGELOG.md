# Changelog

All notable changes to this project are documented here. This project adheres to
[Semantic Versioning](https://semver.org/) and
[Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

## [0.4.0] - 2026-07-04

### Security
- Bind the NiceGUI server to `127.0.0.1` only so the file-managing UI is not reachable from the LAN.
- Reject unsafe category folder names (`..`, path separators, absolute paths, drive letters, reserved Windows device names) in the validator, and confine every move to the managed base directory with a resolve-and-contain guard.
- Never follow symlinks when organizing; re-check the source at move time to close a TOCTOU window.
- Validate and normalize `config.json` on load; a corrupt or malicious file is quarantined and replaced with safe defaults instead of crashing or being trusted.
- Validate backup snapshots and imported/preset JSON before applying them.
- Constrain the configured log path so a config value cannot redirect logs to an arbitrary or system location.
- Pin runtime dependencies in `requirements.txt`, move build tooling to `requirements-dev.txt`, and add `pip-audit` to CI.

### Added
- Config schema `version` field with forward-migrating normalization.
- `.opdownload` (Opera) added to the in-progress-download skip list.
- Expanded pytest suite: traversal, no-extension, hidden/dotfiles, collisions, symlinks, case-insensitive extensions, and config fail-closed behavior.
- GitHub Actions CI (ruff + black + pytest on Python 3.10–3.12, plus a `pip-audit` job).
- `pyproject.toml` with ruff, black, and pytest configuration.

### Changed
- Categorization now uses a precomputed `O(1)` extension → category lookup that respects priority.
- Watcher events are handled on debounced worker threads and no longer block the observer or the UI; the move lock is scoped to just the critical rename.
- Run Once and legacy cleanup run off the UI event loop so the interface stays responsive.
- Moves use `os.replace` (atomic on the same filesystem) with a `shutil.move` cross-device fallback.
- `run_once` snapshots the directory listing before moving to avoid iterating a mutating directory.

### Fixed
- Removed duplicate default extensions (`ts` in General/Video, `ogg` in Music/Video) so the shipped default config passes its own validator.
- Added a `pkgutil.find_loader` compat shim in `ui/dashboard.py` so the app no longer crashes on startup under Python 3.12+, where NiceGUI's `vbuild` dependency calls the now-removed function at import time.
