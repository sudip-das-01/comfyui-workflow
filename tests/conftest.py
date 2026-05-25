from __future__ import annotations

from pathlib import Path

import pytest

from comfyui_runner.paths import images_dir, repo_root

PROJECT_ROOT = repo_root()
IMAGES_DIR = images_dir()  # tests/fixtures/ingest_images/


def _require_fixture_png(name: str) -> Path:
    p = IMAGES_DIR / name
    if not p.is_file():
        pytest.skip(f"Missing {p} (under tests/fixtures/ingest_images/)")
    return p


@pytest.fixture
def screenshot_1210() -> Path:
    """First bundled RGB fixture (``fixtures/fixture_a.png``)."""
    return _require_fixture_png("fixture_a.png")


@pytest.fixture
def screenshot_1233() -> Path:
    """Second bundled RGB fixture (``fixtures/fixture_b.png``)."""
    return _require_fixture_png("fixture_b.png")


@pytest.fixture
def both_screenshots(screenshot_1210: Path, screenshot_1233: Path) -> tuple[Path, Path]:
    return (screenshot_1210, screenshot_1233)
