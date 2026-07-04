from app.config_manager import build_default_config
from app.organizer import Organizer


def test_detect_documents():
    config = build_default_config()
    config["download_path"] = "."
    organizer = Organizer(config)
    category = organizer.detect_category("report.pdf")
    assert category["folder_name"] == "Documents"


def test_detect_subtitles():
    config = build_default_config()
    config["download_path"] = "."
    organizer = Organizer(config)
    category = organizer.detect_category("movie.srt")
    assert category["folder_name"] == "Subtitles"


def test_detect_fallback_general():
    config = build_default_config()
    config["download_path"] = "."
    organizer = Organizer(config)
    category = organizer.detect_category("unknown.customext")
    assert category["folder_name"] == "General"
