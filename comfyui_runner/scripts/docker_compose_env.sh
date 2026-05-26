#!/usr/bin/env bash
# Pin compose client API to the local daemon when unset (snap docker-compose
# often speaks a newer API than apt/moby dockerd).
set -euo pipefail

if [[ -z "${DOCKER_API_VERSION:-}" ]]; then
  server_api="$(docker version --format '{{.Server.APIVersion}}' 2>/dev/null || true)"
  if [[ -n "${server_api}" ]]; then
    export DOCKER_API_VERSION="${server_api}"
  fi
fi
