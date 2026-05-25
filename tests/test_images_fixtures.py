from __future__ import annotations

from pathlib import Path

from tests.conftest import IMAGES_DIR


def test_both_screenshot_files_exist_and_non_empty(
    screenshot_1210: Path,
    screenshot_1233: Path,
) -> None:
    assert screenshot_1210.is_file()
    assert screenshot_1233.is_file()
    assert screenshot_1210.name == "fixture_a.png"
    assert screenshot_1233.name == "fixture_b.png"
    assert screenshot_1210.resolve().parent == IMAGES_DIR.resolve()
    assert screenshot_1233.resolve().parent == IMAGES_DIR.resolve()
    assert screenshot_1210.stat().st_size > 1_000
    assert screenshot_1233.stat().st_size > 1_000
    assert screenshot_1210 != screenshot_1233
