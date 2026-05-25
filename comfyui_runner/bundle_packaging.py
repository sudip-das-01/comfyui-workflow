from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

from comfyui_runner.config import default_comfy_models_dir
from comfyui_runner.model_assets import collect_required_model_files_from_ui_workflow


def default_source_models_dir() -> Path:
    return default_comfy_models_dir()


def load_workflow_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        workflow = json.load(f)
    if not isinstance(workflow, dict):
        raise ValueError(f"Workflow JSON must be an object: {path}")
    return workflow


def copy_required_models_for_workflow(
    workflow_path: Path,
    source_models_dir: Path,
    bundle_root: Path,
) -> list[Path]:
    workflow = load_workflow_json(workflow_path)
    required = collect_required_model_files_from_ui_workflow(workflow)
    copied: list[Path] = []

    for directory, filename in required:
        src = (source_models_dir / directory / filename).resolve()
        if not src.is_file():
            raise FileNotFoundError(
                f"Required model missing from source models directory: {src} "
                f"(workflow: {workflow_path.name})"
            )
        dest = (bundle_root / "models" / directory / filename).resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        copied.append(dest)

    return copied


def _zip_compress_type(path: Path) -> int:
    """Deflate for small text; store large already-compressed binaries (faster, smaller CPU)."""
    suffix = path.suffix.lower()
    if suffix in (
        ".safetensors",
        ".ckpt",
        ".pt",
        ".pth",
        ".bin",
        ".onnx",
        ".gguf",
        ".wav",
        ".mp3",
        ".flac",
        ".ogg",
    ):
        return zipfile.ZIP_STORED
    return zipfile.ZIP_DEFLATED


def write_zip_from_dir(zip_path: Path, source_dir: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                zf.write(
                    path,
                    path.relative_to(source_dir),
                    compress_type=_zip_compress_type(path),
                )
