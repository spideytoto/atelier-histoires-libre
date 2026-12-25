"""Sur un Atelier installé (Mac) : les vrais programmes démarrent, la voix parle, l'icône ouvre l'Atelier, et fermer la fenêtre arrête tout.

    …/programme/python/bin/python3 tests/essai_mac.py
"""
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BASE = Path.home() / "Library/Application Support/AtelierHistoires"
app = BASE / "programme"
sys.path[:0] = [str(app), str(app / "conteur")]
tmp = Path(tempfile.mkdtemp())
os.environ["VOIX_DIR"] = str(tmp / "voix")

import moteurs  # noqa: E402
import piper_local  # noqa: E402

print("mémoire :", moteurs.memoire(), "Go")
assert moteurs.memoire() > 1
for moteur in ("texte", "images"):
    exe = moteurs.installer_programme(tmp / "moteurs", "darwin_arm64", moteur)
    r = subprocess.run([exe, "--list-devices"], capture_output=True, text=True, timeout=120)
    print(exe, r.returncode, r.stdout, r.stderr[-800:])
    assert r.returncode == 0
    if moteur == "texte":
        cartes = moteurs.lire_cartes(r.stdout + "\n" + r.stderr)
        print(cartes, moteurs.conseiller(moteurs.memoire(), cartes))
    else:
        assert "MTL" in r.stdout + r.stderr or "Metal" in r.stdout + r.stderr, "moteur d'images sans accélération"

piper_local.dire("Bonjour, je suis la voix de l'Atelier.", "fr_FR-siwis-medium", 1.0, tmp / "voix.wav")
assert (tmp / "voix.wav").stat().st_size > 30_000
subprocess.run([app / "programmes/ffmpeg", "-v", "error", "-i", tmp / "voix.wav", "-af", "loudnorm", "-c:a", "libmp3lame", "-b:a", "96k", tmp / "voix.mp3"], check=True)
print("voix :", (tmp / "voix.mp3").stat().st_size, "octets en mp3")


def trouver(motif: str) -> list[int]:
    return [int(p) for p in subprocess.run(["pgrep", "-f", motif], capture_output=True, text=True).stdout.split()]


# Comme un double-clic sur l'icône
appli = next(p for d in (Path("/Applications"), Path.home() / "Applications") if (p := d / "Atelier d'histoires.app").exists())
subprocess.run(["codesign", "--verify", "--verbose", appli], check=True)
subprocess.run(["open", appli], check=True)
for _ in range(120):
    time.sleep(1)
    try:
        urllib.request.urlopen("http://127.0.0.1:8100/api/atelier/etat", timeout=2).close()
        break
    except OSError:
        pass
else:
    raise SystemExit("l'icône n'a pas ouvert l'Atelier")
principal = trouver(str(app / "atelier.py"))
print("ouvert par l'icône :", principal)
assert principal and trouver("pocketbase")
os.kill(principal[0], signal.SIGHUP)  # comme la fermeture de la fenêtre
time.sleep(8)
assert not trouver("pocketbase") and not trouver(str(app)), "quelque chose tourne encore"
print("fermeture : rien ne reste en marche")
