"""Tests for config loading, fail-closed behavior, and normalization."""

import json

from app.config_manager import ConfigManager, build_default_config, normalize_config
from app.defaults import CONFIG_VERSION


def test_default_config_passes_its_own_validator():
    from app.validator import validate_config

    config = build_default_config()
    config["download_path"] = "."  # exists
    errors = validate_config(config)
    # The shipped default must be internally consistent (no duplicate extensions).
    assert errors == [], errors


def test_build_default_has_version():
    assert build_default_config()["version"] == CONFIG_VERSION


def test_normalize_repairs_non_dict():
    config = normalize_config("not a dict")
    assert config["version"] == CONFIG_VERSION
    assert config["categories"]


def test_normalize_drops_unsafe_category():
    raw = {
        "categories": [
            {"name": "Good", "folder_name": "Good", "extensions": ["pdf"]},
            {"name": "Bad", "folder_name": "../escape", "extensions": ["zip"]},
        ]
    }
    config = normalize_config(raw)
    folder_names = {category["folder_name"] for category in config["categories"]}
    assert "Good" in folder_names
    assert "../escape" not in folder_names


def test_normalize_rejects_absolute_log_file():
    config = normalize_config({"log_file": "/etc/passwd"})
    assert config["log_file"] == "logs/organizer.log"


def test_load_fails_closed_on_corrupt_json(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text("{ this is not valid json", encoding="utf-8")
    manager = ConfigManager(config_path)

    config = manager.load()

    # Falls back to a valid default instead of raising.
    assert config["categories"]
    assert config["version"] == CONFIG_VERSION
    # The corrupt file was quarantined, not left in place as the active config.
    assert list(tmp_path.glob("config_corrupt_*.json"))


def test_restore_backup_rejects_traversal_name(tmp_path):
    manager = ConfigManager(tmp_path / "config.json")
    try:
        manager.restore_backup("../../etc/passwd")
    except (ValueError, FileNotFoundError):
        pass
    else:  # pragma: no cover
        raise AssertionError("traversal backup name should be rejected")


def test_import_config_normalizes(tmp_path):
    manager = ConfigManager(tmp_path / "config.json")
    imported = manager.import_config(json.dumps({"idm_mode": False}))
    assert imported["version"] == CONFIG_VERSION
    assert imported["idm_mode"] is False
