#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
image="${COMFY_RUNNER_IMAGE:-comfyui-workflow-runner:gpu}"

cd "${repo_root}"

if (( $# < 3 )); then
  {
    echo "Usage: $0 <prompts.csv> <workflow.json> <bundle.workflow.zip> [main.py args...]"
    echo
    echo "Builds the local GPU image (no Docker Hub), then runs the workflow in Docker."
    echo "Paths must be container paths, for example:"
    echo "  $0 /app/examples/workflow_01_text2img/prompts.csv \\"
    echo "     /app/examples/workflow_01_text2img/workflow.json \\"
    echo "     /app/examples/workflow_01_text2img/bundle.workflow.zip"
  } >&2
  exit 2
fi

bash "${repo_root}/comfyui_runner/scripts/docker_build.sh"

exec bash "${repo_root}/comfyui_runner/scripts/docker_compose_run.sh" \
  comfyui_runner/scripts/docker_run_bundle.sh \
  "$@"
