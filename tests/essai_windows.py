"""Sur un Atelier installé : les vrais programmes démarrent, la voix parle, et fermer brutalement la fenêtre arrête tout."""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

app = Path(sys.argv[1])
sys.path[:0] = [str(app), str(app / "conteur")]
os.environ["PATH"] = f"{app / 'python'};{os.environ['SystemRoot']}\\System32"
tmp = Path(tempfile.mkdtemp())
os.environ["VOIX_DIR"] = str(tmp / "voix")

import moteurs  # noqa: E402
import piper_local  # noqa: E402

print("mémoire :", moteurs.memoire(), "Go")
assert moteurs.memoire() > 1
for moteur in ("texte", "images"):
    exe = moteurs.installer_programme(tmp / "moteurs", "windows_amd64", moteur)
    r = subprocess.run([exe, "--list-devices"], capture_output=True, text=True, timeout=60)
    print(exe.name, r.returncode, r.stdout, r.stderr[-500:])
    assert r.returncode == 0

piper_local.dire("Bonjour, je suis la voix de l'Atelier.", "fr_FR-siwis-medium", 1.0, tmp / "voix.wav")
print("voix :", (tmp / "voix.wav").stat().st_size, "octets")
assert (tmp / "voix.wav").stat().st_size > 30_000
for nom in ("fr_FR-upmc-medium#jessica", "fr_FR-upmc-medium#pierre", "fr_FR-mls-medium#12", "fr_FR-tom-medium"):  # voix proposées pour les personnages
    piper_local.dire("Qui est là ?", nom, 1.0, tmp / "voix.wav")
    print("voix :", nom, (tmp / "voix.wav").stat().st_size, "octets")


def programmes():
    return subprocess.run(["tasklist"], capture_output=True, text=True).stdout.count("pocketbase.exe")


p = subprocess.Popen([sys.executable, str(app / "atelier.py"), "--sans-navigateur", "--fenetre", "--donnees", str(tmp / "d")], stdin=subprocess.DEVNULL)
for _ in range(240):
    time.sleep(1)
    try:
        urllib.request.urlopen("http://127.0.0.1:8100/api/atelier/etat", timeout=2).close()
        break
    except OSError:
        assert p.poll() is None, "l'Atelier s'est arrêté"
assert programmes() == 1
p.kill()  # comme la croix de la fenêtre
time.sleep(3)
assert programmes() == 0, "PocketBase tourne encore"
print("fermeture : rien ne reste en marche")
