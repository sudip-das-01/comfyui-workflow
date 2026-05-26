from __future__ import annotations

"""
Run bundled workflows from a prompt CSV (txt2img, txt2audio, inpaint).

See ``run_job`` for the main entry used by the CLI and library callers.
"""

import csv
import logging
from pathlib import Path
from typing import Any

from comfyui_runner.batch_validate import validate_batch_inputs
from comfyui_runner.cli_inputs import parse_input_file_args
from comfyui_runner.config import load_settings
from comfyui_runner.runner import JobRunner

OUTPUT_COLUMN = "output"
ERROR_COLUMN = "error"
JOB_OUTPUT_CSV_NAME = "output.csv"

log = logging.getLogger("comfy_workflow.job")

BASE_IMAGE_COLUMN = "base_image"
MASK_IMAGE_COLUMN = "mask"


def _csv_asset_basename(raw: str) -> str:
    """Strip whitespace and one pair of surrounding quotes (common in Excel CSV exports)."""
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1].strip()
    return s


def _resolve_prompt_column(fieldnames: list[str]) -> str:
    for name in ("prompt", "prompts"):
        if name in fieldnames:
            return name
    raise ValueError(
        f"CSV must include a 'prompt' or 'prompts' column. Found: {fieldnames}"
    )


def _output_paths_for_row_relative(output_dir: Path, csv_row_idx: int) -> list[str]:
    n = csv_row_idx + 1
    stems = (f"img_{n:02d}", f"audio_{n:02d}")
    names: list[str] = []
    if not output_dir.is_dir():
        return names
    for p in sorted(output_dir.iterdir()):
        if not p.is_file():
            continue
        if p.name == JOB_OUTPUT_CSV_NAME:
            continue
        name = p.name
        for stem in stems:
            if name.startswith(f"{stem}_") or name.startswith(f"{stem}."):
                names.append(name)
                break
    return names


def run_job(
    prompts_csv: Path,
    workflow_json: Path,
    workflow_zip: Path,
    *,
    negative_column: str | None = "negative",
    input_file_args: list[str] | None = None,
    progress_stream: Any | None = None,
) -> dict[str, Any]:
    """
    Run all non-empty prompt rows in one job. Writes ``output/output.csv`` under the job root with
    original columns plus ``output`` (relative filenames) and ``error`` (row-level failure reason).
    """
    settings = load_settings()
    runner = JobRunner(settings)
    workflow_zip_resolved = workflow_zip.resolve()
    input_files: dict[str, Path] | None = None
    if input_file_args:
        input_files = parse_input_file_args(input_file_args)

    prompts_csv = prompts_csv.resolve()
    workflow_json = workflow_json.resolve()

    def _emit(msg: str) -> None:
        log.info(msg)
        if progress_stream is not None:
            progress_stream.write(msg + "\n")
            progress_stream.flush()

    warnings = validate_batch_inputs(
        prompts_csv,
        workflow_json,
        workflow_zip_resolved,
    )
    for w in warnings:
        log.warning("%s", w)
        _emit(f"warning: {w}")

    with prompts_csv.open(encoding="utf-8-sig", newline="") as f_in:
        reader = csv.DictReader(f_in)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header row")
        orig_fieldnames = list(reader.fieldnames)
        prompt_column = _resolve_prompt_column(orig_fieldnames)
        if negative_column and negative_column not in orig_fieldnames:
            if negative_column:
                log.info("Negative column %r not in CSV; proceeding without negatives", negative_column)
            negative_column = None
        fieldnames = list(orig_fieldnames)
        for col in (OUTPUT_COLUMN, ERROR_COLUMN):
            if col not in fieldnames:
                fieldnames.append(col)

        raw_rows = list(reader)

    assets_dir = prompts_csv.parent / "assets"
    has_base_col = BASE_IMAGE_COLUMN in orig_fieldnames
    has_mask_col = MASK_IMAGE_COLUMN in orig_fieldnames
    row_input_overrides: dict[int, dict[str, Path | None]] = {}

    rows_to_run: list[tuple[int, str, str | None]] = []
    skipped_empty = 0
    for row_idx, row in enumerate(raw_rows):
        prompt = (row.get(prompt_column) or "").strip()
        if not prompt:
            skipped_empty += 1
            continue
        neg: str | None = None
        if negative_column:
            neg = (row.get(negative_column) or "").strip() or None
        rows_to_run.append((row_idx, prompt, neg))

        if has_base_col:
            raw_base = _csv_asset_basename(row.get(BASE_IMAGE_COLUMN) or "")
            if raw_base:
                base_path = (assets_dir / raw_base).resolve()
                if not base_path.is_file():
                    raise ValueError(
                        f"Row {row_idx + 1}: {BASE_IMAGE_COLUMN} not found: {base_path} "
                        f"(expected under {assets_dir})"
                    )
                mask_src: Path | None = None
                if has_mask_col:
                    raw_mask = _csv_asset_basename(row.get(MASK_IMAGE_COLUMN) or "")
                    if raw_mask:
                        mask_src = (assets_dir / raw_mask).resolve()
                        if not mask_src.is_file():
                            raise ValueError(
                                f"Row {row_idx + 1}: {MASK_IMAGE_COLUMN} not found: {mask_src}"
                            )
                row_input_overrides[row_idx] = {"base_image": base_path, "mask": mask_src}

    if not rows_to_run:
        _emit("No non-empty prompts; job will not start.")
        return {
            "output_csv": None,
            "rows_total": len(raw_rows),
            "successes": 0,
            "failures": len(raw_rows),
            "skipped_empty_prompts": skipped_empty,
            "comfy_failures": 0,
            "job_id": None,
            "job_root": None,
            "job_error": None,
            "row_errors": {},
            "warnings": warnings,
            "status": "no_runs",
        }

    _emit(
        f"Starting job: {len(rows_to_run)} prompt row(s), {skipped_empty} empty row(s) skipped"
    )

    job_id: str | None = None
    row_errors: dict[int, str] = {}
    job_failed_message: str | None = None

    job_id, row_errors, job_failed_message = runner.run_job_sync(
        workflow_json,
        workflow_zip_resolved,
        rows_to_run,
        prompts_csv_path=prompts_csv,
        input_files=input_files,
        row_input_overrides=row_input_overrides or None,
    )

    job_root: Path | None = None
    out_dir: Path | None = None
    if job_id is not None:
        st = runner.get_job_status(job_id)
        meta = st.get("metadata") or {}
        root = meta.get("job_root")
        if root:
            job_root = Path(root)
            out_dir = job_root / "output"

    rows_out: list[dict[str, str]] = []
    successes = 0
    failures = 0
    comfy_failures = 0

    for row_idx, row in enumerate(raw_rows):
        row_out = {k: (row.get(k) or "") for k in orig_fieldnames}
        row_out[OUTPUT_COLUMN] = ""
        row_out[ERROR_COLUMN] = ""
        prompt = (row.get(prompt_column) or "").strip()

        if not prompt:
            row_out[ERROR_COLUMN] = "empty prompt"
            failures += 1
            rows_out.append(row_out)
            _emit(f"row {row_idx + 1}: skipped (empty prompt)")
            continue

        if job_failed_message is not None:
            row_out[ERROR_COLUMN] = f"job failed: {job_failed_message}"
            failures += 1
            rows_out.append(row_out)
            _emit(f"row {row_idx + 1}: job-level failure")
            continue

        err = row_errors.get(row_idx)
        if err:
            row_out[ERROR_COLUMN] = err
            failures += 1
            comfy_failures += 1
            _emit(f"row {row_idx + 1}: error — {err}")
        elif out_dir is not None:
            rels = _output_paths_for_row_relative(out_dir, row_idx)
            row_out[OUTPUT_COLUMN] = ";".join(rels)
            if rels:
                successes += 1
                _emit(f"row {row_idx + 1}: ok — {row_out[OUTPUT_COLUMN]}")
            else:
                row_out[ERROR_COLUMN] = "no output files after Comfy run"
                failures += 1
                comfy_failures += 1
                _emit(f"row {row_idx + 1}: no output files (check workflow/comfy_subprocess_row_*.log)")
        else:
            row_out[ERROR_COLUMN] = "missing job output directory"
            failures += 1
            comfy_failures += 1

        rows_out.append(row_out)

    output_csv_path: Path | None = None
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        output_csv_path = out_dir / JOB_OUTPUT_CSV_NAME
        with output_csv_path.open("w", encoding="utf-8", newline="") as f_out:
            writer = csv.DictWriter(f_out, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for r in rows_out:
                writer.writerow({k: r.get(k, "") for k in fieldnames})
        log.info("Wrote %s", output_csv_path)

    if job_failed_message:
        status = "failed"
    elif comfy_failures > 0:
        status = "partial"
    else:
        status = "success"

    summary: dict[str, Any] = {
        "output_csv": str(output_csv_path.resolve()) if output_csv_path else None,
        "rows_total": len(rows_out),
        "successes": successes,
        "failures": failures,
        "skipped_empty_prompts": skipped_empty,
        "comfy_failures": comfy_failures,
        "job_id": job_id,
        "job_root": str(job_root) if job_root else None,
        "job_error": job_failed_message,
        "row_errors": {str(k): v for k, v in sorted(row_errors.items())},
        "warnings": warnings,
        "status": status,
    }
    log.info(
        "Job finished status=%s successes=%d failures=%d job_error=%s",
        status,
        successes,
        failures,
        job_failed_message or "none",
    )
    return summary
