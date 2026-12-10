#!/usr/bin/env bash
# Installs what deploying this sample from the jumpbox needs besides the block's tools (jumpbox-install-tools.sh), once,
# as root, during a Bastion session: Docker to build the images (the registry is private, ADR-0005), the .NET 10 SDK
# for the Bastion reaper, and uv for the console's dependencies.
# Usage, from the laptop: az vm run-command invoke -g <group> -n <jumpbox> --command-id RunShellScript \
#   --scripts @infra/scripts/jumpbox-install-build-tools.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
export HOME=/root

if command -v docker >/dev/null && command -v dotnet >/dev/null && command -v uv >/dev/null; then
  echo "Build tools already installed: $(docker --version), dotnet $(dotnet --version), $(uv --version)"
  exit 0
fi

apt-get update -q
apt-get install -y -q docker.io
systemctl enable --now docker
# Entra users are not in the docker group: each deployer runs, once, `sudo usermod -aG docker "$USER"` and signs in again.

# The .NET 10 SDK with Microsoft's installer, which does not depend on the distribution's packages.
curl -fsSL https://dot.net/v1/dotnet-install.sh | bash -s -- --channel 10.0 --install-dir /usr/share/dotnet
ln -sf /usr/share/dotnet/dotnet /usr/local/bin/dotnet

curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh

echo "Installed: $(docker --version), dotnet $(dotnet --version), $(uv --version)"
