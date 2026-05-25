#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
context_dir="${repo_root}/docker/build-context"

rm -rf "${context_dir}"
mkdir -p "${context_dir}"

cp "${repo_root}/main.py" "${repo_root}/requirements.txt" "${context_dir}/"
cp -a "${repo_root}/comfyui_runner" "${context_dir}/"

echo "Prepared Docker build context: ${context_dir}"
