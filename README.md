# ComfyUI workflow runner

Python package **`comfyui_runner/`**. Run jobs with **`main.py`** (prompt CSV + workflow bundle). ComfyUI is resolved automatically: **`../ComfyUI`** (next to the repo folder) or **`./ComfyUI`** inside this repo—whichever contains `main.py` first. Not under `vendor/`. Use conda **`ostrichml`**. `bash comfyui_runner/scripts/bootstrap_comfyui.sh` clones to **`../ComfyUI`**. Override: `export COMFYUI_REPO=/path/to/ComfyUI`.

**Quick Docker run commands**

Use **`docker compose`** (plugin) or **`docker-compose`** (standalone). The helper scripts pick whichever is installed.

**Single command** — build the local image and run (from repo root; no Docker Hub; no `.cursor/` in build context):

```bash
cd "/path/to/comfyui-workflow-repo"

bash comfyui_runner/scripts/docker_build_and_run.sh \
  /app/examples/workflow_01_text2img/prompts.csv \
  /app/examples/workflow_01_text2img/workflow.json \
  /app/examples/workflow_01_text2img/bundle.workflow.zip

bash comfyui_runner/scripts/docker_build_and_run.sh \
  /app/examples/workflow_02_text2audio/prompts.csv \
  /app/examples/workflow_02_text2audio/workflow.json \
  /app/examples/workflow_02_text2audio/bundle.workflow.zip

bash comfyui_runner/scripts/docker_build_and_run.sh \
  /app/examples/workflow_03_imagestyling/prompts.csv \
  /app/examples/workflow_03_imagestyling/workflow.json \
  /app/examples/workflow_03_imagestyling/bundle.workflow.zip
```

Or build once, then run many times:

```bash
bash comfyui_runner/scripts/docker_build.sh
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_bundle.sh \
  /app/examples/workflow_01_text2img/prompts.csv \
  /app/examples/workflow_01_text2img/workflow.json \
  /app/examples/workflow_01_text2img/bundle.workflow.zip
```

| # | Folder | CSV | Output |
|---|--------|-----|--------|
| 01 | `examples/workflow_01_text2img/` | `prompts.csv` | PNG |
| 02 | `examples/workflow_02_text2audio/` | `prompts.csv` | MP3 |
| 03 | `examples/workflow_03_imagestyling/` | `prompts.csv` + `assets/img_01.jpg` … `img_03.jpg` | PNG |

**Job folder structure (text2image)**

Each run creates a folder under **`jobs/<job_id>/`**:

```text
repo/
└── jobs/
    └── <job_id>/
        ├── meta.json
        │
        ├── input/
        │   └── input.csv
        │
        ├── output/
        │   ├── output.csv
        │   ├── img_01.png
        │   ├── img_02.png
        │   ├── img_03.png
        │   └── img_04.png
        │
        └── workflow/
            ├── prompts.csv
            ├── workflow.json
            └── bundle.workflow.zip
```

| Folder | Contents |
|--------|----------|
| `input/` | `input.csv` — prompts used for the run |
| `output/` | `output.csv` + one `img_XX.png` per row |
| `workflow/` | CLI inputs (original basenames: prompts CSV, workflow JSON, bundle zip), extracted `models/`, patched JSON, and Comfy row logs |

Example tree names (`prompts.csv`, `bundle.workflow.zip`) match the bundled examples; custom CLI paths keep their basenames in `workflow/`.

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

Run from the **repo root** (where `docker-compose.yml` lives), not from `examples/`:

```bash
cd "/path/to/comfyui-workflow-repo"
mkdir -p workflow jobs runtime
bash comfyui_runner/scripts/docker_build.sh
```

**How Docker is wired**

| File | Purpose |
|------|---------|
| `docker-compose.yml` | **Run only** — `pull_policy: never` (no Docker Hub pull, no build on `run`) |
| `docker-compose.build.yml` | **Build only** — context is `docker/build-context/` (runner files only) |
| `docker_build.sh` | Prepares context, then builds the local image |
| `docker_build_and_run.sh` | **Build + run** in one command |
| `docker_compose_run.sh` | Runs a workflow; errors if the image was not built first |

The image is **never** pulled from Docker Hub. The build context **never** includes `.cursor/` or other home IDE paths — only `main.py`, `requirements.txt`, and `comfyui_runner/` copied into `docker/build-context/`.

`CondaToSNonInteractiveError` during build is handled in the Dockerfile (`conda tos accept` for Anaconda default channels).

**GPU runtime error** (`nvidia-container-cli: ... libnvidia-ml.so.1`): the image built successfully, but Docker cannot pass the GPU into containers. On this VM that usually means **Docker was installed via snap**. Replace it with apt Docker:

```bash
sudo snap remove docker
sudo apt-get update
sudo apt-get install -y docker.io nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"   # then log out and back in
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
```

Then rerun your workflow command. Preflight check: `bash comfyui_runner/scripts/check_docker_gpu.sh`

Run your own workflow by putting the files under **`./workflow`** on the host and passing their container paths to the Docker helper. The default compose file mounts **`./workflow`** as **`/app/workflow`**:

```text
workflow/
  bundle.workflow.zip
  prompts.csv
  workflow.json
```

Path mapping:

```text
./workflow/prompts.csv          -> /app/workflow/prompts.csv
./workflow/workflow.json        -> /app/workflow/workflow.json
./workflow/bundle.workflow.zip  -> /app/workflow/bundle.workflow.zip
```

Then pass the three files separately:

```bash
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_bundle.sh \
  /app/workflow/prompts.csv \
  /app/workflow/workflow.json \
  /app/workflow/bundle.workflow.zip
```

If your files use different names:

```bash
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_bundle.sh \
  /app/workflow/my-prompts.csv \
  /app/workflow/my-workflow.json \
  /app/workflow/my-bundle.zip
```

Run the bundled examples:

```bash
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_workflow.sh 1
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_workflow.sh 2
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_workflow.sh 3
```

The helper accepts the same extra flags as `main.py`, for example:

```bash
bash comfyui_runner/scripts/docker_compose_run.sh comfyui_runner/scripts/docker_run_workflow.sh 1 -v
```

Mounted paths:

- `./examples:/app/examples:ro` supplies `workflow.json`, `prompts.csv`, `bundle.workflow.zip`, and workflow 03 `assets/`.
- `./workflow:/app/workflow:ro` supplies your own `workflow.json`, `prompts.csv`, and `bundle.workflow.zip`.
- `./jobs:/app/jobs` receives job outputs and extracted per-job model files.
- `./runtime:/app/runtime` is scratch space for any runtime use.

Validation:

```bash
docker-compose config
bash comfyui_runner/scripts/docker_compose_run.sh python -c "import torch; print(torch.cuda.is_available())"
```

Workflow **03** still reads `base_image` / `mask` files from `examples/workflow_03_imagestyling/assets/`. Keep the whole `examples/` tree mounted. Each run extracts checkpoints from the mounted zip into `jobs/<job_id>/workflow/models/`, so keep enough free disk for the zip plus extracted checkpoint files.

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

**Disk space:** Large bundles are **not** fully copied into each job by default: the zip under `workflow/` (same basename as `--workflow-zip`) is a **symlink** to your source path (unzip still extracts checkpoints under `workflow/models/`, which needs free space). For a fully self-contained job folder, set **`COMFY_JOB_COPY_BUNDLE_ZIP=1`** (requires enough space to copy the whole zip).

**Package bundles:** `python comfyui_runner/scripts/package_workflow_bundles_volume.py --output-dir /path/to/out`

**Tests:** `pytest tests/`

## Reference host environment (Azure GPU VM)

Versions below are from the VM where this repo was validated. New VMs do not need identical versions, but GPU Docker runs require a working NVIDIA driver, Docker, and **NVIDIA Container Toolkit** with the runtime configured.

| Component | Version / value |
|-----------|-----------------|
| OS | Ubuntu 22.04.5 LTS |
| Kernel | 6.8.0-1029-azure |
| GPU | Tesla T4 |
| NVIDIA driver | 535.230.02 |
| Host CUDA (driver report) | 12.2 |
| `libnvidia-ml.so.1` | `/lib/x86_64-linux-gnu/libnvidia-ml.so.1` |
| NVIDIA Container Toolkit | 1.17.8-1 (`nvidia-container-cli` 1.17.8) |
| Docker (daemon + client) | 24.0.9-1 (`moby-cli`, apt) |
| Docker API | 1.43 |
| containerd | 1.7.27-1 |
| runc | 1.1.15-1 |
| Docker Compose | v5.1.1 (`/snap/bin/docker-compose`, snap) |
| Docker NVIDIA runtime | configured in `/etc/docker/daemon.json` |

**One-time GPU Docker setup on a new VM**

```bash
sudo apt-get update
sudo apt-get install -y docker.io nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"   # log out/in after this
docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi
bash comfyui_runner/scripts/check_docker_gpu.sh
```

**Compose API mismatch:** if `docker-compose` (especially from snap) is newer than the Docker daemon, builds can fail with `client version 1.52 is too new. Maximum supported API version is 1.43`. The helper scripts source `comfyui_runner/scripts/docker_compose_env.sh`, which sets `DOCKER_API_VERSION` to the daemon’s API version automatically. Prefer apt/moby Docker over snap Docker on GPU VMs.

**Docker image base (built by this repo):** `nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04`

