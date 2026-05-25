#!/usr/bin/env bash
set -euo pipefail

if (( $# < 3 )); then
  {
    echo "Usage: $0 <prompts.csv> <workflow.json> <bundle.workflow.zip> [main.py args...]"
    echo
    echo "Paths must be visible inside the container, for example:"
    echo "  $0 /app/workflow/prompts.csv /app/workflow/workflow.json /app/workflow/bundle.workflow.zip"
  } >&2
  exit 2
fi

input_csv="$1"
workflow_json="$2"
workflow_zip="$3"
shift 3

missing=()
for path in "${input_csv}" "${workflow_json}" "${workflow_zip}"; do
  if [[ ! -f "${path}" ]]; then
    missing+=("${path}")
  fi
done

if (( ${#missing[@]} > 0 )); then
  {
    echo "Missing workflow input file(s):"
    printf '  - %s\n' "${missing[@]}"
    echo
    echo "Pass paths that exist inside the container. The default compose file mounts ./workflow at /app/workflow."
  } >&2
  exit 2
fi

exec python main.py \
  --input-csv "${input_csv}" \
  --workflow-json "${workflow_json}" \
  --workflow-zip "${workflow_zip}" \
  "$@"
