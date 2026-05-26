#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
image="${COMFY_RUNNER_IMAGE:-comfyui-workflow-runner:gpu}"

source "${repo_root}/comfyui_runner/scripts/docker_compose_env.sh"
"${repo_root}/comfyui_runner/scripts/prepare_docker_build_context.sh"

compose_cmd="$(bash "${repo_root}/comfyui_runner/scripts/docker_compose_cmd.sh")"
exec ${compose_cmd} -f "${repo_root}/docker-compose.build.yml" build runner
