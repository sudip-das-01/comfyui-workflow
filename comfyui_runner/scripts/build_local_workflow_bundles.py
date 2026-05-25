#!/usr/bin/env python3
"""Build ``bundle.workflow.zip`` next to each ``examples/workflow_*/workflow.json``."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TESTS_INGEST_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "ingest_images"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from comfyui_runner.bundle_packaging import (  # noqa: E402
    copy_required_models_for_workflow,
    default_source_models_dir,
    write_zip_from_dir,
)
from comfyui_runner.paths import EXAMPLE_WORKFLOW_SLUGS, WORKFLOW_03_IMAGESTYLING, examples_root  # noqa: E402


def _ensure_rgb_png(path: Path, size: tuple[int, int], fill: tuple[int, int, int]) -> None:
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, fill).save(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--slug",
        action="append",
        metavar="WORKFLOW_XX_...",
        help=(
            "Build only this example folder (may be repeated), e.g. "
            "workflow_02_text2audio. Default: all in EXAMPLE_WORKFLOW_SLUGS."
        ),
    )
    parser.add_argument(
        "--examples-root",
        type=Path,
        default=examples_root(),
        help="Root containing workflow_* folders (default: repo examples/)",
    )
    parser.add_argument(
        "--source-models-dir",
        type=Path,
        default=default_source_models_dir(),
        help="Source ComfyUI models directory to copy bundled models from",
    )
    args = parser.parse_args()
    root = args.examples_root.resolve()
    source_models_dir = args.source_models_dir.resolve()
    if args.slug:
        slugs: tuple[str, ...] = tuple(args.slug)
        unknown = [s for s in slugs if s not in EXAMPLE_WORKFLOW_SLUGS]
        if unknown:
            parser.error(
                f"Unknown slug(s) {unknown!r}; expected one of {EXAMPLE_WORKFLOW_SLUGS}"
            )
    else:
        slugs = EXAMPLE_WORKFLOW_SLUGS
    staging = root / "_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    if WORKFLOW_03_IMAGESTYLING in slugs:
        wf03_dir = root / WORKFLOW_03_IMAGESTYLING
        sample_base = wf03_dir / "sample_base.png"
        wf03_assets = wf03_dir / "assets" / "img_01.jpg"
        if not wf03_assets.is_file():
            _ensure_rgb_png(sample_base, (720, 480), (40, 90, 120))
        _ensure_rgb_png(TESTS_INGEST_FIXTURES / "fixture_a.png", (720, 480), (120, 40, 80))
        _ensure_rgb_png(TESTS_INGEST_FIXTURES / "fixture_b.png", (720, 480), (80, 120, 40))

    for slug in slugs:
        wf_path = root / slug / "workflow.json"
        if not wf_path.is_file():
            raise FileNotFoundError(f"Missing workflow JSON: {wf_path}")
        out_dir = root / slug
        zip_out = out_dir / "bundle.workflow.zip"

        z = staging / slug / "assets"
        z.mkdir(parents=True, exist_ok=True)
        copy_required_models_for_workflow(wf_path, source_models_dir, z)

        write_zip_from_dir(zip_out, z)
        print(f"Wrote {zip_out} ({zip_out.stat().st_size} bytes)")

    shutil.rmtree(staging)


if __name__ == "__main__":
    main()
