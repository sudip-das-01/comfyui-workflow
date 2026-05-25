# Examples

Each workflow folder has **`workflow.json`**, **`prompts.csv`**, and **`bundle.workflow.zip`** after:

`python comfyui_runner/scripts/build_local_workflow_bundles.py`

**`bundle.workflow.zip`** for every example is a normal zip containing **`models/`** only (checkpoints). Workflow **03** also needs image files under **`assets/`** for the CSV; those are not packaged inside the zip.

| Folder | Notes |
|--------|--------|
| `workflow_01_text2img/` | txt2img + optional `negative` |
| `workflow_02_text2audio/` | txt2audio prompts only |
| `workflow_03_imagestyling/` | **`assets/`** + `base_image` / optional `mask` in CSV |

Pytest fixtures: **`tests/fixtures/ingest_images/`** (not under `examples/`).
