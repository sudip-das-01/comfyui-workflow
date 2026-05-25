from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from comfyui_runner.comfy_http_runner import (
    ComfySubprocessServer,
    pick_free_port,
    queue_prompt_and_wait,
    write_extra_model_paths_yaml,
)
from comfyui_runner.paths import comfyui_repo_dir, require_comfyui_repo
from comfyui_runner.ui_workflow_to_prompt import ui_workflow_to_api_prompt


def ensure_comfyui_repo(repo_dir: Path) -> None:
    if (repo_dir / "main.py").is_file():
        return
    if repo_dir.resolve() == comfyui_repo_dir().resolve():
        require_comfyui_repo()
    raise FileNotFoundError(
        f"ComfyUI not found at {repo_dir} (missing main.py). "
        f"Default checkout is {comfyui_repo_dir()}; set COMFYUI_REPO if you use another path."
    )


def _use_cpu_from_env() -> bool:
    return os.environ.get("COMFYUI_USE_CPU", "").strip().lower() in ("1", "true", "yes", "on")


def execute_with_comfyui_python(
    comfyui_repo: Path,
    patched_workflow_path: Path,
    input_dir: Path,
    output_dir: Path,
    models_dir: Path,
    timeout_seconds: int,
    *,
    comfy_subprocess_log: Path | None = None,
) -> None:
    """
    Run a patched UI-export workflow by starting ComfyUI locally and POSTing the API prompt.
    Set COMFYUI_USE_CPU=1 to force --cpu (useful for CI); default uses GPU when available.
    """
    ensure_comfyui_repo(comfyui_repo)
    workflow = json.loads(patched_workflow_path.read_text(encoding="utf-8"))
    prompt = ui_workflow_to_api_prompt(workflow)
    if not prompt:
        raise RuntimeError("Workflow has no nodes supported by ui_workflow_to_api_prompt()")

    models_parent = models_dir.resolve().parent
    fd, yaml_name = tempfile.mkstemp(suffix=".yaml", prefix="comfy_extra_paths_")
    os.close(fd)
    yaml_path = Path(yaml_name)
    try:
        write_extra_model_paths_yaml(yaml_path, models_parent)
        port = pick_free_port()
        server = ComfySubprocessServer(
            comfyui_repo,
            input_dir,
            output_dir,
            yaml_path,
            port,
            use_cpu=_use_cpu_from_env(),
            log_file=comfy_subprocess_log,
        )
        try:
            server.wait_ready(timeout=240.0)
            queue_prompt_and_wait(port, prompt, timeout=float(timeout_seconds))
        finally:
            server.stop()
    finally:
        yaml_path.unlink(missing_ok=True)
