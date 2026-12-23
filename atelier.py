#!/usr/bin/env python3
"""Lance l'Atelier d'histoires sur un seul ordinateur : python atelier.py

- démarre PocketBase (la base de données, téléchargée au premier lancement), le conteur et la file d'images ;
- sert l'appli et relaie, à la même adresse : /api/ → PocketBase, /conteur/, /images/, /llm/ ;
- arrête tout proprement avec Ctrl+C.

Les réglages sont dans reglages.json (créé au premier lancement, voir docs/reglages.md).
Bibliothèque standard uniquement, sauf Piper pour les voix (pip install -r requirements.txt).
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import io
import json
import mimetypes
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RACINE = Path(__file__).resolve().parent
SITE = RACINE / "appli" / "dist"

POCKETBASE = "0.40.6"
EMPREINTES = {  # checksums.txt de la version ci-dessus
    "windows_amd64": "33a2a1d255cadded77346fc7f5de37dca21ba4bad0d9cae0235a50b3b703d6d9",
    "windows_arm64": "7ca50a72b768965f0da194b907d2a1e8865e614cdbebb27fa64ca7ff1d7f5182",
    "linux_amd64": "0e1f609158ed945f809f8a02ae012aa0427129c66ebb63c1aee76f2c0309373f",
    "linux_arm64": "d22c66ceb67ca92b7d767f36d826e848a276bcfa3c197ead20bf87c42208984f",
    "darwin_amd64": "970464cfdb8faf0ad57e0b6b806fd85e81f99cb78000a1c9f78cdcb1b36d4b7a",
    "darwin_arm64": "7f2f7544e9ee5994ab69f84b22a4ab9a3bcfed58c1dad7206d05ebeb753f968b",
}

DEFAUTS = {
    "adresse": "127.0.0.1",
    "port": 8100,
    "texte_url": "http://127.0.0.1:8080",
    "images_moteur": "sdcpp",
    "images_url": "",
    "voix": "fr_FR-siwis-medium",
    "piper_url": "",
    "stores": "",
    "github_jeton": "",
}


def lire_reglages(donnees: Path) -> dict:
    """reglages.json complété par les défauts ; les variables ATELIER_<NOM> passent devant (Docker)."""
    f = donnees / "reglages.json"
    if f.is_file():
        try:
            perso = json.loads(f.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            raise SystemExit(f"{f} est mal écrit ({e}). Corrige-le, ou efface-le pour repartir des réglages d'origine.") from None
    else:
        perso = {}
        f.write_text(json.dumps(DEFAUTS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    r = {**DEFAUTS, **perso}
    for cle in DEFAUTS:
        r[cle] = os.environ.get("ATELIER_" + cle.upper(), r[cle])
    r["port"] = int(r["port"])
    return r


# ---------- PocketBase ----------
def systeme() -> str:
    nom = {"Windows": "windows", "Linux": "linux", "Darwin": "darwin"}.get(platform.system(), "?")
    arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"
    return f"{nom}_{arch}"


def pocketbase(donnees: Path) -> Path:
    """Le programme PocketBase de la bonne version, téléchargé et vérifié si besoin."""
    exe = donnees / "moteurs" / f"pocketbase-{POCKETBASE}" / ("pocketbase.exe" if os.name == "nt" else "pocketbase")
    if exe.is_file():
        return exe
    s = systeme()
    if s not in EMPREINTES:
        raise SystemExit(f"Système non géré : {platform.system()} {platform.machine()}")
    url = f"https://github.com/pocketbase/pocketbase/releases/download/v{POCKETBASE}/pocketbase_{POCKETBASE}_{s}.zip"
    print("Téléchargement de PocketBase (environ 12 Mo)…", flush=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read()
    except OSError as e:
        raise SystemExit(f"Téléchargement impossible ({e}). Vérifie la connexion Internet et relance.") from None
    if hashlib.sha256(data).hexdigest() != EMPREINTES[s]:
        raise SystemExit("Le fichier PocketBase reçu n'est pas celui attendu : rien n'a été installé. Relance.")
    exe.parent.mkdir(parents=True, exist_ok=True)
    tmp = exe.with_suffix(".tmp")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        tmp.write_bytes(z.read(exe.name))
    tmp.chmod(0o755)
    tmp.replace(exe)
    return exe


# ---------- programmes lancés ----------
class Programmes:
    def __init__(self) -> None:
        self.liste: list[tuple[str, subprocess.Popen]] = []
        self.arret = threading.Event()

    def lancer(self, nom: str, commande: list, journal: Path, env: dict | None = None) -> None:
        journal.parent.mkdir(parents=True, exist_ok=True)
        f = open(journal, "ab")  # noqa: SIM115 - gardé ouvert par le programme lancé
        p = subprocess.Popen([str(c) for c in commande], stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env={**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1", **(env or {})}, cwd=RACINE)
        f.close()
        self.liste.append((nom, p))
        threading.Thread(target=self._surveiller, args=(nom, p, journal), daemon=True).start()

    def _surveiller(self, nom: str, p: subprocess.Popen, journal: Path) -> None:
        code = p.wait()
        if not self.arret.is_set():
            print(f"⚠ {nom} s'est arrêté (code {code}). Détails : {journal}", flush=True)

    def tout_arreter(self) -> None:
        self.arret.set()
        for _, p in reversed(self.liste):
            if p.poll() is None:
                p.terminate()
        for _, p in self.liste:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()


def attendre(url: str, secondes: int = 60) -> bool:
    fin = time.monotonic() + secondes
    while time.monotonic() < fin:
        try:
            with urllib.request.urlopen(url, timeout=3):
                return True
        except OSError:
            time.sleep(0.3)
    return False


# ---------- relais ----------
HOTES_LOCAUX = {"localhost", "127.0.0.1", "::1"}
SAUT = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authorization", "proxy-authenticate"}


class Relais(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 1000
    pb = conteur = images = texte = ""
    local = True

    def log_message(self, *a):
        pass

    def _erreur(self, code: int, message: str) -> None:
        corps = json.dumps({"error": message}, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(corps)
        self.close_connection = True

    def _connecte(self) -> bool:
        req = urllib.request.Request(self.pb + "/api/atelier/acces", headers={"Authorization": self.headers.get("Authorization", "")})
        try:
            with urllib.request.urlopen(req, timeout=10):
                return True
        except urllib.error.HTTPError:
            self._erreur(401, "Connecte-toi avec ton code.")
        except OSError:
            self._erreur(503, "La base de données ne répond pas.")
        return False

    def _relayer(self, base: str, chemin: str, garder_jeton: bool = True, attente: int = 900) -> None:
        if not base:
            return self._erreur(503, "Ce moteur n'est pas réglé (reglages.json).")
        u = urllib.parse.urlparse(base)
        entetes = {k: v for k, v in self.headers.items() if k.lower() not in SAUT | {"host", "cookie", "accept-encoding"}}
        if not garder_jeton:
            entetes.pop("Authorization", None)
            entetes.pop("authorization", None)
        n = int(self.headers.get("Content-Length") or 0)
        classe = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        c = classe(u.netloc, timeout=attente)
        commence = False
        try:
            c.putrequest(self.command, u.path.rstrip("/") + chemin, skip_accept_encoding=True)
            for k, v in entetes.items():
                c.putheader(k, v)
            c.endheaders()
            while n > 0:
                bloc = self.rfile.read(min(n, 65536))
                if not bloc:
                    raise OSError("envoi interrompu")
                c.send(bloc)
                n -= len(bloc)
            r = c.getresponse()
            commence = True
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in SAUT | {"server", "date"}:
                    self.send_header(k, v)
            sans_corps = r.status in (204, 304) or self.command == "HEAD"
            if r.getheader("Content-Length") is None and not sans_corps:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            while not sans_corps and (bloc := r.read1(65536)):
                self.wfile.write(bloc)
        except (OSError, http.client.HTTPException) as e:
            self.close_connection = True
            if not commence:
                self._erreur(502, f"Ce moteur ne répond pas ({e}). Est-il démarré ?")
        finally:
            c.close()

    def _fichier(self) -> None:
        chemin = urllib.parse.unquote(urllib.parse.urlparse(self.path).path).lstrip("/")
        f = (SITE / chemin).resolve()
        if not f.is_relative_to(SITE) or not f.is_file():
            if chemin.startswith("assets/"):
                return self._erreur(404, "Introuvable")
            f = SITE / "index.html"
        if not f.is_file():
            return self._erreur(500, "L'appli n'est pas construite : cd appli, npm ci, npm run build.")
        data = f.read_bytes()
        # Types donnés ici : sous Windows, la base de registre peut en renvoyer de faux pour .js
        types = {".js": "text/javascript", ".css": "text/css", ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml",
                 ".webmanifest": "application/manifest+json"}
        self.send_response(200)
        self.send_header("Content-Type", types.get(f.suffix) or mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=31536000, immutable" if chemin.startswith("assets/") else "no-cache")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def traiter(self) -> None:
        # Appli réservée à ce PC : une page web piégée ne doit pas pouvoir s'y adresser sous un autre nom
        hote = urllib.parse.urlparse("//" + self.headers.get("Host", "")).hostname or ""
        if self.local and hote not in HOTES_LOCAUX:
            return self._erreur(403, "Adresse refusée.")
        p = self.path
        if p.startswith("/api/"):
            return self._relayer(self.pb, p)
        if p.startswith("/images/"):
            return self._relayer(self.images, p[len("/images"):])
        if p.startswith("/conteur/"):
            return self._connecte() and self._relayer(self.conteur, p[len("/conteur"):])
        if p.startswith("/llm/"):
            return self._connecte() and self._relayer(self.texte, p[len("/llm"):], garder_jeton=False)
        if self.command in ("GET", "HEAD"):
            return self._fichier()
        self._erreur(404, "Introuvable")

    do_GET = do_HEAD = do_POST = do_PATCH = do_DELETE = do_PUT = traiter


def main() -> None:
    a = argparse.ArgumentParser(description="Lance l'Atelier d'histoires sur cet ordinateur.")
    a.add_argument("--donnees", default=os.environ.get("ATELIER_DONNEES", str(RACINE / "donnees")), help="dossier des données (à sauvegarder)")
    a.add_argument("--sans-navigateur", action="store_true", help="ne pas ouvrir le navigateur")
    args = a.parse_args()
    donnees = Path(args.donnees).resolve()
    donnees.mkdir(parents=True, exist_ok=True)
    r = lire_reglages(donnees)
    if not shutil.which("ffmpeg"):
        print("⚠ ffmpeg est introuvable : l'écriture et les images marchent, mais pas la fabrication des packs (voir README).", flush=True)
    port = r["port"]
    p_pb, p_conteur, p_images = port + 1, port + 2, port + 3
    pb = f"http://127.0.0.1:{p_pb}"
    journaux = donnees / "journaux"
    prog = Programmes()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        exe = pocketbase(donnees)
        base = RACINE / "base"
        prog.lancer("PocketBase", [exe, "serve", f"--http=127.0.0.1:{p_pb}", f"--dir={donnees / 'base'}", f"--hooksDir={base / 'pb_hooks'}",
                                   f"--migrationsDir={base / 'pb_migrations'}", "--automigrate=false"], journaux / "base.log")
        if not attendre(pb + "/api/health"):
            raise SystemExit(f"PocketBase n'a pas démarré. Le port {p_pb} est-il déjà pris ? Détails : {journaux / 'base.log'}")
        prog.lancer("Le conteur", [sys.executable, RACINE / "conteur" / "server.py"], journaux / "conteur.log", {
            "HOST": "127.0.0.1", "PORT": str(p_conteur), "PB_URL": pb, "LLM_URL": r["texte_url"], "PIPER_URL": r["piper_url"],
            "PIPER_VOICE": r["voix"], "VOIX_DIR": str(donnees / "voix"), "STORES": r["stores"], "GITHUB_TOKEN": r["github_jeton"]})
        prog.lancer("La file d'images", [sys.executable, RACINE / "images" / "server.py"], journaux / "images.log", {
            "HOST": "127.0.0.1", "PORT": str(p_images), "PB_URL": pb, "IMAGES_DATA": str(donnees / "images"),
            "IMAGES_MOTEUR": r["images_moteur"], "IMAGES_URL_MOTEUR": r["images_url"]})
        Relais.pb, Relais.conteur, Relais.images, Relais.texte = pb, f"http://127.0.0.1:{p_conteur}", f"http://127.0.0.1:{p_images}", r["texte_url"].rstrip("/")
        Relais.local = r["adresse"] in HOTES_LOCAUX
        try:
            serveur = ThreadingHTTPServer((r["adresse"], port), Relais)
        except OSError as e:
            raise SystemExit(f"Le port {port} est déjà pris ({e}). L'Atelier tourne peut-être déjà ; sinon change « port » dans {donnees / 'reglages.json'}.") from None
        serveur.daemon_threads = True
        url = f"http://localhost:{port}"
        print(f"\nL'Atelier d'histoires est ouvert : {url}\nDonnées : {donnees}\nPour l'arrêter : Ctrl+C dans cette fenêtre.\n", flush=True)
        if not args.sans_navigateur:
            webbrowser.open(url)
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print("Arrêt…", flush=True)
        prog.tout_arreter()


if __name__ == "__main__":
    main()
