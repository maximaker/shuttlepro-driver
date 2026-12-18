#!/bin/bash
# One-line install/update for macOS:
#   curl -fsSL https://raw.githubusercontent.com/maximaker/shuttlepro-driver/main/get.sh | bash
set -e
D="$HOME/shuttlepro"; mkdir -p "$D"; T=$(mktemp -d)
curl -fsSL https://github.com/maximaker/shuttlepro-driver/archive/refs/heads/main.zip -o "$T/s.zip"
unzip -q "$T/s.zip" -d "$T"; cp -R "$T/shuttlepro-driver-main/." "$D/"; rm -rf "$T"
bash "$D/install-mac.sh"
