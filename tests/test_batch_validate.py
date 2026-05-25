from __future__ import annotations

from pathlib import Path

import pytest

from comfyui_runner.batch_validate import validate_batch_inputs
from comfyui_runner.paths import WORKFLOW_01_TEXT2IMG, example_workflow_json


def test_validate_rejects_non_zip(tmp_path: Path) -> None:
    fake = tmp_path / "not.zip"
    fake.write_text("hello", encoding="utf-8")
    csv = tmp_path / "a.csv"
    csv.write_text("prompt\nx\n", encoding="utf-8")
    wf = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    with pytest.raises(ValueError, match="zip"):
        validate_batch_inputs(csv, wf, fake)


def test_validate_accepts_sample_workflow_and_zip(tmp_path: Path) -> None:
    csv = tmp_path / "a.csv"
    csv.write_text("prompt\nx\n", encoding="utf-8")
    wf = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    z = tmp_path / "b.zip"
    z.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    # Empty zip still passes is_zipfile; API check loads JSON from workflow path not zip
    validate_batch_inputs(csv, wf, z, validate_workflow_api=True)
