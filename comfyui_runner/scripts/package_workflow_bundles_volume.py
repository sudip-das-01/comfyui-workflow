#!/usr/bin/env python3
"""
Copy the three example workflows and build asset zips into ``--output-dir``.

Output files are named ``workflow_0N_*.json`` and ``workflow_0N_*.workflow.zip``.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from comfyui_runner.bundle_packaging import (  # noqa: E402
    copy_required_models_for_workflow,
    default_source_models_dir,
    write_zip_from_dir,
)
from comfyui_runner.paths import EXAMPLE_WORKFLOW_SLUGS, examples_root  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for JSON + *.workflow.zip files",
    )
    parser.add_argument(
        "--examples-root",
        type=Path,
        default=examples_root(),
        help="Source tree with workflow_* folders (default: repo examples/)",
    )
    parser.add_argument(
        "--source-models-dir",
        type=Path,
        default=default_source_models_dir(),
        help="Source ComfyUI models directory to copy bundled models from",
    )
    args = parser.parse_args()
    out: Path = args.output_dir.resolve()
    ex: Path = args.examples_root.resolve()
    source_models_dir = args.source_models_dir.resolve()

    out.mkdir(parents=True, exist_ok=True)
    staging = out / "_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    for slug in EXAMPLE_WORKFLOW_SLUGS:
        wf_path = ex / slug / "workflow.json"
        if not wf_path.is_file():
            raise FileNotFoundError(f"Missing workflow JSON: {wf_path}")
        shutil.copy2(wf_path, out / f"{slug}.json")

        z = staging / slug / "assets"
        z.mkdir(parents=True, exist_ok=True)
        copy_required_models_for_workflow(wf_path, source_models_dir, z)

        write_zip_from_dir(out / f"{slug}.workflow.zip", z)

    shutil.rmtree(staging)

    print("Wrote (models copied from source models dir):")
    for p in sorted(out.iterdir()):
        if p.is_file():
            print(f"  {p} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
