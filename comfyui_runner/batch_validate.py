from __future__ import annotations

import json
import logging
import zipfile
from pathlib import Path
from typing import Any

from comfyui_runner.ui_workflow_to_prompt import ui_workflow_to_api_prompt

log = logging.getLogger("comfy_workflow.batch.validate")


def validate_batch_inputs(
    prompts_csv: Path,
    workflow_json: Path,
    workflow_zip: Path,
    *,
    validate_workflow_api: bool = True,
) -> list[str]:
    """
    Preflight checks before creating a job. Returns a list of non-fatal **warnings**; raises on
    fatal problems.
    """
    warnings: list[str] = []
    if not prompts_csv.is_file():
        raise FileNotFoundError(f"Input CSV does not exist or is not a file: {prompts_csv}")
    if not workflow_json.is_file():
        raise FileNotFoundError(f"Workflow JSON does not exist: {workflow_json}")
    if workflow_json.suffix.lower() != ".json":
        raise ValueError(f"Workflow path must be a .json file: {workflow_json}")
    if not workflow_zip.is_file():
        raise FileNotFoundError(f"Workflow zip does not exist: {workflow_zip}")
    if workflow_zip.suffix.lower() != ".zip":
        raise ValueError(f"Workflow bundle must be a .zip file: {workflow_zip}")
    if not zipfile.is_zipfile(workflow_zip):
        raise ValueError(f"File is not a valid zip archive: {workflow_zip}")

    if validate_workflow_api:
        try:
            raw = workflow_json.read_text(encoding="utf-8")
            wf = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Workflow JSON is not valid JSON: {workflow_json}: {exc}") from exc
        if not isinstance(wf, dict):
            raise ValueError(f"Workflow JSON must be an object: {workflow_json}")
        prompt = ui_workflow_to_api_prompt(wf)
        if not prompt:
            raise ValueError(
                f"No API-convertible nodes in {workflow_json.name}; update ui_workflow_to_prompt "
                "or use a supported workflow (01/02/03)."
            )
        log.debug("Workflow converts to %d API node(s)", len(prompt))

    return warnings


def summarize_row_error(exc: BaseException) -> str:
    """Single-line friendly message; full detail may be in Comfy subprocess log."""
    return f"{type(exc).__name__}: {exc}"
