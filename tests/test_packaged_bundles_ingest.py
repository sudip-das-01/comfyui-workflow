from __future__ import annotations

import json
import os
import zipfile
from pathlib import Path

import pytest

from comfyui_runner.config import default_comfy_models_dir
from comfyui_runner.jobs import (
    copy_work_files_to_input,
    create_job_paths,
    ingest_uploads,
    init_job_dirs,
)

BUNDLE_DIR = Path(os.environ.get("PACKAGED_BUNDLES_DIR", "")).expanduser()

BUNDLES = [
    ("workflow_01_text2img.json", "workflow_01_text2img.workflow.zip"),
    ("workflow_02_text2audio.json", "workflow_02_text2audio.workflow.zip"),
    ("workflow_03_imagestyling.json", "workflow_03_imagestyling.workflow.zip"),
]


@pytest.mark.skipif(
    not BUNDLE_DIR.is_dir(),
    reason="Set PACKAGED_BUNDLES_DIR to a directory with built bundles to run this test",
)
@pytest.mark.parametrize("json_name,zip_name", BUNDLES)
def test_packaged_bundle_ingest_unzips(tmp_path: Path, json_name: str, zip_name: str) -> None:
    wf_path = BUNDLE_DIR / json_name
    zip_path = BUNDLE_DIR / zip_name
    if not wf_path.is_file() or not zip_path.is_file():
        pytest.skip(f"missing {wf_path} or {zip_path}")
    with zipfile.ZipFile(zip_path, "r") as zf:
        members = set(zf.namelist())
    if not any(m.startswith("models/checkpoints/") and m.endswith(".safetensors") for m in members):
        pytest.skip(f"{zip_path} missing bundled checkpoints")
    if "workflow_01" in json_name:
        assert "models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors" in members
    if "workflow_02" in json_name:
        assert "models/checkpoints/ace_step_1.5_turbo_aio.safetensors" in members
    if "workflow_03" in json_name:
        assert "models/checkpoints/v1-5-pruned-emaonly-fp16.safetensors" in members

    jobs_root = tmp_path / "jobs"
    job_paths = create_job_paths(jobs_root)
    init_job_dirs(job_paths)

    ingest_uploads(
        workflow_json_path=wf_path,
        workflow_zip_path=zip_path,
        job_paths=job_paths,
        max_upload_mb=20 * 1024,
    )
    copy_work_files_to_input(job_paths.work_dir, job_paths.input_dir)

    with job_paths.workflow_uploaded.open(encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict)
    assert "nodes" in data or "links" in data
    if "workflow_01" in json_name or "workflow_03" in json_name:
        assert (
            job_paths.work_dir / "models" / "checkpoints" / "v1-5-pruned-emaonly-fp16.safetensors"
        ).is_file()
    if "workflow_02" in json_name:
        assert (
            job_paths.work_dir / "models" / "checkpoints" / "ace_step_1.5_turbo_aio.safetensors"
        ).is_file()

    if "workflow_03" in json_name:
        # Models-only bundle: input images come from CSV assets when the job runs, not from the zip.
        assert not (job_paths.input_dir / "base_image.png").is_file()


def test_default_comfy_models_dir_exists_when_preferred_layout_present() -> None:
    p = default_comfy_models_dir()
    assert p.name == "models"
    assert p.parent.name == "ComfyUI"
