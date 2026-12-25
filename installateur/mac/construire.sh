#!/bin/bash
# Fabrique installateur/mac/sortie : Atelier-histoires-mac.tar.gz et installer-mac.sh (lancé par GitHub, voir .github/workflows/mac.yml).
# Il faut : un Mac à puce Apple, les outils de développement d'Apple, cmake, et l'appli déjà construite (appli/dist).
#   installateur/mac/construire.sh [version] [sd-server déjà compilé]
set -euo pipefail
VERSION="${1:-0.0.0}"
ICI="$(cd "$(dirname "$0")" && pwd)"
RACINE="$(cd "$ICI/../.." && pwd)"
PAQUET="$ICI/paquet"
SORTIE="$ICI/sortie"
TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT
rm -rf "$PAQUET" "$SORTIE"
mkdir -p "$PAQUET/programmes" "$PAQUET/appli" "$SORTIE"

prendre() { # adresse, SHA-256, fichier
  curl -fsSL --retry 3 "$1" -o "$3"
  echo "$2  $3" | shasum -a 256 -c - >/dev/null || { echo "Fichier inattendu : $1" >&2; exit 1; }
}

# Python, copié tel quel : rien à installer chez la personne
prendre "https://github.com/astral-sh/python-build-standalone/releases/download/20261026/cpython-3.13.18%2B20261026-aarch64-apple-darwin-install_only_stripped.tar.gz" 8392b6ea51d94391befb2c31ebe75463f045d0b69dfcf5e1bb3234e1f5fa3405 "$TRAVAIL/python.tar.gz"
tar xzf "$TRAVAIL/python.tar.gz" -C "$PAQUET"
"$PAQUET/python/bin/python3" -m pip install --disable-pip-version-check --no-cache-dir -r "$RACINE/requirements.txt"

# ffmpeg : le programme contenu dans le paquet Python imageio-ffmpeg
"$PAQUET/python/bin/python3" -m pip download --disable-pip-version-check --no-deps -d "$TRAVAIL" imageio-ffmpeg==0.8.2
unzip -q "$TRAVAIL"/imageio_ffmpeg-*.whl -d "$TRAVAIL/ffmpeg"
cp "$TRAVAIL"/ffmpeg/imageio_ffmpeg/binaries/ffmpeg-macos-* "$PAQUET/programmes/ffmpeg"
chmod 755 "$PAQUET/programmes/ffmpeg"

# Moteur d'images : la version officielle pour Mac n'utilise pas la puce graphique, on la compile donc avec Metal
if [ -n "${2:-}" ]; then
  cp "$2" "$(dirname "$2")/LICENCE-stable-diffusion.cpp" "$PAQUET/programmes/"
else
  "$ICI/compiler-images.sh" "$PAQUET/programmes/sd-server"
fi

# L'Atelier
for d in base conteur docs images; do cp -R "$RACINE/$d" "$PAQUET/$d"; done
cp -R "$RACINE/appli/dist" "$PAQUET/appli/dist"
cp "$RACINE/atelier.py" "$RACINE/moteurs.py" "$RACINE/README.md" "$RACINE/LICENSE" "$PAQUET"

# L'icône
mkdir "$TRAVAIL/atelier.iconset"
for t in 16 32 128 256 512; do
  sips -z $t $t "$RACINE/appli/public/icon-512.png" --out "$TRAVAIL/atelier.iconset/icon_${t}x${t}.png" >/dev/null
done
iconutil -c icns "$TRAVAIL/atelier.iconset" -o "$PAQUET/atelier.icns"

find "$PAQUET" -name __pycache__ -type d -prune -exec rm -rf {} +
"$PAQUET/python/bin/python3" -m compileall -q "$PAQUET" >/dev/null || true
tar czf "$SORTIE/Atelier-histoires-mac.tar.gz" -C "$PAQUET" .
EMPREINTE="$(shasum -a 256 "$SORTIE/Atelier-histoires-mac.tar.gz" | cut -d' ' -f1)"
sed -e "s/@VERSION@/$VERSION/" -e "s/@EMPREINTE@/$EMPREINTE/" "$ICI/installer-mac.sh" > "$SORTIE/installer-mac.sh"
ls -lh "$SORTIE"
