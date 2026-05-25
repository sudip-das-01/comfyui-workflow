from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from comfyui_runner.paths import (
    comfyui_repo_dir,
    default_jobs_root,
    example_ingest_fixture_images_dir,
    examples_root,
    workspace_root,
)


def default_comfy_models_dir() -> Path:
    """Prefer `/Users/sudip/Documents/ComfyUI/models` when present, else `~/Documents/ComfyUI/models`."""
    preferred = Path("/Users/sudip/Documents/ComfyUI/models")
    if preferred.is_dir():
        return preferred.resolve()
    return (Path.home() / "Documents" / "ComfyUI" / "models").resolve()


@dataclass(frozen=True)
class Settings:
    workspace_root: Path
    jobs_root: Path
    comfyui_repo: Path
    comfyui_models_dir: Path
    workflows_dir: Path
    images_dir: Path
    job_timeout_seconds: int = 1800
    max_upload_mb: int = 20 * 1024
    auto_download_models: bool = True
    max_autodownload_mb: int = 5120


def load_settings() -> Settings:
    root = workspace_root()
    jobs_root = Path(os.getenv("JOBS_ROOT", str(default_jobs_root()))).resolve()
    comfyui_repo = comfyui_repo_dir()
    comfyui_models_dir = Path(
        os.getenv("COMFYUI_MODELS_DIR", str(default_comfy_models_dir()))
    ).resolve()
    timeout = int(os.getenv("JOB_TIMEOUT_SECONDS", "1800"))
    max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", str(20 * 1024)))
    auto_download_models = os.getenv("AUTO_DOWNLOAD_MODELS", "1").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )
    max_autodownload_mb = int(os.getenv("MAX_AUTODOWNLOAD_MB", "5120"))

    wf_dir = examples_root()
    img_dir = example_ingest_fixture_images_dir()

    return Settings(
        workspace_root=root,
        jobs_root=jobs_root,
        comfyui_repo=comfyui_repo,
        comfyui_models_dir=comfyui_models_dir,
        workflows_dir=wf_dir,
        images_dir=img_dir,
        job_timeout_seconds=timeout,
        max_upload_mb=max_upload_mb,
        auto_download_models=auto_download_models,
        max_autodownload_mb=max_autodownload_mb,
    )
