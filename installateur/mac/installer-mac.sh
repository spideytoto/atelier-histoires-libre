#!/bin/bash
# Installe ou met à jour l'Atelier d'histoires sur un Mac à puce Apple, pour la personne connectée, sans mot de passe.
# Mode d'emploi : https://github.com/spideytoto/atelier-histoires-libre/blob/main/docs/mac.md
#   DONNEES="/Volumes/Mon disque/Atelier"   où ranger les histoires et les modèles (retenu pour la suite)
VERSION="@VERSION@"
EMPREINTE="@EMPREINTE@"
ADRESSE="https://github.com/spideytoto/atelier-histoires-libre/releases/download/v$VERSION/Atelier-histoires-mac.tar.gz"

stop() { printf '\n%s\n' "$1" >&2; exit 1; }

principal() {
  set -euo pipefail
  [ "$(uname -s)" = Darwin ] || stop "Ce programme est pour les Mac."
  [ "$(sysctl -n hw.optional.arm64 2>/dev/null || true)" = 1 ] || stop "L'Atelier demande un Mac à puce Apple (M1 ou plus récent). Celui-ci a une puce Intel."
  [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || stop "L'Atelier demande macOS 14 (Sonoma) ou plus récent. Mets ton Mac à jour, puis recommence."

  BASE="$HOME/Library/Application Support/AtelierHistoires"
  mkdir -p "$BASE"
  if [ -z "${DONNEES:-}" ]; then
    DONNEES="$BASE/donnees"
    [ ! -f "$BASE/dossier-donnees.txt" ] || DONNEES="$(cat "$BASE/dossier-donnees.txt")"
  fi
  case "$DONNEES" in /*) ;; *) stop "DONNEES doit être un chemin complet, qui commence par /." ;; esac
  mkdir -p "$DONNEES" || stop "Impossible de créer le dossier $DONNEES."
  if pgrep -f "$BASE/programme/atelier.py" >/dev/null; then stop "L'Atelier est ouvert : ferme sa fenêtre, puis recommence."; fi

  TRAVAIL="$(mktemp -d "$BASE/installation.XXXXXX")"
  trap 'code=$?; rm -rf "$TRAVAIL"; exit $code' EXIT
  echo "Téléchargement de l'Atelier d'histoires ${VERSION}…"
  curl -fL --progress-bar --retry 3 "${ATELIER_ARCHIVE:-$ADRESSE}" -o "$TRAVAIL/atelier.tar.gz" || stop "Téléchargement impossible. Vérifie la connexion Internet et recommence."
  echo "$EMPREINTE  $TRAVAIL/atelier.tar.gz" | shasum -a 256 -c - >/dev/null 2>&1 || stop "Le fichier reçu n'est pas celui attendu : rien n'a été installé. Recommence."
  mkdir "$TRAVAIL/programme"
  tar xzf "$TRAVAIL/atelier.tar.gz" -C "$TRAVAIL/programme"

  # Le lanceur : ouvre une fenêtre de Terminal, qui est l'Atelier ; la fermer l'arrête
  cat > "$TRAVAIL/programme/Atelier d'histoires.command" <<'FIN'
#!/bin/bash
ICI="$(cd "$(dirname "$0")" && pwd)"
printf "\033]0;Atelier d'histoires\007"
clear
export PATH="$ICI/programmes:$PATH"
exec "$ICI/python/bin/python3" "$ICI/atelier.py" --fenetre --donnees "$(cat "$ICI/../dossier-donnees.txt")"
FIN
  chmod 755 "$TRAVAIL/programme/Atelier d'histoires.command"

  APP="$TRAVAIL/Atelier d'histoires.app"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  mv "$TRAVAIL/programme/atelier.icns" "$APP/Contents/Resources/"
  cat > "$APP/Contents/MacOS/ouvrir" <<'FIN'
#!/bin/bash
exec open -a Terminal "$HOME/Library/Application Support/AtelierHistoires/programme/Atelier d'histoires.command"
FIN
  chmod 755 "$APP/Contents/MacOS/ouvrir"
  cat > "$APP/Contents/Info.plist" <<FIN
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleExecutable</key><string>ouvrir</string>
  <key>CFBundleIconFile</key><string>atelier</string>
  <key>CFBundleIdentifier</key><string>io.github.spideytoto.atelier-histoires</string>
  <key>CFBundleName</key><string>Atelier d'histoires</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
</dict></plist>
FIN
  codesign --force --sign - "$APP" 2>/dev/null

  # Tout est prêt : on remplace l'ancienne version
  rm -rf "$BASE/programme"
  mv "$TRAVAIL/programme" "$BASE/programme"
  printf '%s\n' "$DONNEES" > "$BASE/dossier-donnees.txt"
  APPLIS=/Applications
  [ -w "$APPLIS" ] || APPLIS="$HOME/Applications"
  mkdir -p "$APPLIS"
  rm -rf "$APPLIS/Atelier d'histoires.app"
  mv "$APP" "$APPLIS/"

  printf '\nC’est installé : « Atelier d’histoires » est dans tes Applications.\nTes histoires et les modèles seront rangés dans %s\n' "$DONNEES"
  [ -n "${SANS_OUVRIR:-}" ] || open "$APPLIS/Atelier d'histoires.app"
}

principal "$@"
