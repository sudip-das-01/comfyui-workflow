# syntax=docker/dockerfile:1

FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04

ARG DEBIAN_FRONTEND=noninteractive
ARG PYTHON_VERSION=3.11
ARG COMFYUI_REF=master
ARG PYTORCH_INDEX_URL=https://download.pytorch.org/whl/cu124

ENV CONDA_DIR=/opt/conda \
    COMFYUI_REPO=/opt/ComfyUI \
    JOBS_ROOT=/app/jobs \
    MAX_UPLOAD_MB=20480 \
    NVIDIA_VISIBLE_DEVICES=all \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility \
    PATH=/opt/conda/bin:$PATH \
    PIP_NO_CACHE_DIR=1 \
    PYTHONUNBUFFERED=1

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        ffmpeg \
        git \
        libgl1 \
        libglib2.0-0 \
        libsndfile1 \
        tini \
    && rm -rf /var/lib/apt/lists/*

RUN arch="$(uname -m)" \
    && case "${arch}" in \
        x86_64) miniconda_arch="x86_64" ;; \
        aarch64) miniconda_arch="aarch64" ;; \
        *) echo "Unsupported architecture: ${arch}" >&2; exit 1 ;; \
    esac \
    && curl -fsSL "https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-${miniconda_arch}.sh" -o /tmp/miniconda.sh \
    && bash /tmp/miniconda.sh -b -p "${CONDA_DIR}" \
    && rm /tmp/miniconda.sh \
    && "${CONDA_DIR}/bin/conda" tos accept --override-channels --channel https://repo.anaconda.com/pkgs/main \
    && "${CONDA_DIR}/bin/conda" tos accept --override-channels --channel https://repo.anaconda.com/pkgs/r \
    && CONDA_DEFAULT_ENV= CONDA_SHLVL=0 "${CONDA_DIR}/bin/conda" create -y -n ostrichml "python=${PYTHON_VERSION}" pip \
    && CONDA_DEFAULT_ENV= CONDA_SHLVL=0 "${CONDA_DIR}/bin/conda" clean -afy

ENV CONDA_DEFAULT_ENV=ostrichml \
    PATH=/opt/conda/envs/ostrichml/bin:/opt/conda/bin:$PATH

RUN git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git "${COMFYUI_REPO}" \
    && if [[ "${COMFYUI_REF}" != "master" ]]; then \
        cd "${COMFYUI_REPO}" \
        && git fetch --depth 1 origin "${COMFYUI_REF}" \
        && git checkout FETCH_HEAD; \
    fi

WORKDIR /app

COPY requirements.txt /tmp/runner-requirements.txt

RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install \
        torch==2.6.0 \
        torchvision==0.21.0 \
        torchaudio==2.6.0 \
        --index-url "${PYTORCH_INDEX_URL}" \
    && python -m pip install -r "${COMFYUI_REPO}/requirements.txt" \
    && python -m pip install -r /tmp/runner-requirements.txt

COPY . /app

RUN mkdir -p /app/jobs /app/runtime \
    && chmod +x /app/comfyui_runner/scripts/docker_run_workflow.sh \
    && chmod +x /app/comfyui_runner/scripts/docker_run_bundle.sh \
    && chmod +x /app/comfyui_runner/scripts/prepare_docker_build_context.sh \
    && chmod +x /app/comfyui_runner/scripts/docker_build.sh \
    && chmod +x /app/comfyui_runner/scripts/docker_compose_run.sh \
    && chmod +x /app/comfyui_runner/scripts/docker_build_and_run.sh

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "main.py", "--help"]
