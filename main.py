from __future__ import annotations

"""
CLI and library entry:

- ``python main.py --input-csv ... --workflow-json ... --workflow-zip ...``
- ``from main import run_job`` (same pipeline as the CLI, without argparse).
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from comfyui_runner.logging_config import configure_logging
from comfyui_runner.workflow_job import run_job

__all__ = ["main", "run_job"]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run bundled ComfyUI workflows from a prompt CSV (txt2img, txt2audio, inpaint).",
    )
    parser.add_argument("--input-csv", type=Path, required=True, help="CSV with 'prompt' or 'prompts' column")
    parser.add_argument("--workflow-json", type=Path, required=True)
    parser.add_argument("--workflow-zip", type=Path, required=True)
    parser.add_argument(
        "--negative-column",
        default="negative",
        help="Optional negative-prompt column name (empty string disables)",
    )
    parser.add_argument(
        "--input-file",
        action="append",
        default=[],
        metavar="EXPECTED_NAME=PATH",
        help="Override bundle file inputs; may be repeated",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Debug logging (Comfy row logs always under job workflow/comfy_subprocess_row_*.log)",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Only warnings and errors on stderr",
    )

    args = parser.parse_args()

    configure_logging(verbose=args.verbose, quiet=args.quiet and not args.verbose)
    neg = args.negative_column.strip() or None
    try:
        summary = run_job(
            args.input_csv,
            args.workflow_json,
            args.workflow_zip,
            negative_column=neg,
            input_file_args=args.input_file or None,
            progress_stream=sys.stderr if not args.quiet else None,
        )
    except (OSError, ValueError) as exc:
        logging.getLogger("comfy_workflow.main").error("Invalid input: %s", exc)
        print(json.dumps({"status": "invalid_input", "error": str(exc)}, indent=2))
        sys.exit(2)

    print(json.dumps(summary, indent=2))

    if summary.get("status") != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
