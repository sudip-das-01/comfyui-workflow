#!/usr/bin/env bash
# One-time: clone upstream ComfyUI into <parent-of-repo>/ComfyUI (sibling of the repo folder).
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PARENT="$(cd "${REPO_ROOT}/.." && pwd)"
TARGET="${PARENT}/ComfyUI"

if [[ -f "${TARGET}/main.py" ]]; then
  echo "ComfyUI already present: ${TARGET}"
  exit 0
fi

git clone https://github.com/comfyanonymous/ComfyUI.git "${TARGET}"
echo "Cloned to ${TARGET}"
echo "Next: conda activate ostrichml && pip install -r ${TARGET}/requirements.txt"
