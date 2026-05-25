from __future__ import annotations

import csv
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import comfyui_runner.workflow_job as workflow_job_mod
from comfyui_runner.paths import WORKFLOW_01_TEXT2IMG, example_workflow_json
from comfyui_runner.workflow_job import run_job


def test_job_csv_requires_prompt_column(tmp_path: Path) -> None:
    inp = tmp_path / "in.csv"
    inp.write_text("foo\nbar\n", encoding="utf-8")
    wf_json = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    wf_zip = tmp_path / "bundle.zip"
    wf_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    with pytest.raises(ValueError, match="prompt"):
        run_job(inp, wf_json, wf_zip, progress_stream=None)


def test_job_writes_output_csv_in_job_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wf_json = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    wf_zip = tmp_path / "dummy.zip"
    wf_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)

    job_root = tmp_path / "jobdir"
    (job_root / "output").mkdir(parents=True)
    (job_root / "output" / "img_01.png").write_bytes(b"x")
    (job_root / "output" / "img_02.png").write_bytes(b"y")

    class FakeRunner:
        def __init__(self, _settings: object) -> None:
            pass

        def run_job_sync(
            self: object,
            wj: Path,
            wz: Path,
            rows_to_run: list[tuple[int, str, str | None]],
            *,
            prompts_csv_path: Path | None = None,
            input_files: dict[str, Path] | None = None,
            row_input_overrides: dict[int, dict[str, object]] | None = None,
        ) -> tuple[str, dict[int, str], str | None]:
            assert len(rows_to_run) == 2
            return "job-a", {}, None

        def get_job_status(self: object, job_id: str) -> dict:
            return {"status": "success", "metadata": {"job_root": str(job_root)}, "outputs": []}

    monkeypatch.setattr(workflow_job_mod, "JobRunner", FakeRunner)
    monkeypatch.setattr(workflow_job_mod, "load_settings", lambda: MagicMock(workspace_root=tmp_path))
    monkeypatch.setattr(workflow_job_mod, "validate_batch_inputs", lambda *a, **k: [])

    inp = tmp_path / "in.csv"
    inp.write_text("prompt,note\nrow one prompt,first\nrow two prompt,second\n", encoding="utf-8")

    summary = run_job(inp, wf_json, wf_zip, progress_stream=None)

    assert summary["job_id"] == "job-a"
    assert summary["status"] == "success"
    assert summary["job_error"] is None
    out_csv = job_root / "output" / "output.csv"
    assert summary["output_csv"] == str(out_csv.resolve())
    assert out_csv.is_file()
    with out_csv.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["output"] == "img_01.png"
    assert rows[0]["error"] == ""
    assert rows[1]["output"] == "img_02.png"


def test_job_skips_empty_prompt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wf_json = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    wf_zip = tmp_path / "dummy.zip"
    wf_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)

    job_root = tmp_path / "jobdir"
    (job_root / "output").mkdir(parents=True)
    (job_root / "output" / "img_02.png").write_bytes(b"z")

    class FakeRunner:
        def __init__(self, _settings: object) -> None:
            pass

        def run_job_sync(self, *a: object, **k: object) -> tuple[str, dict[int, str], str | None]:
            return "job-b", {}, None

        def get_job_status(self, job_id: str) -> dict:
            return {"status": "success", "metadata": {"job_root": str(job_root)}, "outputs": []}

    monkeypatch.setattr(workflow_job_mod, "JobRunner", FakeRunner)
    monkeypatch.setattr(workflow_job_mod, "load_settings", lambda: MagicMock(workspace_root=tmp_path))
    monkeypatch.setattr(workflow_job_mod, "validate_batch_inputs", lambda *a, **k: [])

    inp = tmp_path / "in.csv"
    inp.write_text("prompt,note\n,skipped\nhello,ok\n", encoding="utf-8")
    summary = run_job(inp, wf_json, wf_zip, progress_stream=None)
    assert summary["failures"] == 1
    assert summary["successes"] == 1
    out_csv = job_root / "output" / "output.csv"
    with out_csv.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert "empty prompt" in rows[0]["error"]
    assert rows[1]["output"] == "img_02.png"


def test_accepts_prompts_column_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wf_json = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    wf_zip = tmp_path / "dummy.zip"
    wf_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    job_root = tmp_path / "jobdir"
    (job_root / "output").mkdir(parents=True)
    (job_root / "output" / "img_01.png").write_bytes(b"x")

    class FakeRunner:
        def __init__(self, _s: object) -> None:
            pass

        def run_job_sync(self, *a: object, **k: object) -> tuple[str, dict[int, str], str | None]:
            return "j", {}, None

        def get_job_status(self, *_a: object) -> dict:
            return {"metadata": {"job_root": str(job_root)}}

    monkeypatch.setattr(workflow_job_mod, "JobRunner", FakeRunner)
    monkeypatch.setattr(workflow_job_mod, "load_settings", lambda: MagicMock(workspace_root=tmp_path))
    monkeypatch.setattr(workflow_job_mod, "validate_batch_inputs", lambda *a, **k: [])
    inp = tmp_path / "in.csv"
    inp.write_text("prompts\nhello\n", encoding="utf-8")
    summary = run_job(inp, wf_json, wf_zip, progress_stream=None)
    assert summary["successes"] == 1


def test_no_runs_when_all_prompts_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wf_json = example_workflow_json(WORKFLOW_01_TEXT2IMG)
    wf_zip = tmp_path / "dummy.zip"
    wf_zip.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    monkeypatch.setattr(workflow_job_mod, "load_settings", lambda: MagicMock(workspace_root=tmp_path))
    monkeypatch.setattr(workflow_job_mod, "validate_batch_inputs", lambda *a, **k: [])
    inp = tmp_path / "in.csv"
    inp.write_text("prompt\n\n\n", encoding="utf-8")
    summary = run_job(inp, wf_json, wf_zip, progress_stream=None)
    assert summary["status"] == "no_runs"
    assert summary["job_id"] is None
