#!/usr/bin/env bash
set -euo pipefail

workflow="${1:-}"
if [[ -z "${workflow}" ]]; then
  echo "Usage: $0 <1|2|3|workflow_01_text2img|workflow_02_text2audio|workflow_03_imagestyling> [main.py args...]" >&2
  exit 2
fi
shift

case "${workflow}" in
  1|01|workflow_01|workflow_01_text2img|text2img)
    workflow_dir="examples/workflow_01_text2img"
    ;;
  2|02|workflow_02|workflow_02_text2audio|text2audio)
    workflow_dir="examples/workflow_02_text2audio"
    ;;
  3|03|workflow_03|workflow_03_imagestyling|imagestyling|image_styling)
    workflow_dir="examples/workflow_03_imagestyling"
    ;;
  *)
    echo "Unknown workflow: ${workflow}" >&2
    exit 2
    ;;
esac

exec python main.py \
  --input-csv "${workflow_dir}/prompts.csv" \
  --workflow-json "${workflow_dir}/workflow.json" \
  --workflow-zip "${workflow_dir}/bundle.workflow.zip" \
  "$@"
