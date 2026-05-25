from __future__ import annotations

import json
from pathlib import Path
from typing import Any


INPUT_LIKE_KEYS = {"image", "video", "audio", "path", "file", "filepath", "filename"}
OUTPUT_LIKE_KEYS = {"filename_prefix", "output_path", "save_path"}


def patch_workflow_paths(workflow: dict[str, Any], input_dir: Path, output_dir: Path) -> dict[str, Any]:
    patched = _walk(workflow, input_dir=input_dir, output_dir=output_dir)
    return patched


def write_patched_workflow(patched: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(patched, f, indent=2)


def _walk(value: Any, input_dir: Path, output_dir: Path, parent_key: str | None = None) -> Any:
    if isinstance(value, dict):
        return {
            k: _walk(v, input_dir=input_dir, output_dir=output_dir, parent_key=k)
            for k, v in value.items()
        }

    if isinstance(value, list):
        return [_walk(item, input_dir=input_dir, output_dir=output_dir, parent_key=parent_key) for item in value]

    if isinstance(value, str) and parent_key:
        key = parent_key.lower()
        if key in OUTPUT_LIKE_KEYS:
            return str((output_dir / value).resolve())
        if key in INPUT_LIKE_KEYS:
            # Keep bare model names untouched (e.g., .safetensors from model loaders).
            if "/" not in value and "\\" not in value and "." in value and not value.lower().endswith(
                (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".wav")
            ):
                return value
            return str((input_dir / Path(value).name).resolve())
    return value
