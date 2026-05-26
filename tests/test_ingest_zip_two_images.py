from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from comfyui_runner.jobs import create_job_paths, ingest_uploads, init_job_dirs


@pytest.fixture
def minimal_workflow_json(tmp_path: Path) -> Path:
    p = tmp_path / "workflow.json"
    p.write_text(json.dumps({"nodes": [], "extra": "test"}), encoding="utf-8")
    return p


def test_ingest_unzips_both_screenshots_into_workflow_dir(
    tmp_path: Path,
    minimal_workflow_json: Path,
    both_screenshots: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("COMFY_JOB_COPY_BUNDLE_ZIP", raising=False)
    img_a, img_b = both_screenshots
    zip_path = tmp_path / "workflow.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(img_a, arcname=img_a.name)
        zf.write(img_b, arcname=img_b.name)

    jobs_root = tmp_path / "jobs"
    job_paths = create_job_paths(
        jobs_root,
        workflow_json_name=minimal_workflow_json.name,
        workflow_zip_name=zip_path.name,
    )
    init_job_dirs(job_paths)

    ingest_uploads(
        workflow_json_path=minimal_workflow_json,
        workflow_zip_path=zip_path,
        job_paths=job_paths,
        max_upload_mb=500,
    )

    extracted = {p.name for p in job_paths.workflow_dir.iterdir() if p.is_file()}
    assert img_a.name in extracted
    assert img_b.name in extracted
    assert job_paths.workflow_uploaded.is_file()
    assert job_paths.zip_uploaded.is_file()
    if job_paths.zip_uploaded.is_symlink():
        assert job_paths.zip_uploaded.resolve() == zip_path.resolve()
    assert not (job_paths.root / "work").exists()


def test_ingest_copies_bundle_zip_when_env_requests_full_copy(
    tmp_path: Path,
    minimal_workflow_json: Path,
    both_screenshots: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("COMFY_JOB_COPY_BUNDLE_ZIP", "1")
    img_a, img_b = both_screenshots
    zip_path = tmp_path / "workflow.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(img_a, arcname=img_a.name)
        zf.write(img_b, arcname=img_b.name)

    jobs_root = tmp_path / "jobs_copy"
    job_paths = create_job_paths(
        jobs_root,
        workflow_json_name=minimal_workflow_json.name,
        workflow_zip_name=zip_path.name,
    )
    init_job_dirs(job_paths)

    ingest_uploads(
        workflow_json_path=minimal_workflow_json,
        workflow_zip_path=zip_path,
        job_paths=job_paths,
        max_upload_mb=500,
    )

    assert job_paths.zip_uploaded.is_file()
    assert not job_paths.zip_uploaded.is_symlink()


def test_ingest_does_not_extract_bundle_readme_into_workflow(
    tmp_path: Path, minimal_workflow_json: Path
) -> None:
    zip_path = tmp_path / "with_readme.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README.txt", "bundle noise\n")
        zf.writestr("nested/README.md", "more noise\n")

    jobs_root = tmp_path / "jobs_readme"
    job_paths = create_job_paths(
        jobs_root,
        workflow_json_name=minimal_workflow_json.name,
        workflow_zip_name=zip_path.name,
    )
    init_job_dirs(job_paths)

    ingest_uploads(
        workflow_json_path=minimal_workflow_json,
        workflow_zip_path=zip_path,
        job_paths=job_paths,
        max_upload_mb=500,
    )

    assert not (job_paths.workflow_dir / "README.txt").exists()
    assert not (job_paths.workflow_dir / "nested" / "README.md").exists()


def test_ingest_skips_readme_directory_entry(tmp_path: Path, minimal_workflow_json: Path) -> None:
    zip_path = tmp_path / "with_readme_dir.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README/", "")
        zf.writestr("Read me.rst", "noise\n")

    jobs_root = tmp_path / "jobs_readme_dir"
    job_paths = create_job_paths(
        jobs_root,
        workflow_json_name=minimal_workflow_json.name,
        workflow_zip_name=zip_path.name,
    )
    init_job_dirs(job_paths)

    ingest_uploads(
        workflow_json_path=minimal_workflow_json,
        workflow_zip_path=zip_path,
        job_paths=job_paths,
        max_upload_mb=500,
    )

    assert not (job_paths.workflow_dir / "README").exists()
    assert not (job_paths.workflow_dir / "Read me.rst").exists()


def test_ingest_rejects_zip_slip(tmp_path: Path, minimal_workflow_json: Path) -> None:
    zip_path = tmp_path / "evil.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("../outside.txt", "bad")

    jobs_root = tmp_path / "jobs2"
    job_paths = create_job_paths(
        jobs_root,
        workflow_json_name=minimal_workflow_json.name,
        workflow_zip_name=zip_path.name,
    )
    init_job_dirs(job_paths)

    with pytest.raises(ValueError, match="zip-slip|Blocked"):
        ingest_uploads(
            workflow_json_path=minimal_workflow_json,
            workflow_zip_path=zip_path,
            job_paths=job_paths,
            max_upload_mb=500,
        )
