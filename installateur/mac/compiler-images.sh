#!/bin/bash
# Compile sd-server (stable-diffusion.cpp) avec l'accélération graphique des Mac : compiler-images.sh fichier-de-sortie
# Même version que les autres systèmes : « SD » dans moteurs.py.
set -euo pipefail
RACINE="$(cd "$(dirname "$0")/../.." && pwd)"
COMMIT="$(sed -n 's/^LLAMA, SD = .*-\([0-9a-f]*\)"$/\1/p' "$RACINE/moteurs.py")"
D="$(mktemp -d)"
trap 'rm -rf "$D"' EXIT
git clone -q https://github.com/leejet/stable-diffusion.cpp "$D/sd"
git -C "$D/sd" checkout -q "$COMMIT"
git -C "$D/sd" submodule update -q --init --recursive
export MACOSX_DEPLOYMENT_TARGET=14.0
cmake -S "$D/sd" -B "$D/b" -DCMAKE_BUILD_TYPE=Release -DSD_METAL=ON -DGGML_NATIVE=OFF -DBUILD_SHARED_LIBS=OFF >/dev/null
cmake --build "$D/b" -j "$(sysctl -n hw.ncpu)" --target sd-server
cp "$(find "$D/b" -name sd-server -type f)" "$1"
cp "$D/sd/LICENSE" "$(dirname "$1")/LICENCE-stable-diffusion.cpp"
