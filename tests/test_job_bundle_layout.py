from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest

from comfyui_runner.bundle_packaging import copy_required_models_for_workflow
from comfyui_runner.config import load_settings
from comfyui_runner.jobs import (
    cleanup_empty_dirs_under,
    copy_work_files_to_input,
    create_job_paths,
    ingest_uploads,
    init_job_dirs,
    resolve_job_models_dir,
)
from comfyui_runner.paths import WORKFLOW_01_TEXT2IMG, example_workflow_json


def test_resolve_job_models_dir_requires_models_subdir(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="models/ directory"):
        resolve_job_models_dir(tmp_path / "work")


def test_resolve_job_models_dir_returns_bundle_models_path(tmp_path: Path) -> None:
    models_dir = tmp_path / "work" / "models" / "checkpoints"
    models_dir.mkdir(parents=True)
    assert resolve_job_models_dir(tmp_path / "work") == (tmp_path / "work" / "models").resolve()


def test_copy_work_files_to_input_prefers_bundle_input_dir(tmp_path: Path) -> None:
    work_dir = tmp_path / "work"
    input_dir = tmp_path / "input"
    (work_dir / "input" / "nested").mkdir(parents=True)
    (work_dir / "input" / "nested" / "a.png").write_bytes(b"a")
    (work_dir / "root.png").write_bytes(b"root")
    (work_dir / "models" / "checkpoints").mkdir(parents=True)
    (work_dir / "models" / "checkpoints" / "model.safetensors").write_bytes(b"model")

    copy_work_files_to_input(work_dir, input_dir)

    assert (input_dir / "nested" / "a.png").is_file()
    assert not (input_dir / "root.png").exists()
    assert not (input_dir / "model.safetensors").exists()


def test_copy_work_files_to_input_skips_bundle_readme(tmp_path: Path) -> None:
    work_dir = tmp_path / "work"
    input_dir = tmp_path / "input"
    work_dir.mkdir()
    (work_dir / "README.txt").write_text("noise\n", encoding="utf-8")
    (work_dir / "README.text").write_text("noise\n", encoding="utf-8")
    (work_dir / "keep.png").write_bytes(b"x")

    copy_work_files_to_input(work_dir, input_dir)

    assert (input_dir / "keep.png").is_file()
    assert not (input_dir / "README.txt").exists()
    assert not (input_dir / "README.text").exists()


def test_copy_work_files_to_input_skips_readme_prefixed_txt(tmp_path: Path) -> None:
    work_dir = tmp_path / "work"
    input_dir = tmp_path / "input"
    work_dir.mkdir()
    (work_dir / "Readme (bundle).txt").write_text("x", encoding="utf-8")
    (work_dir / "asset.png").write_bytes(b"a")

    copy_work_files_to_input(work_dir, input_dir)

    assert (input_dir / "asset.png").is_file()
    assert not (input_dir / "Readme (bundle).txt").exists()


def test_cleanup_empty_dirs_under_nested(tmp_path: Path) -> None:
    out = tmp_path / "output"
    (out / "a" / "b").mkdir(parents=True)
    (out / "keep.txt").write_text("x", encoding="utf-8")
    cleanup_empty_dirs_under(out)
    assert (out / "keep.txt").is_file()
    assert not (out / "a").exists()


def test_copy_work_files_to_input_skips_readme_under_bundle_input_tree(tmp_path: Path) -> None:
    work_dir = tmp_path / "work"
    input_dir = tmp_path / "input"
    (work_dir / "input" / "sub").mkdir(parents=True)
    (work_dir / "input" / "sub" / "README.md").write_text("x", encoding="utf-8")
    (work_dir / "input" / "sub" / "a.png").write_bytes(b"a")

    copy_work_files_to_input(work_dir, input_dir)

    assert (input_dir / "sub" / "a.png").is_file()
    assert not (input_dir / "sub" / "README.md").exists()


def test_copy_work_files_to_input_top_level_skips_models_dir(tmp_path: Path) -> None:
    work_dir = tmp_path / "work"
    input_dir = tmp_path / "input"
    work_dir.mkdir()
    (work_dir / "asset.png").write_bytes(b"asset")
    (work_dir / "models" / "checkpoints").mkdir(parents=True)
    (work_dir / "models" / "checkpoints" / "model.safetensors").write_bytes(b"model")

    copy_work_files_to_input(work_dir, input_dir)

    assert (input_dir / "asset.png").is_file()
    assert not (input_dir / "model.safetensors").exists()


def test_load_settings_defaults_max_upload_to_20gb(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAX_UPLOAD_MB", raising=False)
    settings = load_settings()
    assert settings.max_upload_mb == 20 * 1024


def test_copy_required_models_for_workflow_stages_checkpoint(tmp_path: Path) -> None:
    source_models_dir = tmp_path / "source_models"
    checkpoint = source_models_dir / "checkpoints" / "v1-5-pruned-emaonly-fp16.safetensors"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_bytes(b"checkpoint-bytes")

    bundle_root = tmp_path / "bundle"
    copied = copy_required_models_for_workflow(
        example_workflow_json(WORKFLOW_01_TEXT2IMG),
        source_models_dir,
        bundle_root,
    )

    expected = bundle_root / "models" / "checkpoints" / "v1-5-pruned-emaonly-fp16.safetensors"
    assert expected in copied
    assert expected.is_file()


def test_copy_work_files_to_input_skips_uploaded_names(tmp_path: Path) -> None:
    workflow_dir = tmp_path / "workflow"
    input_dir = tmp_path / "input"
    workflow_dir.mkdir()
    (workflow_dir / "workflow.json").write_text("{}", encoding="utf-8")
    (workflow_dir / "bundle.workflow.zip").write_bytes(b"PK")
    (workflow_dir / "asset.png").write_bytes(b"asset")

    copy_work_files_to_input(
        workflow_dir,
        input_dir,
        skip_names=frozenset({"workflow.json", "bundle.workflow.zip"}),
    )

    assert (input_dir / "asset.png").is_file()
    assert not (input_dir / "workflow.json").exists()
    assert not (input_dir / "bundle.workflow.zip").exists()


def test_job_layout_snapshots_cli_inputs_under_workflow(tmp_path: Path) -> None:
    prompts_csv = tmp_path / "my-prompts.csv"
    prompts_csv.write_text("prompt\nhello\n", encoding="utf-8")
    workflow_json = tmp_path / "my-workflow.json"
    workflow_json.write_text(json.dumps({"nodes": []}), encoding="utf-8")
    zip_path = tmp_path / "my-bundle.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("models/checkpoints/model.safetensors", b"model")

    jobs_root = tmp_path / "jobs"
    job_paths = create_job_paths(
        jobs_root,
        workflow_json_name=workflow_json.name,
        workflow_zip_name=zip_path.name,
    )
    init_job_dirs(job_paths)

    ingest_uploads(
        workflow_json_path=workflow_json,
        workflow_zip_path=zip_path,
        job_paths=job_paths,
        max_upload_mb=500,
    )
    skip_names = frozenset({job_paths.workflow_uploaded.name, job_paths.zip_uploaded.name})
    copy_work_files_to_input(job_paths.workflow_dir, job_paths.input_dir, skip_names=skip_names)
    shutil.copy2(prompts_csv, job_paths.input_dir / "input.csv")
    shutil.copy2(prompts_csv, job_paths.workflow_dir / prompts_csv.name)

    assert job_paths.workflow_uploaded.is_file()
    assert job_paths.zip_uploaded.is_file()
    assert (job_paths.workflow_dir / prompts_csv.name).is_file()
    assert (job_paths.input_dir / "input.csv").is_file()
    assert (job_paths.workflow_dir / "models" / "checkpoints" / "model.safetensors").is_file()
    assert not (job_paths.root / "work").exists()
    assert not (job_paths.input_dir / workflow_json.name).exists()
    assert not (job_paths.input_dir / zip_path.name).exists()
