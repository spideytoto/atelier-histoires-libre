#!/usr/bin/env python3
"""File d'images de l'Atelier d'histoires : reçoit les demandes de dessin et les passe une par une au moteur.

Deux moteurs possibles (réglage IMAGES_MOTEUR) :
- sdcpp   : stable-diffusion.cpp (programme sd-server), sans ComfyUI ;
- comfyui : un ComfyUI déjà installé (FLUX.2 klein).

La consigne part telle quelle au moteur : rien n'y est ajouté en cachette.
Bibliothèque standard uniquement.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import random
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path(os.environ.get("IMAGES_DATA", "donnees/images"))
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8103"))
PB_URL = os.environ.get("PB_URL", "http://127.0.0.1:8090").rstrip("/")
MOTEUR = os.environ.get("IMAGES_MOTEUR", "sdcpp")
MOTEUR_URL = os.environ.get("IMAGES_URL_MOTEUR", "").rstrip("/")
PURGE_JOURS = float(os.environ.get("PURGE_JOURS", "7"))
DELAI = int(os.environ.get("DELAI_IMAGE", "1800"))
ATTENTE = float(os.environ.get("ATTENTE_SECONDES", "2"))
ETAPES = int(os.environ.get("IMAGES_ETAPES", "4"))  # FLUX.2 klein (distillé) : 4 étapes
MODELES = {  # moteur comfyui seulement : noms des fichiers dans ComfyUI
    "unet": os.environ.get("KLEIN_UNET", "flux-2-klein-4b-fp8.safetensors"),
    "clip": os.environ.get("KLEIN_CLIP", "qwen_3_4b.safetensors"),
    "vae": os.environ.get("KLEIN_VAE", "flux2-vae.safetensors"),
}
CONSIGNE_MAX = 1200
MAX_REFERENCES = 4
MAX_EN_ATTENTE = 40

VERROU = threading.RLock()
ETAT = {"message": ""}


# ---------- travaux (un dossier par demande) ----------
def dossier(ident: str) -> Path:
    return DATA / "travaux" / ident


def enregistrer(job: dict) -> None:
    with VERROU:
        d = dossier(job["id"])
        if not d.is_dir():
            return  # supprimé entre-temps
        tmp = d / "job.tmp"
        tmp.write_text(json.dumps(job), encoding="utf-8")
        tmp.replace(d / "job.json")


def lire(ident: str) -> dict | None:
    try:
        return json.loads((dossier(ident) / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def tous() -> list[dict]:
    racine = DATA / "travaux"
    jobs = [lire(p.name) for p in racine.iterdir()] if racine.is_dir() else []
    return sorted((j for j in jobs if j), key=lambda j: j["created"])


def supprimer(ident: str) -> None:
    with VERROU:
        shutil.rmtree(dossier(ident), ignore_errors=True)


def sources(job: dict) -> list[Path]:
    return sorted(dossier(job["id"]).glob("source_*.jpg"))


# ---------- moteurs ----------
class Annule(Exception):
    """La demande a été supprimée par la personne pendant le dessin."""


class Injoignable(Exception):
    """Le moteur ne répond pas (éteint, en train de démarrer) : on réessaiera."""


def appel(chemin: str, data: bytes | None = None, ctype: str = "application/json", timeout: int = 60) -> bytes:
    req = urllib.request.Request(MOTEUR_URL + chemin, data=data)
    if data is not None:
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:600]
        try:  # message de l'Atelier (moteurs.py), déjà clair
            raise (Injoignable if e.code == 503 else RuntimeError)(json.loads(detail)["error"] + "")
        except (ValueError, KeyError, TypeError):
            pass
        if e.code in (502, 503, 504):
            raise Injoignable(detail) from None
        raise RuntimeError(f"Le moteur d'images a refusé la demande ({e.code}) : {detail}") from None
    except OSError as e:
        raise Injoignable(str(e)) from None


def appel_json(chemin: str, corps: dict | None = None, timeout: int = 60) -> dict:
    r = appel(chemin, None if corps is None else json.dumps(corps).encode(), timeout=timeout)
    return json.loads(r) if r.strip() else {}


def attendre(job: dict, lire_etat, annuler) -> bytes:
    """Interroge le moteur jusqu'à l'image. lire_etat() renvoie les octets, ou None si ce n'est pas fini."""
    debut = time.monotonic()
    while time.monotonic() - debut < DELAI:
        time.sleep(ATTENTE)
        if not dossier(job["id"]).is_dir():
            annuler()
            raise Annule
        image = lire_etat()
        if image is not None:
            return image
    annuler()
    raise RuntimeError("Temps dépassé : la machine est trop chargée, ou le modèle trop lourd pour elle.")


def dessiner_sdcpp(job: dict) -> bytes:
    demande = {
        "prompt": job["prompt"], "width": job["width"], "height": job["height"], "seed": random.randrange(2**31),
        "ref_images": [base64.b64encode(p.read_bytes()).decode() for p in sources(job)],
        "sample_params": {"sample_method": "euler", "sample_steps": ETAPES, "guidance": {"txt_cfg": 1.0}},
        "output_format": "png", "embed_image_metadata": False,
    }
    ident = appel_json("/sdcpp/v1/img_gen", demande, timeout=900)["id"]  # le modèle peut avoir à se charger

    def etat():
        r = appel_json(f"/sdcpp/v1/jobs/{ident}")
        if r["status"] == "completed":
            return base64.b64decode(r["result"]["images"][0]["b64_json"])
        if r["status"] in ("failed", "cancelled"):
            raise RuntimeError("Le moteur d'images a échoué : " + str((r.get("error") or {}).get("message") or r["status"]))
        return None

    return attendre(job, etat, lambda: appel(f"/sdcpp/v1/jobs/{ident}/cancel", b""))


def workflow(images: list[str], texte: str, largeur: int, hauteur: int) -> dict:
    """FLUX.2 klein dans ComfyUI ; les références (image 1, image 2…) sont enchaînées par ReferenceLatent.
    Plus il y a de références, plus elles sont réduites."""
    flow = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": MODELES["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": MODELES["clip"], "type": "flux2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": MODELES["vae"]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": texte}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
        "11": {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": largeur, "height": hauteur, "batch_size": 1}},
        "12": {"class_type": "Flux2Scheduler", "inputs": {"steps": ETAPES, "width": largeur, "height": hauteur}},
        "13": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "14": {"class_type": "RandomNoise", "inputs": {"noise_seed": random.randrange(2**48)}},
        "15": {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["14", 0], "guider": ["10", 0], "sampler": ["13", 0], "sigmas": ["12", 0], "latent_image": ["11", 0]}},
        "16": {"class_type": "VAEDecode", "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
        "33": {"class_type": "PreviewImage", "inputs": {"images": ["16", 0]}},
    }
    mp = {1: 0.8, 2: 0.5, 3: 0.4}.get(len(images), 0.35)
    pos, neg = ["4", 0], ["5", 0]
    for i, nom in enumerate(images):
        k = 40 + 10 * i
        flow[str(k)] = {"class_type": "LoadImage", "inputs": {"image": nom}}
        flow[str(k + 1)] = {"class_type": "ImageScaleToTotalPixels", "inputs": {
            "image": [str(k), 0], "upscale_method": "lanczos", "megapixels": mp, "resolution_steps": 1}}
        flow[str(k + 2)] = {"class_type": "VAEEncode", "inputs": {"pixels": [str(k + 1), 0], "vae": ["3", 0]}}
        flow[str(k + 3)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": pos, "latent": [str(k + 2), 0]}}
        flow[str(k + 4)] = {"class_type": "ReferenceLatent", "inputs": {"conditioning": neg, "latent": [str(k + 2), 0]}}
        pos, neg = [str(k + 3), 0], [str(k + 4), 0]
    flow["10"] = {"class_type": "CFGGuider", "inputs": {"model": ["1", 0], "positive": pos, "negative": neg, "cfg": 1}}
    return flow


def dessiner_comfyui(job: dict) -> bytes:
    noms = []
    for p in sources(job):
        limite = uuid.uuid4().hex
        nom = f"atelier_{job['id']}_{p.name}"
        corps = (f'--{limite}\r\nContent-Disposition: form-data; name="image"; filename="{nom}"\r\n'
                 "Content-Type: image/jpeg\r\n\r\n").encode() + p.read_bytes() + f"\r\n--{limite}--\r\n".encode()
        appel("/upload/image", corps, f"multipart/form-data; boundary={limite}")
        noms.append(nom)
    ident = appel_json("/prompt", {"prompt": workflow(noms, job["prompt"], job["width"], job["height"]),
                                   "client_id": "atelier-histoires"})["prompt_id"]

    def etat():
        r = appel_json(f"/history/{ident}").get(ident)
        if not r:
            return None
        if r.get("status", {}).get("status_str") == "error":
            raise RuntimeError("ComfyUI a signalé une erreur (voir sa fenêtre).")
        images = r.get("outputs", {}).get("33", {}).get("images", [])
        if not images:
            raise RuntimeError("ComfyUI n'a rendu aucune image.")
        return appel("/view?" + urllib.parse.urlencode({k: images[0].get(k, "") for k in ("filename", "subfolder", "type")}))

    def annuler():
        encours = appel_json("/queue").get("queue_running", [])
        appel_json("/queue", {"delete": [ident]})
        if any(x[1] == ident for x in encours):  # jamais le calcul de quelqu'un d'autre
            appel_json("/interrupt", {})

    return attendre(job, etat, annuler)


MOTEURS = {"sdcpp": dessiner_sdcpp, "comfyui": dessiner_comfyui}


# ---------- file ----------
def tour() -> float:
    """Un tour de la file. Renvoie le temps à attendre avant le suivant."""
    for j in tous():
        if j["status"] in ("done", "error") and time.time() - j["created"] > PURGE_JOURS * 86400:
            supprimer(j["id"])
    attente = [j for j in tous() if j["status"] in ("waiting", "running")]
    if not attente:
        ETAT["message"] = ""
        return ATTENTE
    if not MOTEUR_URL:
        ETAT["message"] = "Aucun moteur d'images n'est réglé : tu peux importer tes propres images dans les fiches."
        return ATTENTE * 5
    job = attente[0]
    job.update(status="running", started=time.time())
    enregistrer(job)
    ETAT["message"] = "Dessin en cours…"
    try:
        image = MOTEURS[MOTEUR](job)
        if dossier(job["id"]).is_dir():
            (dossier(job["id"]) / "resultat.png").write_bytes(image)
        job["status"] = "done"
    except Annule:
        return 0
    except Injoignable as e:
        print("images : moteur injoignable :", e, flush=True)
        ETAT["message"] = str(e) if "attend son tour" in str(e) else "Le moteur d'images ne répond pas encore : la demande attend."
        job["status"] = "waiting"
    except Exception as e:  # noqa: BLE001 - affiché dans l'appli
        print("images :", repr(e), flush=True)
        job.update(status="error", error=str(e)[:300])
    enregistrer(job)
    return 0 if job["status"] == "done" else ATTENTE * 3


def ouvrier() -> None:
    while True:
        try:
            pause = tour()
        except Exception as e:  # noqa: BLE001 - la file ne doit jamais s'arrêter
            print("images : file :", repr(e), flush=True)
            pause = 30
        time.sleep(pause)


# ---------- comptes ----------
CACHE: dict = {}


def compte(jeton: str) -> str:
    """Identifiant du compte (vérifié par PocketBase, gardé 5 min)."""
    cle = hashlib.sha256(jeton.encode()).hexdigest()
    vu = CACHE.get(cle)
    if vu and vu[0] > time.time():
        return vu[1]
    req = urllib.request.Request(PB_URL + "/api/collections/users/auth-refresh", data=b"", headers={"Authorization": jeton})
    with urllib.request.urlopen(req, timeout=10) as r:
        ident = json.load(r)["record"]["id"]
    CACHE[cle] = (time.time() + 300, ident)
    return ident


class Handler(BaseHTTPRequestHandler):
    timeout = 60

    def send(self, code: int, corps, ctype: str = "application/json") -> None:
        data = corps if isinstance(corps, bytes) else json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass

    def moi(self) -> str | None:
        try:
            jeton = self.headers.get("Authorization", "")
            if jeton:
                return compte(jeton)
        except urllib.error.HTTPError:
            pass
        except OSError:
            self.send(503, {"error": "La base de données ne répond pas."})
            return None
        self.send(401, {"error": "Connecte-toi avec ton code."})
        return None

    def a_moi(self, ident: str, moi: str) -> dict | None:
        job = lire(ident) if ident.isalnum() else None
        if not job or job["user"] != moi:
            self.send(404, {"error": "Introuvable"})
            return None
        return job

    def morceaux(self) -> list[str]:
        return urllib.parse.urlparse(self.path).path.strip("/").split("/")

    def do_GET(self):  # noqa: N802
        moi = self.moi()
        if not moi:
            return
        p = self.morceaux()
        if p == ["jobs"]:
            return self.send(200, {"message": ETAT["message"], "jobs": [
                {k: j.get(k) for k in ("id", "status", "created", "started", "error", "prompt")}
                for j in reversed(tous()) if j["user"] == moi]})
        if len(p) == 3 and p[0] == "jobs" and p[2] == "image":
            job = self.a_moi(p[1], moi)
            if job:
                f = dossier(job["id"]) / "resultat.png"
                self.send(200, f.read_bytes(), "image/png") if f.is_file() else self.send(404, {"error": "Pas encore prête"})
            return
        self.send(404, {"error": "Introuvable"})

    def do_POST(self):  # noqa: N802
        moi = self.moi()
        if not moi:
            return
        if self.morceaux() != ["jobs"]:
            return self.send(404, {"error": "Introuvable"})
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        try:
            w, h = int(q["w"][0]), int(q["h"][0])
            texte = " ".join(q["prompt"][0].split())[:CONSIGNE_MAX]
            n = int(self.headers.get("Content-Length") or 0)
            tailles = [int(x) for x in q.get("refs", [""])[0].split(",") if x]
            if not (texte and w > 0 and h > 0 and 0 <= n <= 40_000_000):
                raise ValueError
        except (KeyError, ValueError):
            return self.send(400, {"error": "Demande invalide"})
        corps = self.rfile.read(n) if n else b""
        # Références : JPEG mis bout à bout, tailles dans ?refs=12345,6789
        tailles = tailles or ([n] if n else [])
        images, pos = [], 0
        for t in tailles:
            images.append(corps[pos:pos + t])
            pos += t
        if len(images) > MAX_REFERENCES or sum(tailles) != n or any(not i.startswith(b"\xff\xd8") for i in images):
            return self.send(400, {"error": "Références invalides (4 images JPEG au plus)"})
        if sum(j["user"] == moi for j in tous()) >= MAX_EN_ATTENTE:
            return self.send(429, {"error": f"Trop d'images en attente ({MAX_EN_ATTENTE} au plus)."})
        ratio = min(2.0, max(0.5, w / h))
        surface = min(w * h, 1_050_000)
        job = {"id": uuid.uuid4().hex, "user": moi, "status": "waiting", "created": time.time(), "error": None, "prompt": texte,
               "width": round((surface * ratio) ** 0.5 / 16) * 16, "height": round((surface / ratio) ** 0.5 / 16) * 16}
        dossier(job["id"]).mkdir(parents=True)
        for i, image in enumerate(images):
            (dossier(job["id"]) / f"source_{i}.jpg").write_bytes(image)
        enregistrer(job)
        self.send(201, {"id": job["id"]})

    def do_DELETE(self):  # noqa: N802
        moi = self.moi()
        if not moi:
            return
        p = self.morceaux()
        if len(p) == 2 and p[0] == "jobs":
            if self.a_moi(p[1], moi):
                supprimer(p[1])
                self.send(200, {"ok": True})
            return
        self.send(404, {"error": "Introuvable"})


def main() -> None:
    if MOTEUR not in MOTEURS:
        raise SystemExit(f"IMAGES_MOTEUR inconnu : {MOTEUR} (possibles : {', '.join(MOTEURS)})")
    (DATA / "travaux").mkdir(parents=True, exist_ok=True)
    threading.Thread(target=ouvrier, daemon=True).start()
    print(f"File d'images prête sur le port {PORT} (moteur {MOTEUR} {MOTEUR_URL or 'non réglé'})", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
