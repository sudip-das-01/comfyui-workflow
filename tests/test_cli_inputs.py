from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from comfyui_runner.cli_inputs import build_cli_override_zip, parse_input_file_args


def test_parse_input_file_args_parses_expected_name_mapping(tmp_path: Path) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"image")

    parsed = parse_input_file_args([f"Wall 0.jpg={source}"])

    assert parsed == {"Wall 0.jpg": source.resolve()}


@pytest.mark.parametrize("raw", ["Wall 0.jpg", "input/Wall 0.jpg=/tmp/x.png", "=foo.png"])
def test_parse_input_file_args_rejects_invalid_mapping(raw: str) -> None:
    with pytest.raises(ValueError):
        parse_input_file_args([raw])


def test_build_cli_override_zip_places_files_under_input_dir(tmp_path: Path) -> None:
    base_zip = tmp_path / "base.workflow.zip"
    new_input = tmp_path / "fresh.jpg"
    new_input.write_bytes(b"fresh")

    with zipfile.ZipFile(base_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("models/checkpoints/model.safetensors", b"model")
        zf.writestr("Wall 0.jpg", b"old-root")
        zf.writestr("input/Wall 0.jpg", b"old-input")

    out_zip = build_cli_override_zip(
        base_zip,
        {"Wall 0.jpg": new_input},
        out_dir=tmp_path / "out_zips",
    )

    with zipfile.ZipFile(out_zip, "r") as zf:
        members = set(zf.namelist())
        assert "models/checkpoints/model.safetensors" in members
        assert "input/Wall 0.jpg" in members
        assert "Wall 0.jpg" not in members
        assert zf.read("input/Wall 0.jpg") == b"fresh"
