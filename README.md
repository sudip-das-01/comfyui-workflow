# ComfyUI workflow runner

Python package **`comfyui_runner/`**. Run jobs with **`main.py`** (prompt CSV + workflow bundle). ComfyUI is resolved automatically: **`../ComfyUI`** (next to the repo folder) or **`./ComfyUI`** inside this repo—whichever contains `main.py` first. Not under `vendor/`. Use conda **`ostrichml`**. `bash comfyui_runner/scripts/bootstrap_comfyui.sh` clones to **`../ComfyUI`**. Override: `export COMFYUI_REPO=/path/to/ComfyUI`.

| # | Folder | CSV | Output |
|---|--------|-----|--------|
| 01 | `examples/workflow_01_text2img/` | `prompts.csv` | PNG |
| 02 | `examples/workflow_02_text2audio/` | `prompts.csv` | MP3 |
| 03 | `examples/workflow_03_imagestyling/` | `prompts.csv` + `assets/img_01.jpg` … `img_03.jpg` | PNG |

Each job writes under **`jobs/<job_id>/`**: **`output/`** (renders + `output.csv`), **`work/`** (extracted bundle, `submitted/` copies of your JSON + zip, patched workflow, logs), **`input/`**, **`meta.json`**.

**Readme / doc files in bundles:** The runner never generates them. If a `bundle.workflow.zip` still contains `README.txt`, `README.md`, a `README/` folder, etc., those members are **skipped** on extract and are not copied into `input/`. To remove them from the archive entirely, rebuild the zip without those entries (or delete them before zipping).

**Scripts (what you actually need)**  
- **`build_local_workflow_bundles.py`** — required to build **`bundle.workflow.zip`** for the three examples.  
- **`bootstrap_comfyui.sh`** — one-time ComfyUI clone into **`../ComfyUI`**.

**Optional scripts** (safe to ignore for normal runs):  
- **`package_workflow_bundles_volume.py`** — only if you copy bundles to another disk/path.

**Setup**

```bash
cd "/path/to/comfyui-workflow-repo"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate ostrichml
pip install -r requirements.txt
pip install -r ../ComfyUI/requirements.txt
```

**Build asset zips**

```bash
python comfyui_runner/scripts/build_local_workflow_bundles.py --source-models-dir "/path/to/ComfyUI/models"
```

**Docker (GPU)**

The Docker setup is GPU-first and expects the NVIDIA Container Toolkit on the host. The image contains this runner, a ComfyUI checkout at **`/opt/ComfyUI`**, and a conda env named **`ostrichml`**. Large workflow bundles and generated jobs are **not** baked into the image; `docker-compose.yml` mounts them from the host.

```bash
mkdir -p jobs runtime
docker compose build runner
```

Run the bundled examples:

```bash
docker compose run --rm runner comfyui_runner/scripts/docker_run_workflow.sh 1
docker compose run --rm runner comfyui_runner/scripts/docker_run_workflow.sh 2
docker compose run --rm runner comfyui_runner/scripts/docker_run_workflow.sh 3
```

The helper accepts the same extra flags as `main.py`, for example:

```bash
docker compose run --rm runner comfyui_runner/scripts/docker_run_workflow.sh 1 -v
```

Equivalent explicit command:

```bash
docker compose run --rm runner python main.py \
  --input-csv examples/workflow_01_text2img/prompts.csv \
  --workflow-json examples/workflow_01_text2img/workflow.json \
  --workflow-zip examples/workflow_01_text2img/bundle.workflow.zip
```

Mounted paths:

- `./examples:/app/examples:ro` supplies `workflow.json`, `prompts.csv`, `bundle.workflow.zip`, and workflow 03 `assets/`.
- `./jobs:/app/jobs` receives job outputs and extracted per-job model files.
- `./runtime:/app/runtime` is scratch space for any runtime use.

Validation:

```bash
docker compose config
docker compose run --rm runner python -c "import torch; print(torch.cuda.is_available())"
```

Workflow **03** still reads `base_image` / `mask` files from `examples/workflow_03_imagestyling/assets/`. Keep the whole `examples/` tree mounted. Each run extracts checkpoints from the mounted zip into `jobs/<job_id>/work/models/`, so keep enough free disk for the zip plus extracted checkpoint files.

**Run**

```bash
python main.py \
  --input-csv examples/workflow_01_text2img/prompts.csv \
  --workflow-json examples/workflow_01_text2img/workflow.json \
  --workflow-zip examples/workflow_01_text2img/bundle.workflow.zip

python main.py \
  --input-csv examples/workflow_02_text2audio/prompts.csv \
  --workflow-json examples/workflow_02_text2audio/workflow.json \
  --workflow-zip examples/workflow_02_text2audio/bundle.workflow.zip

python main.py \
  --input-csv examples/workflow_03_imagestyling/prompts.csv \
  --workflow-json examples/workflow_03_imagestyling/workflow.json \
  --workflow-zip examples/workflow_03_imagestyling/bundle.workflow.zip
```

Workflow **03**: CSV column **`base_image`** lists filenames under **`assets/`** (e.g. `img_01.jpg`). Optional **`mask`** column; omit **`mask`** for an auto-generated mask. **`bundle.workflow.zip`** is **models only** (same layout as workflows 01 and 02); images are **not** in the zip and are read from **`assets/`** at job time.

**Flags:** `-v`, `-q`, `--negative-column ""`. **Exit:** `0` / `1` / `2`.

**Disk space:** Large bundles are **not** fully copied into each job by default: `work/submitted/bundle.zip` is a **symlink** to your `--workflow-zip` path (unzip still extracts checkpoints under `work/models/`, which needs free space). For a fully self-contained job folder, set **`COMFY_JOB_COPY_BUNDLE_ZIP=1`** (requires enough space to copy the whole zip).

**Package bundles:** `python comfyui_runner/scripts/package_workflow_bundles_volume.py --output-dir /path/to/out`

**Tests:** `pytest tests/`
