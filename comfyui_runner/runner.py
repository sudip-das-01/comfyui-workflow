from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any

from comfyui_runner.batch_row_inputs import write_default_inpaint_mask_from_base
from comfyui_runner.batch_validate import summarize_row_error
from comfyui_runner.cli_inputs import build_cli_override_zip
from comfyui_runner.comfy_executor import execute_with_comfyui_python
from comfyui_runner.config import Settings
from comfyui_runner.jobs import (
    cleanup_empty_dirs_under,
    copy_work_files_to_input,
    create_job_paths,
    ingest_uploads,
    init_job_dirs,
    read_meta,
    resolve_job_models_dir,
    write_meta,
)
from comfyui_runner.model_assets import validate_ui_workflow_model_assets, warn_missing_load_image_inputs
from comfyui_runner.schemas import JobStatus
from comfyui_runner.workflow_patcher import patch_workflow_paths, write_patched_workflow
from comfyui_runner.workflow_prompts import inject_prompts_for_batch, inject_save_output_prefix

log = logging.getLogger("comfy_workflow.runner")


def _apply_row_file_overrides(input_dir: Path, overrides: dict[str, Path | None] | None) -> None:
    """Copy CSV row assets to fixed names (``base_image.png``, ``mask.png``) Comfy LoadImage nodes use."""
    if not overrides or overrides.get("base_image") is None:
        return
    base_src = overrides["base_image"]
    assert isinstance(base_src, Path)
    shutil.copy2(base_src, input_dir / "base_image.png")
    shutil.copy2(base_src, input_dir / base_src.name)
    mask_src = overrides.get("mask")
    if mask_src is not None:
        assert isinstance(mask_src, Path)
        shutil.copy2(mask_src, input_dir / "mask.png")
        shutil.copy2(mask_src, input_dir / mask_src.name)
    else:
        write_default_inpaint_mask_from_base(
            input_dir / "base_image.png",
            input_dir / "mask.png",
        )


def _row_output_stem(workflow: dict[str, Any], csv_row_idx: int) -> str:
    """Filename stem for SaveImage / SaveAudioMP3 (``img_01`` or ``audio_01``)."""
    n = csv_row_idx + 1
    has_audio = any(
        isinstance(node, dict) and node.get("type") == "SaveAudioMP3"
        for node in (workflow.get("nodes") or [])
    )
    return f"audio_{n:02d}" if has_audio else f"img_{n:02d}"


def _normalize_row_outputs(output_dir: Path, stem: str) -> None:
    """Turn Comfy counter names (e.g. ``img_01_00001_.png``) into ``img_01.png`` or numbered variants."""
    candidates = sorted(
        p
        for p in output_dir.iterdir()
        if p.is_file() and p.name != "output.csv" and p.name.startswith(f"{stem}_")
    )
    if not candidates:
        return
    if len(candidates) == 1:
        target = output_dir / f"{stem}{candidates[0].suffix}"
        if candidates[0] != target:
            if target.exists():
                target.unlink()
            candidates[0].rename(target)
        return
    for i, p in enumerate(candidates, start=1):
        target = output_dir / f"{stem}_{i}{p.suffix}"
        if p != target:
            if target.exists():
                target.unlink()
            p.rename(target)


class JobRunner:
    """Runs bundled workflows (txt2img, txt2audio, inpaint) from a CSV-driven job."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_job_status(self, job_id: str) -> dict:
        job_paths = create_job_paths(self.settings.jobs_root, job_id=job_id)
        return read_meta(job_paths.meta_file)

    def run_job_sync(
        self,
        workflow_json_path: Path,
        workflow_zip_path: Path,
        rows_to_run: list[tuple[int, str, str | None]],
        *,
        prompts_csv_path: Path | None = None,
        input_files: dict[str, Path] | None = None,
        row_input_overrides: dict[int, dict[str, Path | None]] | None = None,
    ) -> tuple[str, dict[int, str], str | None]:
        """
        One job: ingest bundle, populate ``input/`` (bundle assets and ``input.csv`` when provided),
        then execute the graph once per CSV row with ``img_{row+1:02d}`` (or ``audio_…`` for MP3
        workflows) output names. Writes results under ``output/`` (flat).
        """
        job_paths = create_job_paths(
            self.settings.jobs_root,
            workflow_json_name=workflow_json_path.name,
            workflow_zip_name=workflow_zip_path.name,
        )
        init_job_dirs(job_paths)
        job_id = job_paths.root.name
        status = JobStatus(job_id=job_id, status="running")
        status.started_at = status.created_at
        write_meta(job_paths.meta_file, status)
        row_errors: dict[int, str] = {}

        log.info("Job %s: created at %s", job_id, job_paths.root)

        zip_for_ingest = workflow_zip_path.resolve()
        if input_files:
            override_dir = job_paths.workflow_dir / "cli_inputs"
            log.info("Job %s: building bundle override zip under %s", job_id, override_dir)
            zip_for_ingest = build_cli_override_zip(
                zip_for_ingest,
                input_files,
                out_dir=override_dir,
            )

        try:
            log.info("Job %s: ingesting workflow JSON and zip", job_id)
            template_wf = ingest_uploads(
                workflow_json_path=workflow_json_path,
                workflow_zip_path=zip_for_ingest,
                job_paths=job_paths,
                max_upload_mb=self.settings.max_upload_mb,
            )
            skip_names = frozenset(
                {job_paths.workflow_uploaded.name, job_paths.zip_uploaded.name}
            )
            copy_work_files_to_input(
                job_paths.workflow_dir,
                job_paths.input_dir,
                skip_names=skip_names,
            )
            if prompts_csv_path is not None:
                prompts_resolved = prompts_csv_path.resolve()
                shutil.copy2(prompts_resolved, job_paths.input_dir / "input.csv")
                shutil.copy2(prompts_resolved, job_paths.workflow_dir / prompts_resolved.name)
            job_models_dir = resolve_job_models_dir(job_paths.workflow_dir)
            log.info("Job %s: validating bundled models under %s", job_id, job_models_dir)
            validate_ui_workflow_model_assets(template_wf, job_models_dir)
            row_overrides = row_input_overrides or {}
            if rows_to_run:
                _apply_row_file_overrides(job_paths.input_dir, row_overrides.get(rows_to_run[0][0]))
            warn_missing_load_image_inputs(template_wf, job_paths.input_dir)
            template = json.loads(job_paths.workflow_uploaded.read_text(encoding="utf-8"))

            total = len(rows_to_run)
            for n, (csv_row_idx, positive, negative) in enumerate(rows_to_run, start=1):
                stem = _row_output_stem(template, csv_row_idx)
                log.info(
                    "Job %s: row %s (%d/%d) %s — prompt length %d chars",
                    job_id,
                    csv_row_idx + 1,
                    n,
                    total,
                    stem,
                    len(positive),
                )
                row_log = job_paths.workflow_dir / f"comfy_subprocess_row_{csv_row_idx + 1:04d}.log"
                overrides = row_overrides.get(csv_row_idx)
                _apply_row_file_overrides(job_paths.input_dir, overrides)
                wf = inject_prompts_for_batch(
                    template,
                    positive=positive,
                    negative=negative,
                )
                inject_save_output_prefix(wf, stem)
                patched = patch_workflow_paths(
                    workflow=wf,
                    input_dir=job_paths.input_dir,
                    output_dir=job_paths.output_dir,
                )
                write_patched_workflow(patched, job_paths.patched_workflow)
                try:
                    execute_with_comfyui_python(
                        comfyui_repo=self.settings.comfyui_repo,
                        patched_workflow_path=job_paths.patched_workflow,
                        input_dir=job_paths.input_dir,
                        output_dir=job_paths.output_dir,
                        models_dir=job_models_dir,
                        timeout_seconds=self.settings.job_timeout_seconds,
                        comfy_subprocess_log=row_log,
                    )
                    _normalize_row_outputs(job_paths.output_dir, stem)
                    cleanup_empty_dirs_under(job_paths.output_dir)
                    cleanup_empty_dirs_under(job_paths.input_dir)
                    log.info("Job %s: row %s finished OK (log: %s)", job_id, csv_row_idx + 1, row_log)
                except Exception as exc:
                    cleanup_empty_dirs_under(job_paths.input_dir)
                    cleanup_empty_dirs_under(job_paths.output_dir)
                    msg = summarize_row_error(exc)
                    row_errors[csv_row_idx] = msg
                    log.error(
                        "Job %s: row %s ComfyUI error — %s (see %s)",
                        job_id,
                        csv_row_idx + 1,
                        msg,
                        row_log,
                    )
                    log.debug("Row %s exception detail", csv_row_idx + 1, exc_info=True)

            cleanup_empty_dirs_under(job_paths.output_dir)
            cleanup_empty_dirs_under(job_paths.input_dir)
            outputs = [str(p.resolve()) for p in sorted(job_paths.output_dir.rglob("*")) if p.is_file()]
            final_status = "success" if not row_errors else "partial_success"
            done = JobStatus(
                job_id=job_id,
                status=final_status,
                started_at=status.started_at,
                outputs=outputs,
                metadata={
                    "job_root": str(job_paths.root),
                    "rows_run": len(rows_to_run),
                    "row_errors": {str(k): v for k, v in row_errors.items()},
                },
            )
            done.finished_at = done.created_at
            write_meta(job_paths.meta_file, done)
            log.info(
                "Job %s: completed with status=%s (%d file(s) in output/, %d row error(s))",
                job_id,
                final_status,
                len(outputs),
                len(row_errors),
            )
        except Exception as exc:
            log.exception("Job %s: fatal error during setup or execution", job_id)
            failed = JobStatus(
                job_id=job_id,
                status="failed",
                started_at=status.started_at,
                error=str(exc),
                metadata={"job_root": str(job_paths.root)},
            )
            failed.finished_at = failed.created_at
            write_meta(job_paths.meta_file, failed)
            return job_id, row_errors, str(exc)

        return job_id, row_errors, None
