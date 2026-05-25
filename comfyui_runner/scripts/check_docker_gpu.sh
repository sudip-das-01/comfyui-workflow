#!/usr/bin/env bash
set -euo pipefail

if docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi >/dev/null 2>&1; then
  exit 0
fi

{
  echo "Docker cannot access the host GPU."
  echo
  echo "On this VM, Docker is installed via snap, which often cannot load libnvidia-ml.so.1"
  echo "even when nvidia-smi works on the host."
  echo
  echo "Fix (recommended): replace snap Docker with apt Docker, then reconfigure NVIDIA runtime:"
  echo "  sudo snap remove docker"
  echo "  sudo apt-get update"
  echo "  sudo apt-get install -y docker.io nvidia-container-toolkit"
  echo "  sudo nvidia-ctk runtime configure --runtime=docker"
  echo "  sudo systemctl enable --now docker"
  echo "  sudo usermod -aG docker \"\$USER\"   # log out/in after this"
  echo
  echo "Verify:"
  echo "  docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi"
} >&2

exit 1
