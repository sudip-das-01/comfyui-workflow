#!/usr/bin/env bash
# Print the docker compose command available on this host.
set -euo pipefail

if docker compose version >/dev/null 2>&1; then
  echo "docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  echo "docker-compose"
else
  echo "docker compose or docker-compose not found" >&2
  exit 1
fi
