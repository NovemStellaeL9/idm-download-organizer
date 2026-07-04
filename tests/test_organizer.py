"""Behavioral tests for the Organizer move logic, all against tmp_path."""

import os
import sys
import time

import pytest

from app.config_manager import build_default_config
from app.organizer import Organizer


def make_organizer(tmp_path, monkeypatch, **overrides):
    config = build_default_config()
    config["download_path"] = str(tmp_path)
    config.update(overrides)
    org = Organizer(config)
    # Skip the multi-second stability wait in tests.
    monkeypatch.setattr(org, "file_is_stable", lambda path: True)
    return org


def test_run_once_sorts_by_category(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    (tmp_path / "report.pdf").write_text("x")
    (tmp_path / "song.mp3").write_text("x")

    org.run_once()

    assert (tmp_path / "Documents" / "report.pdf").exists()
    assert (tmp_path / "Music" / "song.mp3").exists()


def test_no_extension_falls_back_to_general(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    (tmp_path / "README").write_text("x")

    org.run_once()

    assert (tmp_path / "General" / "README").exists()


def test_case_insensitive_extension(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    (tmp_path / "PHOTO.JPG").write_text("x")

    org.run_once()

    assert (tmp_path / "Photos" / "PHOTO.JPG").exists()


def test_collision_gets_numeric_suffix(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    docs = tmp_path / "Documents"
    docs.mkdir()
    (docs / "report.pdf").write_text("existing")
    (tmp_path / "report.pdf").write_text("new")

    org.run_once()

    assert (docs / "report.pdf").exists()
    assert (docs / "report (1).pdf").exists()


def test_temp_downloads_are_skipped(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    partial = tmp_path / "movie.mp4.part"
    partial.write_text("x")
    crdownload = tmp_path / "big.iso.crdownload"
    crdownload.write_text("x")

    org.run_once()

    assert partial.exists()  # left in place, not moved
    assert crdownload.exists()


def test_hidden_dotfile_is_categorized_not_treated_as_extension(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    # ".gitignore" has no real extension -> General fallback, and must not crash.
    (tmp_path / ".gitignore").write_text("x")

    org.run_once()

    assert (tmp_path / "General" / ".gitignore").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="symlink creation needs privileges on Windows")
def test_symlink_is_not_followed(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    outside = tmp_path.parent / "secret.pdf"
    outside.write_text("secret")
    link = tmp_path / "link.pdf"
    link.symlink_to(outside)

    result = org.move_file(link)

    assert "symlink" in result.lower()
    assert link.is_symlink()  # untouched
    assert not (tmp_path / "Documents" / "link.pdf").exists()


def test_traversal_folder_name_cannot_escape_base(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    # Inject a malicious category that tries to escape via "..".
    org.categories.insert(
        0,
        {
            "name": "Evil",
            "folder_name": "..",
            "enabled": True,
            "priority": 0,
            "extensions": ["pdf"],
        },
    )
    org._ext_map = org._build_ext_map()
    (tmp_path / "doc.pdf").write_text("x")

    result = org.move_file(tmp_path / "doc.pdf")

    assert "unsafe" in result.lower()
    # The file must not have been moved to the parent directory.
    assert not (tmp_path.parent / "doc.pdf").exists()
    assert (tmp_path / "doc.pdf").exists()


def test_files_already_in_category_folder_are_skipped_in_idm_mode(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch, idm_mode=True)
    docs = tmp_path / "Documents"
    docs.mkdir()
    nested = docs / "already.pdf"
    nested.write_text("x")

    assert org.should_skip(nested) is True


def test_ext_map_respects_priority(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    # "pdf" belongs to Documents (priority 20) and nothing higher.
    assert org.detect_category("a.pdf")["name"] == "Documents"
    assert org.detect_category("a.zip")["name"] == "Compressed"


def test_file_is_stable_returns_instantly_for_old_file(tmp_path):
    """A file untouched for a while is not an in-progress download; no need
    to pay the multi-second poll-and-wait cost for it (the Run Once speed
    fix)."""
    config = build_default_config()
    config["download_path"] = str(tmp_path)
    org = Organizer(config)

    old_file = tmp_path / "old.pdf"
    old_file.write_text("x")
    long_ago = time.time() - 60
    os.utime(old_file, (long_ago, long_ago))

    started = time.monotonic()
    assert org.file_is_stable(old_file, quiet_period=3.0) is True
    elapsed = time.monotonic() - started

    assert elapsed < 1.0  # must not fall into the sleep-based poll loop


def test_file_is_stable_still_polls_recently_modified_file(tmp_path):
    """A file modified moments ago could be an active IDM/browser download,
    so the fast path must not apply and the poll loop should still run."""
    config = build_default_config()
    config["download_path"] = str(tmp_path)
    org = Organizer(config)

    fresh_file = tmp_path / "fresh.pdf"
    fresh_file.write_text("x")

    # Tiny checks/interval keep the test fast while still exercising the loop.
    assert org.file_is_stable(fresh_file, checks=1, interval=0.01, quiet_period=0.0) is True


def test_run_once_reports_progress_per_file(tmp_path, monkeypatch):
    org = make_organizer(tmp_path, monkeypatch)
    (tmp_path / "a.pdf").write_text("x")
    (tmp_path / "b.mp3").write_text("x")

    updates: list[tuple[str, int, int]] = []
    org.run_once(on_progress=lambda message, index, total: updates.append((message, index, total)))

    # create_folders() pre-creates every category directory before the listing
    # is snapshotted, so those (skipped, since they're directories) show up in
    # the callback too -- only assert on the two real files we're tracking.
    moved = [(message, index, total) for message, index, total in updates if "Moved" in message]
    assert len(moved) == 2
    assert {message for message, _, _ in moved} == {
        "Moved: a.pdf -> Documents",
        "Moved: b.mp3 -> Music",
    }
    # Every callback invocation reports a consistent total and a strictly
    # increasing 1-based index matching the number of entries processed.
    assert [index for _, index, _ in updates] == list(range(1, len(updates) + 1))
    assert all(total == len(updates) for _, _, total in updates)
