"""Les moteurs de texte et d'images : téléchargement, choix des modèles, démarrage à la demande.

- Les programmes (llama.cpp et stable-diffusion.cpp, versions Vulkan : NVIDIA, AMD et Intel) viennent de leurs
  pages officielles, en version fixée et vérifiée. Sur Mac, stable-diffusion.cpp est livré avec l'Atelier.
- Les modèles viennent de Hugging Face, seulement quand la personne le demande, et sont vérifiés à l'arrivée.
- Un seul moteur occupe la machine à la fois : le texte et les images passent chacun leur tour.
  Un moteur qui ne sert plus est arrêté, pour rendre la mémoire à l'ordinateur.

Bibliothèque standard uniquement.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SOURCE = os.environ.get("ATELIER_SOURCE_MODELES", "https://huggingface.co").rstrip("/")
FOURNIS = Path(__file__).resolve().parent / "programmes"  # livrés avec l'Atelier (Mac : installateur/mac/construire.sh)
GH = "https://github.com"
LLAMA, SD = "b13664", "master-1288-addada6"
_llama = f"{GH}/ggml-org/llama.cpp/releases/download/{LLAMA}/llama-{LLAMA}-bin-"
_sd = f"{GH}/leejet/stable-diffusion.cpp/releases/download/{SD}/sd-master-{SD.rsplit('-', 1)[1]}-bin-"
# (système, moteur) → adresse, SHA-256, programme à lancer
PROGRAMMES = {
    ("windows_amd64", "texte"): (_llama + "win-vulkan-x64.zip", "83411742c3a376803548a5e9a1868547ec00e1e566f15cc00c8598d391da68a0", "llama-server.exe"),
    ("linux_amd64", "texte"): (_llama + "ubuntu-vulkan-x64.tar.gz", "8f30e21ca634fb99805ff9b98c9f11e7c4f6efdeb23b4053ae9ba40e80944519", "llama-server"),
    ("darwin_arm64", "texte"): (_llama + "macos-arm64.tar.gz", "1a2025fc78a9ced4438f328ad8d2a63e48ab4b0c944201989a95bb2e70d79000", "llama-server"),
    ("windows_amd64", "images"): (_sd + "win-vulkan-x64.zip", "0dcd9653125f842912ee925caa1b2f483f1494934fcc5aff9709dcedc55032a0", "sd-server.exe"),
    ("linux_amd64", "images"): (_sd + "Linux-Ubuntu-24.04-x86_64-vulkan.zip", "c2eec01e4a797e1c1d07d6cf14f020d012c68f7ecfa1211835f2eb4050bae503", "sd-server"),
    ("windows_amd64", "ffmpeg"): (f"{GH}/GyanD/codexffmpeg/releases/download/8.0.1/ffmpeg-8.0.1-essentials_build.zip",
                                  "e2aaeaa0fdbc397d4794828086424d4aaa2102cef1fb6874f6ffd29c0b88b673", "ffmpeg.exe"),
}

VAE = ("Comfy-Org/flux2-klein-4B", "split_files/vae/flux2-vae.safetensors", 0.34)
LICENCE_9B = "https://huggingface.co/black-forest-labs/FLUX.2-klein-9B/blob/main/LICENSE.md"
# Du plus exigeant au plus léger. fichiers : rôle → (dépôt, fichier, taille en Go).
# « il_faut » décrit la machine conseillée (Go) : total = mémoire + mémoire graphique. À confirmer par un essai.
MODELES = [
    {"id": "gemma-26b", "type": "texte", "nom": "Gemma 4 26B", "avis": "Le meilleur récit. C'est avec lui que l'Atelier a été mis au point.",
     "licence": "Apache 2.0", "il_faut": {"total": 26},
     "fichiers": {"modele": ("unsloth/gemma-4-26B-A4B-it-GGUF", "gemma-4-26B-A4B-it-UD-Q4_K_M.gguf", 16.9)}},
    {"id": "gemma-26b-leger", "type": "texte", "nom": "Gemma 4 26B compressé", "avis": "Le même, plus serré : un peu moins précis, mais il demande moins de mémoire.",
     "licence": "Apache 2.0", "il_faut": {"total": 21},
     "fichiers": {"modele": ("unsloth/gemma-4-26B-A4B-it-GGUF", "gemma-4-26B-A4B-it-UD-Q3_K_XL.gguf", 12.9)}},
    {"id": "gemma-12b", "type": "texte", "nom": "Gemma 4 12B", "avis": "Pour un ordinateur moyen. Pas encore essayé par nous avec l'Atelier.",
     "licence": "Apache 2.0", "il_faut": {"total": 14},
     "fichiers": {"modele": ("unsloth/gemma-4-12b-it-GGUF", "gemma-4-12b-it-Q4_K_M.gguf", 7.12)}},
    {"id": "gemma-e4b", "type": "texte", "nom": "Gemma 4 E4B", "avis": "Pour un petit ordinateur. Les histoires à choix peuvent être trop difficiles pour lui.",
     "licence": "Apache 2.0", "il_faut": {"total": 7},
     "fichiers": {"modele": ("unsloth/gemma-4-E4B-it-GGUF", "gemma-4-E4B-it-Q4_K_M.gguf", 4.98)}},
    {"id": "klein-9b", "type": "images", "nom": "FLUX.2 klein 9B", "avis": "Les plus belles images. L'Atelier a été mis au point avec ce modèle.",
     "licence": "usage non commercial", "accepter": LICENCE_9B, "il_faut": {"vram": 15, "ram": 30},
     "fichiers": {"modele": ("leejet/FLUX.2-klein-9B-GGUF", "flux-2-klein-9b-Q8_0.gguf", 9.98),
                  "lecteur": ("unsloth/Qwen3-8B-GGUF", "Qwen3-8B-Q8_0.gguf", 8.71), "decodeur": VAE}},
    {"id": "klein-9b-leger", "type": "images", "nom": "FLUX.2 klein 9B compressé", "avis": "Le même, plus serré, pour une carte de 8 à 12 Go.",
     "licence": "usage non commercial", "accepter": LICENCE_9B, "il_faut": {"vram": 7.5, "ram": 15},
     "fichiers": {"modele": ("leejet/FLUX.2-klein-9B-GGUF", "flux-2-klein-9b-Q4_0.gguf", 5.62),
                  "lecteur": ("unsloth/Qwen3-8B-GGUF", "Qwen3-8B-Q4_K_M.gguf", 5.03), "decodeur": VAE}},
    {"id": "klein-4b", "type": "images", "nom": "FLUX.2 klein 4B", "avis": "Plus rapide et moins gourmand, images un peu moins riches.",
     "licence": "Apache 2.0", "il_faut": {"vram": 5.5, "ram": 15},
     "fichiers": {"modele": ("leejet/FLUX.2-klein-4B-GGUF", "flux-2-klein-4b-Q8_0.gguf", 4.3),
                  "lecteur": ("unsloth/Qwen3-4B-GGUF", "Qwen3-4B-Q8_0.gguf", 4.28), "decodeur": VAE}},
    {"id": "klein-4b-leger", "type": "images", "nom": "FLUX.2 klein 4B compressé", "avis": "Le plus léger, pour une petite carte.",
     "licence": "Apache 2.0", "il_faut": {"vram": 3.5, "ram": 7},
     "fichiers": {"modele": ("leejet/FLUX.2-klein-4B-GGUF", "flux-2-klein-4b-Q4_0.gguf", 2.46),
                  "lecteur": ("unsloth/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf", 2.5), "decodeur": VAE}},
]

GRACE = float(os.environ.get("MOTEURS_GRACE", "10"))  # secondes sans travail avant de céder la place à l'autre moteur
TOUR_MAX = 600  # au-delà, l'autre moteur passe s'il attend
REPOS = 600  # secondes sans travail avant d'arrêter le moteur
MOTS = {"texte": "de texte", "images": "d'images"}
BAIL = 30  # un dessin dont plus personne ne demande de nouvelles est oublié


class Souci(Exception):
    """Un problème à montrer tel quel à la personne."""


# ---------- machine ----------
def memoire() -> float:
    """Mémoire de l'ordinateur, en Go."""
    try:
        if os.name == "nt":
            import ctypes

            class Etat(ctypes.Structure):
                _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong), *[(f"v{i}", ctypes.c_ulonglong) for i in range(7)]]

            e = Etat(taille=ctypes.sizeof(Etat))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(e))
            return round(e.v0 / 2**30, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (OSError, ValueError, AttributeError):
        return 0


# Puces graphiques intégrées au processeur : leur mémoire est celle de l'ordinateur
INTEGREE = re.compile(r"\bU?HD Graphics|\bIris\b|Radeon(\(TM\))? (Vega \d+ )?Graphics|Radeon(\(TM\))? \d{3}M\b|\bRADV (RENOIR|RAPHAEL|CEZANNE|REMBRANDT|PHOENIX)|"
                      r"Intel(\(R\))? (Arc(\(TM\))? )?Graphics|llvmpipe", re.I)


def lire_cartes(sortie: str) -> list[dict]:
    """La liste donnée par « llama-server --list-devices » : « Vulkan0: NVIDIA … (6144 MiB, 5900 MiB free) »."""
    r = []
    for m in re.finditer(r"^\s*\w+\d+: (.+) \((\d+) MiB, \d+ MiB free\)\s*$", sortie, re.M):
        r.append({"nom": m[1], "vram": round(int(m[2]) / 1024, 1), "integree": bool(INTEGREE.search(m[1])), "partagee": m[1].startswith("Apple ")})
    return r


def conseiller(ram: float, cartes: list[dict]) -> dict:
    """Le modèle le plus exigeant que la machine devrait supporter, pour chaque moteur."""
    vram = max((c["vram"] for c in cartes if not c["integree"]), default=0)
    partagee = any(c["partagee"] for c in cartes)
    machine = {"ram": ram, "vram": vram, "total": ram if partagee else ram + vram}
    r = {"texte": "", "images": ""}
    for m in MODELES:
        if partagee and m["type"] == "images":  # Mac : tout le modèle, plus 2 Go de travail, dans la part que macOS laisse aux images
            convient = vram >= sum(f[2] for f in m["fichiers"].values()) + 2
        else:
            convient = all(machine[k] >= v for k, v in m["il_faut"].items())
        if convient and not r[m["type"]]:
            r[m["type"]] = m["id"]
    return r


# ---------- téléchargements ----------
class SansSuite(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


def empreinte(f: Path, arret: threading.Event | None = None) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as flux:
        while bloc := flux.read(4 << 20):
            if arret and arret.is_set():
                raise Souci("Téléchargement arrêté.")
            h.update(bloc)
    return h.hexdigest()


def fiche_distante(url: str) -> tuple[str, int]:
    """SHA-256 et taille annoncés par Hugging Face."""
    try:
        r = urllib.request.build_opener(SansSuite).open(urllib.request.Request(url, method="HEAD"), timeout=30)
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            raise Souci("Ce fichier demande un compte Hugging Face." if e.code in (401, 403) else f"Fichier introuvable chez l'éditeur ({e.code}).") from None
        r = e
    except OSError as e:
        raise Souci(f"Pas de connexion à Hugging Face ({e}).") from None
    sha = (r.headers.get("X-Linked-ETag") or "").strip('W/"')
    suite = r.headers.get("Location", "")
    r.close()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        if suite.startswith("/") or suite.startswith(SOURCE):  # dépôt renommé
            return fiche_distante(urllib.parse.urljoin(url, suite))
        raise Souci("Hugging Face n'a pas donné de quoi vérifier ce fichier : rien n'a été téléchargé.")
    return sha, int(r.headers.get("X-Linked-Size") or 0)


def telecharger(url: str, cible: Path, sha: str, avance=lambda n: None, arret: threading.Event | None = None) -> None:
    """Télécharge et vérifie. Reprend là où ça s'était arrêté."""
    cible.parent.mkdir(parents=True, exist_ok=True)
    part = cible.with_name(f"{cible.name}.{sha[:8]}.part")
    coupures = 0
    while True:
        deja = part.stat().st_size if part.is_file() else 0
        req = urllib.request.Request(url, headers={"Range": f"bytes={deja}-"} if deja else {})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as f:
                fait = deja if r.status == 206 else 0
                attendu = fait + int(r.headers["Content-Length"]) if r.headers.get("Content-Length") else 0
                while bloc := r.read(1 << 20):
                    if arret and arret.is_set():
                        raise Souci("Téléchargement arrêté.")
                    f.write(bloc)
                    fait += len(bloc)
                    avance(fait)
                    coupures = 0
            if attendu and fait < attendu:
                raise ConnectionError("connexion coupée")
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:  # déjà complet
                break
            raise Souci(f"Le site a refusé le téléchargement ({e.code}).") from None
        except (OSError, http.client.HTTPException) as e:
            if getattr(e, "errno", None) == 28:
                raise Souci("Il n'y a plus de place sur le disque.") from None
            coupures += 1
            if coupures > 5:
                raise Souci(f"Téléchargement interrompu ({e}). Relance-le : il reprendra où il en était.") from None
            time.sleep(min(30, 2 ** coupures))
    if empreinte(part, arret) != sha:
        part.unlink()
        raise Souci("Le fichier reçu n'est pas celui attendu : il a été effacé. Relance le téléchargement.")
    part.replace(cible)


def installer_programme(dossier: Path, systeme: str, moteur: str) -> Path:
    """Le programme demandé, téléchargé et vérifié au besoin."""
    if moteur == "images" and (FOURNIS / "sd-server").is_file():
        return FOURNIS / "sd-server"
    if (systeme, moteur) not in PROGRAMMES:
        raise Souci(f"Pas de moteur prêt à l'emploi pour ce système ({systeme}). Voir docs/reglages.md pour brancher le tien.")
    url, sha, nom = PROGRAMMES[systeme, moteur]
    racine = dossier / f"{moteur}-{sha[:12]}"

    def exe():
        return next((p for p in racine.rglob(nom) if p.is_file()), None)

    if racine.is_dir() and exe():
        return exe()
    archive = dossier / url.rsplit("/", 1)[1]
    telecharger(url, archive, sha)
    tmp = dossier / f"{moteur}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        if os.name != "nt":  # le zip ne garde ni les droits, ni les liens symboliques
            for p in tmp.rglob("*"):
                if p.is_file():
                    p.chmod(0o755)
    else:
        with tarfile.open(archive) as t:
            t.extractall(tmp, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    tmp.replace(racine)
    archive.unlink()
    if not exe():
        raise Souci(f"{nom} est absent de l'archive téléchargée.")
    return exe()


# ---------- gestion ----------
class Moteurs:
    def __init__(self, donnees: Path, reglages: dict, systeme: str, lancer) -> None:
        self.donnees, self.reglages, self.systeme, self.lancer = donnees, reglages, systeme, lancer
        self.modeles = Path(reglages["modeles_dossier"] or donnees / "modeles").expanduser().resolve()
        self.f_choix = donnees / "moteurs.json"
        try:
            self.choix = json.loads(self.f_choix.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.choix = {}
        # moteurs gérés ailleurs (adresse donnée dans reglages.json) : l'Atelier leur parle directement
        self.externes = {"texte": reglages["texte_url"], "images": reglages["images_url"]}
        self.verrou = threading.Condition(threading.RLock())
        self.installation = threading.Lock()
        self.machine_: dict | None = None
        self.travail: dict | None = None  # téléchargement en cours
        self.arret_travail = threading.Event()
        self.fermer = False
        # tour de rôle
        self.courant = ""
        self.modele = ""
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self.actifs = 0
        self.depuis = self.dernier = 0.0
        self.voulu: dict[str, float] = {}
        self.dessins: dict[str, float] = {}
        threading.Thread(target=self._veille, daemon=True).start()

    # -- modèles
    def catalogue(self) -> list[dict]:
        """Le catalogue, plus les fichiers .gguf déposés à la main dans modeles/texte."""
        connus = {f[1].rsplit("/", 1)[-1] for m in MODELES for f in m["fichiers"].values()}
        perso = sorted(p for p in (self.modeles / "texte").glob("*.gguf") if p.name not in connus) if (self.modeles / "texte").is_dir() else []
        return MODELES + [{"id": "perso:" + p.name, "type": "texte", "nom": p.stem, "avis": "Fichier ajouté par toi.", "licence": "", "il_faut": {},
                           "fichiers": {"modele": ("", p.name, round(p.stat().st_size / 1e9, 2))}} for p in perso]

    def trouver(self, ident: str) -> dict:
        m = next((m for m in self.catalogue() if m["id"] == ident), None)
        if not m:
            raise Souci("Modèle inconnu.")
        return m

    def chemin(self, m: dict, role: str) -> Path:
        return self.modeles / m["type"] / m["fichiers"][role][1].rsplit("/", 1)[-1]

    def present(self, m: dict) -> bool:
        return all(self.chemin(m, r).is_file() for r in m["fichiers"])

    def programme(self, moteur: str) -> list[str]:
        perso = self.reglages[f"{moteur}_programme"]
        if perso:
            return [sys.executable, perso] if perso.endswith(".py") else [perso]
        with self.installation:
            return [str(installer_programme(self.donnees / "moteurs", self.systeme, moteur))]

    def machine(self) -> dict:
        """Mémoire et cartes graphiques vues par le moteur de texte (le télécharge la première fois)."""
        if self.machine_ is None:
            sortie, erreur = "", ""
            try:
                p = subprocess.run([*self.programme("texte"), "--list-devices"], capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                sortie = (p.stdout + b"\n" + p.stderr).decode("utf-8", "replace")
            except (OSError, subprocess.SubprocessError, Souci) as e:
                erreur = f"Cartes graphiques non détectées : {e}"
            cartes = lire_cartes(sortie)
            r = {"ram": memoire(), "cartes": cartes, "conseil": conseiller(memoire(), cartes), "erreur": erreur}
            if erreur:
                return r  # on réessaiera
            self.machine_ = r
        return self.machine_

    def etat(self) -> dict:
        machine = self.machine()
        place = self.modeles  # sans verrou : la page doit répondre même pendant qu'un moteur démarre
        while not place.exists():
            place = place.parent
        return {
            "machine": machine, "libre": round(shutil.disk_usage(place).free / 1e9, 1), "dossier": str(self.modeles),
            "externes": self.externes, "choix": {t: self.choix.get(t, "") for t in ("texte", "images")}, "en_marche": self.courant,
            "travail": self.travail,
            "modeles": [{**{k: v for k, v in m.items() if k not in ("fichiers", "il_faut")}, "present": self.present(m),
                         "taille": round(sum(f[2] for f in m["fichiers"].values()), 1)} for m in self.catalogue()],
        }

    def choisir(self, ident: str) -> None:
        m = self.trouver(ident)
        if not self.present(m):
            raise Souci("Ce modèle n'est pas encore téléchargé.")
        with self.verrou:
            self.choix[m["type"]] = ident
            tmp = self.f_choix.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.choix), encoding="utf-8")
            tmp.replace(self.f_choix)

    def supprimer(self, ident: str) -> None:
        m = self.trouver(ident)
        with self.verrou:
            if self.travail and self.travail["etat"] == "cours":
                raise Souci("Attends la fin du téléchargement, ou arrête-le.")
            if self.modele == ident:
                if self.actifs:
                    raise Souci("Ce modèle est en train de travailler.")
                self._arreter()
            gardes = {self.chemin(a, r) for a in self.catalogue() if a["id"] != ident and self.present(a) for r in a["fichiers"]}
            for r in m["fichiers"]:
                if (f := self.chemin(m, r)) not in gardes:
                    f.unlink(missing_ok=True)
            if self.choix.get(m["type"]) == ident:
                self.choix.pop(m["type"])
                self.f_choix.write_text(json.dumps(self.choix), encoding="utf-8")

    def telecharger(self, ident: str, accepte: bool = False) -> None:
        m = self.trouver(ident)
        if m.get("accepter") and not accepte:
            raise Souci("Il faut d'abord accepter la licence de ce modèle.")
        with self.verrou:
            if self.travail and self.travail["etat"] == "cours":
                raise Souci("Un téléchargement est déjà en cours.")
            self.arret_travail.clear()
            self.travail = {"id": ident, "nom": m["nom"], "etat": "cours", "fait": 0, "total": 0, "erreur": "", "debut": time.time()}
        threading.Thread(target=self._telecharger, args=(m, self.travail), daemon=True).start()

    def _telecharger(self, m: dict, t: dict) -> None:
        try:
            manque = []
            for r, (depot, fichier, _) in m["fichiers"].items():
                if not self.chemin(m, r).is_file():
                    url = f"{SOURCE}/{depot}/resolve/main/{fichier}"
                    manque.append((url, self.chemin(m, r), *fiche_distante(url)))
            t["total"] = sum(x[3] for x in manque)
            self.modeles.mkdir(parents=True, exist_ok=True)
            deja = sum(p.stat().st_size for _, c, sha, _ in manque if (p := c.with_name(f"{c.name}.{sha[:8]}.part")).is_file())
            libre = shutil.disk_usage(self.modeles).free
            if t["total"] - deja > libre - 2e9:
                raise Souci(f"Pas assez de place : il faut {(t['total'] - deja) / 1e9:.1f} Go, plus 2 Go de marge, et il reste {libre / 1e9:.1f} Go.")
            self.programme(m["type"])
            avant = 0
            for url, cible, sha, taille in manque:
                telecharger(url, cible, sha, lambda n, a=avant: t.update(fait=a + n), self.arret_travail)
                avant += taille
            t["etat"] = "fini"
            self.choisir(m["id"])
        except Souci as e:
            t.update(etat="arrete" if self.arret_travail.is_set() else "erreur", erreur=str(e))
        except Exception as e:  # noqa: BLE001 - affiché dans l'appli
            print("moteurs :", repr(e), flush=True)
            t.update(etat="erreur", erreur=str(e)[:300])

    # -- tour de rôle
    def _arreter(self) -> None:
        p, self.proc = self.proc, None
        self.courant = self.modele = ""
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

    def _veille(self) -> None:
        while True:
            time.sleep(2)
            with self.verrou:
                if self.fermer:
                    return
                for ident, vu in list(self.dessins.items()):
                    if time.monotonic() - vu > BAIL:
                        self._fini(ident)
                if self.proc and not self.actifs and time.monotonic() - self.dernier > REPOS:
                    self._arreter()
                self.verrou.notify_all()

    def _peut(self, moteur: str) -> bool:
        maintenant = time.monotonic()
        autre = maintenant - self.voulu.get("images" if moteur == "texte" else "texte", -1e9) < 15
        if self.courant in ("", moteur):
            change = self.courant and self.choix.get(moteur) != self.modele and self.actifs
            return not change and not (autre and self.courant and maintenant - self.depuis > TOUR_MAX)
        return not self.actifs and (maintenant - self.dernier > GRACE or maintenant - self.depuis > TOUR_MAX)

    def prendre(self, moteur: str, patience: float) -> str:
        """Réserve la machine pour ce moteur, le démarre s'il le faut, et renvoie son adresse."""
        fin = time.monotonic() + patience
        with self.verrou:
            if not self.choix.get(moteur):
                raise Souci(f"Aucun modèle {MOTS[moteur]} n'est installé. Un administrateur peut en choisir un sur la page Moteurs.")
            while True:
                self.voulu[moteur] = time.monotonic()
                if self.fermer:
                    raise TimeoutError
                if self._peut(moteur):
                    break
                if time.monotonic() >= fin:
                    raise TimeoutError
                self.verrou.wait(1)
            self.voulu.pop(moteur, None)
            if self.courant != moteur or self.modele != self.choix[moteur] or not self.proc or self.proc.poll() is not None:
                self._demarrer(moteur)
            self.actifs += 1
            self.dernier = time.monotonic()
            return f"http://127.0.0.1:{self.port}"

    def rendre(self) -> None:
        with self.verrou:
            self.actifs = max(0, self.actifs - 1)
            self.dernier = time.monotonic()
            self.verrou.notify_all()

    def _fini(self, ident: str) -> None:
        with self.verrou:
            if self.dessins.pop(ident, None) is not None:
                self.rendre()

    def commande(self, moteur: str, m: dict, port: int) -> list[str]:
        f = {r: str(self.chemin(m, r)) for r in m["fichiers"]}
        options = shlex.split(self.reglages[f"{moteur}_options"])
        if moteur == "texte":
            # --reasoning off : sans ça, le modèle réfléchit à voix haute dans sa réponse (vu avec Gemma 4 E4B)
            # la répartition entre carte graphique et mémoire est calculée par llama.cpp (--fit)
            return [*self.programme(moteur), "-m", f["modele"], "-c", "8192", "-np", "1", "--reasoning", "off",
                    "--host", "127.0.0.1", "--port", str(port), *options]
        return [*self.programme(moteur), "--diffusion-model", f["modele"], "--llm", f["lecteur"], "--vae", f["decodeur"],
                # Mac : une seule mémoire pour tout, ranger le modèle « à côté de la carte » l'occuperait deux fois
                *([] if self.systeme.startswith("darwin") else ["--offload-to-cpu"]), "--listen-ip", "127.0.0.1", "--listen-port", str(port), *options]

    def _demarrer(self, moteur: str) -> None:
        """Verrou tenu : personne d'autre ne démarre de moteur pendant ce temps."""
        self._arreter()
        m = self.trouver(self.choix[moteur])
        if not self.present(m):
            raise Souci(f"Les fichiers de {m['nom']} ont disparu : retélécharge-le sur la page Moteurs.")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        journal = self.donnees / "journaux" / f"moteur-{moteur}.log"
        journal.unlink(missing_ok=True)
        self.proc = self.lancer(self.commande(moteur, m, self.port), journal)
        self.courant, self.modele, self.depuis = moteur, m["id"], time.monotonic()
        fin = time.monotonic() + 600  # un gros modèle sur un disque lent
        while time.monotonic() < fin and self.proc.poll() is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/{'health' if moteur == 'texte' else 'sdcpp/v1/capabilities'}", timeout=5):
                    return
            except urllib.error.HTTPError as e:
                if e.code != 503:  # 503 : llama.cpp charge le modèle
                    return
            except OSError:
                pass
            time.sleep(0.3)
        self._arreter()
        raise Souci(f"{m['nom']} n'a pas démarré. S'il est trop lourd pour cet ordinateur, essaie le modèle en dessous. Détails : {journal}")

    def tout_arreter(self) -> None:
        self.arret_travail.set()
        self.fermer = True
        p = self.proc
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()


# ---------- aiguillage interne ----------
class Aiguillage(BaseHTTPRequestHandler):
    """Adresse interne unique des moteurs : /texte/… et /images/…, appelée par le conteur, la file d'images et l'appli."""
    moteurs: Moteurs
    timeout = 1000

    def log_message(self, *a):
        pass

    def _rendre(self, code: int, corps: bytes, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _erreur(self, code: int, message: str) -> None:
        self._rendre(code, json.dumps({"error": message}, ensure_ascii=False).encode())

    def traiter(self) -> None:
        hote = urllib.parse.urlparse("//" + self.headers.get("Host", "")).hostname
        if hote != "127.0.0.1" or self.headers.get("Origin"):  # une page web n'a rien à faire ici
            return self._erreur(403, "Adresse refusée.")
        _, moteur, chemin = (self.path + "/").split("/", 2)
        chemin = "/" + chemin.removesuffix("/")
        n = int(self.headers.get("Content-Length") or 0)
        corps = self.rfile.read(n) if n else None
        g = self.moteurs
        if moteur not in MOTS:
            return self._erreur(404, "Introuvable")
        try:
            if moteur == "texte":
                adresse = g.prendre("texte", 900)
                try:
                    return self._rendre(*self._appeler(adresse + chemin, corps))
                finally:
                    g.rendre()
            self._images(g, chemin, corps)
        except TimeoutError:
            self._erreur(503, "Le modèle de texte travaille : le dessin attend son tour." if moteur == "images" else "Les images occupent l'ordinateur : réessaie dans un moment.")
        except Souci as e:
            self._erreur(500, str(e))
        except (OSError, http.client.HTTPException):
            self._erreur(500, "Le moteur s'est arrêté en plein travail. Le modèle est peut-être trop lourd pour cet ordinateur : essaie celui en dessous.")

    def _images(self, g: Moteurs, chemin: str, corps: bytes | None) -> None:
        """Un dessin occupe la machine de sa demande jusqu'à ce que son résultat soit lu."""
        if chemin == "/sdcpp/v1/img_gen":
            adresse = g.prendre("images", 2)
            ident = ""
            try:
                code, rep, ctype = self._appeler(adresse + chemin, corps)
                if code < 300:
                    ident = str(json.loads(rep)["id"])
                    with g.verrou:
                        g.dessins[ident] = time.monotonic()
            finally:
                if not ident:
                    g.rendre()
            return self._rendre(code, rep, ctype)
        m = re.fullmatch(r"/sdcpp/v1/jobs/([\w-]+)(/cancel)?", chemin)
        if not m or m[1] not in g.dessins:
            return self._erreur(404, "Dessin inconnu.")
        with g.verrou:
            g.dessins[m[1]] = time.monotonic()
        fini = True
        try:
            code, rep, ctype = self._appeler(f"http://127.0.0.1:{g.port}{chemin}", corps)
            fini = bool(m[2]) or code >= 400 or json.loads(rep).get("status") in ("completed", "failed", "cancelled")
        finally:
            if fini:
                g._fini(m[1])
        self._rendre(code, rep, ctype)

    def _appeler(self, url: str, corps: bytes | None) -> tuple[int, bytes, str]:
        req = urllib.request.Request(url, data=corps, method=self.command)
        if self.headers.get("Content-Type"):
            req.add_header("Content-Type", self.headers["Content-Type"])
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return r.status, r.read(), r.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers.get("Content-Type", "application/json")

    do_GET = do_POST = traiter


def ouvrir_aiguillage(moteurs: Moteurs, port: int) -> ThreadingHTTPServer:
    s = ThreadingHTTPServer(("127.0.0.1", port), type("A", (Aiguillage,), {"moteurs": moteurs}))
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
