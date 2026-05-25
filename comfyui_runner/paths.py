"""Canonical repository layout (examples, jobs, runtime scratch, ComfyUI checkout)."""

from __future__ import annotations

import os
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent

# Per-workflow folders under ``examples/`` (each contains ``workflow.json`` + built ``bundle.workflow.zip``).
WORKFLOW_01_TEXT2IMG = "workflow_01_text2img"
WORKFLOW_02_TEXT2AUDIO = "workflow_02_text2audio"
WORKFLOW_03_IMAGESTYLING = "workflow_03_imagestyling"

EXAMPLE_WORKFLOW_SLUGS: tuple[str, ...] = (
    WORKFLOW_01_TEXT2IMG,
    WORKFLOW_02_TEXT2AUDIO,
    WORKFLOW_03_IMAGESTYLING,
)


def repo_root() -> Path:
    """Absolute path to this repository root (where ``comfyui_runner/`` lives)."""
    return _REPO_ROOT


def default_jobs_root() -> Path:
    """Default root for per-job folders: ``<repo>/jobs/<job_id>/``."""
    return _REPO_ROOT / "jobs"


def examples_root() -> Path:
    """Sample workflows, prompts, and small fixtures unless ``EXAMPLES_ROOT`` is set."""
    return Path(os.getenv("EXAMPLES_ROOT", str(_REPO_ROOT / "examples"))).resolve()


def example_workflow_dir(slug: str) -> Path:
    """Directory for one bundled example, e.g. ``examples/workflow_01_text2img/``."""
    return examples_root() / slug


def example_workflow_json(slug: str) -> Path:
    """UI-export JSON for a bundled example: ``<slug>/workflow.json``."""
    return example_workflow_dir(slug) / "workflow.json"


def example_workflow_bundle_zip(slug: str) -> Path:
    """Asset zip produced by ``build_local_workflow_bundles.py``: ``<slug>/bundle.workflow.zip``."""
    return example_workflow_dir(slug) / "bundle.workflow.zip"


def example_ingest_fixture_images_dir() -> Path:
    """Two PNGs for ingest/patcher tests (kept under ``tests/fixtures/``, not ``examples/``)."""
    return Path(
        os.getenv(
            "IMAGES_DIR",
            str(_REPO_ROOT / "tests" / "fixtures" / "ingest_images"),
        )
    ).resolve()


def runtime_root() -> Path:
    """Scratch workspace (e.g. ``not_used/``) unless ``WORKSPACE_ROOT`` is set. Jobs default to ``jobs/`` at repo root."""
    return Path(os.getenv("WORKSPACE_ROOT", str(_REPO_ROOT / "runtime"))).resolve()


def workspace_root() -> Path:
    """Backward-compatible alias for the runtime workspace root."""
    return runtime_root()


def workflows_dir() -> Path:
    """Parent of per-workflow example folders; same as :func:`examples_root`."""
    return examples_root()


def images_dir() -> Path:
    """Alias for :func:`example_ingest_fixture_images_dir` (test fixtures)."""
    return example_ingest_fixture_images_dir()


def bundles_dir() -> Path:
    """Deprecated: bundles live next to each ``workflow.json``. Same as :func:`examples_root`."""
    return examples_root()


def _comfyui_repo_candidate_dirs() -> tuple[Path, Path]:
    """Standard locations: sibling of repo folder, then inside the repo."""
    return (
        (_REPO_ROOT.parent / "ComfyUI").resolve(),
        (_REPO_ROOT / "ComfyUI").resolve(),
    )


def comfyui_repo_dir() -> Path:
    """
    ComfyUI checkout used for runs.

    Order: ``COMFYUI_REPO`` env if set, else first existing path among
    ``<parent-of-repo>/ComfyUI`` and ``<repo>/ComfyUI`` (where ``main.py`` exists),
    else ``<parent-of-repo>/ComfyUI`` as the default hint path.
    """
    env = os.getenv("COMFYUI_REPO", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    parent_comfy, repo_comfy = _comfyui_repo_candidate_dirs()
    for c in (parent_comfy, repo_comfy):
        if (c / "main.py").is_file():
            return c.resolve()
    return parent_comfy


def require_comfyui_repo() -> Path:
    """Raise if ``comfyui_repo_dir()`` is not a usable ComfyUI tree."""
    d = comfyui_repo_dir()
    if (d / "main.py").is_file():
        return d
    parent_comfy, repo_comfy = _comfyui_repo_candidate_dirs()
    raise FileNotFoundError(
        "ComfyUI not found (need main.py). Checked:\n"
        f"  - COMFYUI_REPO (env)\n"
        f"  - {parent_comfy}\n"
        f"  - {repo_comfy}\n"
        "Install one of them, e.g.:\n"
        f"  git clone https://github.com/comfyanonymous/ComfyUI.git {parent_comfy}\n"
        f"  # or: git clone … {repo_comfy}\n"
        f"  pip install -r …/ComfyUI/requirements.txt\n"
        "Or: bash comfyui_runner/scripts/bootstrap_comfyui.sh\n"
        "Or: export COMFYUI_REPO=/path/to/ComfyUI"
    )
