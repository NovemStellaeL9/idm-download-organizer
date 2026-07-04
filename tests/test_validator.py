from pathlib import Path

import pytest

from app.validator import (
    is_safe_folder_name,
    normalize_ext,
    parse_extensions,
    resolve_within,
    validate_config,
)


@pytest.mark.parametrize(
    "name",
    ["Documents", "My Files", "photos_2024", "a.b.c"],
)
def test_safe_folder_names_accepted(name):
    assert is_safe_folder_name(name) is True


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        "..",
        ".",
        "../evil",
        "foo/bar",
        "foo\\bar",
        "C:\\Windows",
        "/etc",
        "CON",
        "con.txt",
        "LPT1",
        "name.",
        "bad<name>",
        "pipe|name",
        "q?mark",
    ],
)
def test_unsafe_folder_names_rejected(name):
    assert is_safe_folder_name(name) is False


def test_resolve_within_contains(tmp_path):
    assert resolve_within(tmp_path, "Documents") == (tmp_path / "Documents").resolve()


def test_resolve_within_escape_returns_none(tmp_path):
    # A traversal component must never resolve to a path outside the base.
    assert resolve_within(tmp_path, "../outside") is None


def test_normalize_and_parse_extensions():
    assert normalize_ext(".PDF") == "pdf"
    assert parse_extensions("PDF, .docx  jpg,,") == ["docx", "jpg", "pdf"]


def test_validate_config_flags_unsafe_folder(tmp_path):
    config = {
        "download_path": str(tmp_path),
        "categories": [
            {"name": "Bad", "folder_name": "..", "priority": 1, "extensions": ["pdf"]},
        ],
    }
    errors = validate_config(config)
    assert any("unsafe folder name" in error for error in errors)


def test_validate_config_flags_duplicate_extension(tmp_path):
    config = {
        "download_path": str(tmp_path),
        "categories": [
            {"name": "A", "folder_name": "A", "priority": 1, "extensions": ["pdf"]},
            {"name": "B", "folder_name": "B", "priority": 2, "extensions": ["pdf"]},
        ],
    }
    errors = validate_config(config)
    assert any("Duplicate extension" in error for error in errors)


def test_validate_config_missing_path(tmp_path):
    missing = Path(tmp_path) / "does-not-exist"
    config = {"download_path": str(missing), "categories": [{"name": "A", "folder_name": "A"}]}
    errors = validate_config(config)
    assert any("does not exist" in error for error in errors)
