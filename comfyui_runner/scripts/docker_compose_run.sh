#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
image="${COMFY_RUNNER_IMAGE:-comfyui-workflow-runner:gpu}"

source "${repo_root}/comfyui_runner/scripts/docker_compose_env.sh"
cd "${repo_root}"

if ! docker image inspect "${image}" >/dev/null 2>&1; then
  {
    echo "Local image not found: ${image}"
    echo "Build it first (does not use Docker Hub):"
    echo "  bash comfyui_runner/scripts/docker_build.sh"
  } >&2
  exit 2
fi

if [[ "${COMFY_SKIP_GPU_CHECK:-0}" != "1" ]]; then
  bash "${repo_root}/comfyui_runner/scripts/check_docker_gpu.sh"
fi

compose_cmd="$(bash "${repo_root}/comfyui_runner/scripts/docker_compose_cmd.sh")"
exec ${compose_cmd} run --rm runner "$@"
