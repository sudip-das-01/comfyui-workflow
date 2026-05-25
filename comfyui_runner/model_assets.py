from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

# When ComfyUI UI JSON has no `properties.models`, try these (filename -> subdir under models/, download URL).
KNOWN_MODEL_URLS: dict[str, tuple[str, str]] = {
    "v1-5-pruned-emaonly-fp16.safetensors": (
        "checkpoints",
        "https://huggingface.co/Comfy-Org/stable-diffusion-v1-5-archive/resolve/main/v1-5-pruned-emaonly-fp16.safetensors",
    ),
    "v1-5-pruned-emaonly.safetensors": (
        "checkpoints",
        "https://huggingface.co/Comfy-Org/stable-diffusion-v1-5-archive/resolve/main/v1-5-pruned-emaonly.safetensors",
    ),
}


@dataclass(frozen=True)
class ModelAsset:
    filename: str
    directory: str  # e.g. checkpoints, loras, controlnet
    url: str


def _normalize_directory(raw: str) -> str:
    d = (raw or "checkpoints").strip().lower().rstrip("/")
    if d == "checkpoint":
        return "checkpoints"
    return d


def collect_required_model_files_from_ui_workflow(workflow: dict[str, Any]) -> list[tuple[str, str]]:
    """Gather required model files from UI workflow JSON without assuming download URLs exist."""
    seen: set[tuple[str, str]] = set()
    out: list[tuple[str, str]] = []

    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        props = node.get("properties")
        if isinstance(props, dict):
            for entry in props.get("models") or []:
                if not isinstance(entry, dict):
                    continue
                name = entry.get("name")
                if not name:
                    continue
                sub = _normalize_directory(str(entry.get("directory", "checkpoints")))
                key = (sub, str(name))
                if key in seen:
                    continue
                seen.add(key)
                out.append(key)

        ntype = node.get("type")
        wv = node.get("widgets_values")
        if ntype == "CheckpointLoaderSimple" and isinstance(wv, list) and wv:
            name = str(wv[0])
            if not name or "/" in name or "\\" in name:
                continue
            key = ("checkpoints", name)
            if key in seen:
                continue
            seen.add(key)
            out.append(key)

    return out


def collect_model_assets_from_ui_workflow(workflow: dict[str, Any]) -> list[ModelAsset]:
    """Gather downloadable model entries from UI workflow JSON."""
    seen: set[tuple[str, str]] = set()
    out: list[ModelAsset] = []

    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        props = node.get("properties")
        if isinstance(props, dict):
            for entry in props.get("models") or []:
                if not isinstance(entry, dict):
                    continue
                name = entry.get("name")
                url = entry.get("url")
                sub = _normalize_directory(str(entry.get("directory", "checkpoints")))
                if not name or not url:
                    continue
                key = (sub, str(name))
                if key in seen:
                    continue
                seen.add(key)
                out.append(ModelAsset(filename=str(name), directory=sub, url=str(url)))

        ntype = node.get("type")
        wv = node.get("widgets_values")
        if ntype == "CheckpointLoaderSimple" and isinstance(wv, list) and wv:
            name = str(wv[0])
            if not name or "/" in name or "\\" in name:
                continue
            key = ("checkpoints", name)
            if key in seen:
                continue
            if name in KNOWN_MODEL_URLS:
                sub, url = KNOWN_MODEL_URLS[name]
                seen.add((sub, name))
                out.append(ModelAsset(filename=name, directory=sub, url=url))

    return out


def _destination(models_root: Path, asset: ModelAsset) -> Path:
    return (models_root / asset.directory / asset.filename).resolve()


def _required_destination(models_root: Path, directory: str, filename: str) -> Path:
    return (models_root / directory / filename).resolve()


def _is_nonempty_file(path: Path, min_bytes: int = 1_048_576) -> bool:
    try:
        return path.is_file() and path.stat().st_size >= min_bytes
    except OSError:
        return False


def download_model_asset(
    asset: ModelAsset,
    models_root: Path,
    *,
    max_bytes: int,
    timeout: tuple[float, float] = (60.0, 3600.0),
) -> Path:
    """
    Stream download into models_root/<directory>/<filename>.
    Aborts if streamed size exceeds max_bytes.
    """
    dest = _destination(models_root, asset)
    if _is_nonempty_file(dest):
        logger.info("Model already present, skip: %s", dest)
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".download_part")
    if tmp.exists():
        tmp.unlink()

    logger.info("Downloading model %s -> %s", asset.url, dest)
    headers = {"User-Agent": "comfyui-workflow-runner/1.0 (model autodownload)"}

    downloaded = 0
    try:
        with requests.get(
            asset.url,
            headers=headers,
            stream=True,
            timeout=timeout,
            allow_redirects=True,
        ) as resp:
            resp.raise_for_status()
            with tmp.open("wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    downloaded += len(chunk)
                    if downloaded > max_bytes:
                        raise ValueError(
                            f"Download exceeded MAX_AUTODOWNLOAD_MB limit while fetching {asset.filename!r} "
                            f"({downloaded} bytes). Raise the limit or place the file manually under {dest.parent}."
                        )
                    f.write(chunk)
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise

    logger.info("Downloaded model: %s (%d bytes)", dest, downloaded)
    return dest


def warn_missing_load_image_inputs(workflow: dict[str, Any], input_dir: Path) -> None:
    """Log a warning for each LoadImage filename not present under input_dir (after zip → input sync)."""
    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict) or node.get("type") != "LoadImage":
            continue
        wv = node.get("widgets_values")
        if not isinstance(wv, list) or not wv:
            continue
        name = str(wv[0])
        if "/" in name or "\\" in name:
            continue
        target = (input_dir / name).resolve()
        if not target.is_file():
            logger.warning(
                "LoadImage expects %r but file is missing in job input/: %s "
                "(ensure workflow.zip contains this file or the name matches).",
                name,
                target,
            )


def validate_ui_workflow_model_assets(workflow: dict[str, Any], models_root: Path) -> list[Path]:
    """
    Ensure every model file referenced by the workflow exists under models_root.

    Returns resolved paths for all required model files.
    """
    required = collect_required_model_files_from_ui_workflow(workflow)
    results: list[Path] = []
    missing: list[str] = []

    for directory, filename in required:
        dest = _required_destination(models_root, directory, filename)
        if dest.is_file():
            results.append(dest)
            continue
        missing.append(f"{directory}/{filename}")

    if missing:
        raise FileNotFoundError(
            "Workflow bundle is missing required model files under "
            f"{models_root}: {', '.join(missing)}"
        )

    return results


def ensure_ui_workflow_model_assets(
    workflow: dict[str, Any],
    models_root: Path,
    *,
    enabled: bool = True,
    max_autodownload_bytes: int = 5 * 1024 * 1024 * 1024,
) -> list[Path]:
    """
    Ensure all referenced models exist under models_root; download missing ones when a URL is known.

    Returns list of resolved paths touched (existing or downloaded).
    Raises FileNotFoundError if a required model has no URL and is missing.
    """
    if not enabled:
        return []

    assets = collect_model_assets_from_ui_workflow(workflow)
    results: list[Path] = []

    for asset in assets:
        dest = _destination(models_root, asset)
        if _is_nonempty_file(dest):
            results.append(dest)
            continue
        if not asset.url or not urlparse(asset.url).scheme.startswith("http"):
            raise FileNotFoundError(
                f"Model missing and no download URL: {asset.directory}/{asset.filename}. "
                f"Add the file under {models_root / asset.directory} or embed `properties.models` in the workflow."
            )
        results.append(
            download_model_asset(asset, models_root, max_bytes=max_autodownload_bytes),
        )

    return results
