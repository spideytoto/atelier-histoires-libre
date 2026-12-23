#!/usr/bin/env python3
"""Conteur de l'Atelier d'histoires : écrit les histoires avec le modèle local et fabrique les packs Telmi.

Service interne lancé par atelier.py, qui le relaie sur /conteur/ après avoir vérifié la connexion. Le jeton
PocketBase de la personne est gardé le temps du travail : le conteur lit et écrit les fiches, le plan et les scènes avec ses droits.

    POST /plan   {"histoire": id}                → propose un plan (titre, scènes) à partir de l'idée et des fiches
    POST /ecrire {"histoire": id, "scene": n?}   → écrit les scènes sans texte (ou réécrit la scène n)
    POST /pack   {"histoire": id}                → voix Piper + images + pack Telmi (zip) enregistré sur l'histoire
    GET  /etat                                  → travaux en file
    GET  /store/depots                          → stores possibles (variable STORES) et ceux que le compte gère
    GET  /store?depot=owner/nom                 → histoires d'un store GitHub et de sa corbeille (+ admin ou non)
    (toutes les routes /store… prennent ?depot= ; vide = le premier store ; publier prend le store de l'univers)
    POST /store/publier {"histoire": id}        → publie le pack de l'histoire (admin)
    POST /store/envoyer  (corps = zip)          → publie un zip venu du PC (admin)
    POST /store/modifier {"uuid", "title"…}     → titre, description, âge, catégorie (admin)
    POST /store/retirer|remettre|supprimer {"uuids": […]} → corbeille, retour, suppression définitive (admin)

Les travaux passent un par un (le modèle n'a qu'une place). L'avancement est écrit dans le champ « travail »
de l'histoire, les erreurs dans « erreur » : l'appli peut être fermée pendant ce temps.
Bibliothèque standard + ffmpeg + Piper (voix).
"""
from __future__ import annotations

import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import interactif
import piper_local
import store
import telmi

PB_URL = os.environ.get("PB_URL", "http://127.0.0.1:8090").rstrip("/")
LLM_URL = os.environ.get("LLM_URL", "http://127.0.0.1:8080").rstrip("/")
PIPER_URL = os.environ.get("PIPER_URL", "").rstrip("/")  # vide = Piper sur cet ordinateur (piper_local.py)
PIPER_API_KEY = os.environ.get("PIPER_API_KEY", "")
PIPER_VOICE = os.environ.get("PIPER_VOICE", "fr_FR-siwis-medium")
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8102"))
LLM_TIMEOUT = 900  # le modèle peut dormir : réveil jusqu'à 3 min, puis écriture

H = "hist_histoires"
S = "hist_scenes"


# ── PocketBase (avec le jeton de la personne) ─────────────────────────────────
class PB:
    def __init__(self, token: str):
        self.token = token

    def _req(self, method: str, path: str, data: bytes | None = None, ctype: str | None = None, timeout=60):
        req = urllib.request.Request(PB_URL + path, data=data, method=method)
        req.add_header("Authorization", self.token)
        if ctype:
            req.add_header("Content-Type", ctype)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            raise RuntimeError(f"PocketBase {method} {path.split('?')[0]} : {e.code} {detail}") from None
        return json.loads(body) if body else {}

    def moi(self) -> dict:
        """Compte du jeton (avec le champ « admin »)."""
        return self._req("POST", "/api/collections/users/auth-refresh")["record"]

    def get(self, coll: str, rid: str, expand: str = ""):
        q = f"?expand={expand}" if expand else ""
        return self._req("GET", f"/api/collections/{coll}/records/{rid}{q}")

    def list(self, coll: str, filtre: str, sort: str = ""):
        q = urllib.parse.urlencode({"filter": filtre, "sort": sort, "perPage": 500})
        return self._req("GET", f"/api/collections/{coll}/records?{q}")["items"]

    def patch(self, coll: str, rid: str, data: dict):
        return self._req("PATCH", f"/api/collections/{coll}/records/{rid}", json.dumps(data).encode(), "application/json")

    def create(self, coll: str, data: dict):
        return self._req("POST", f"/api/collections/{coll}/records", json.dumps(data).encode(), "application/json")

    def delete(self, coll: str, rid: str):
        return self._req("DELETE", f"/api/collections/{coll}/records/{rid}")

    def upload(self, coll: str, rid: str, field: str, path: Path, ctype: str, extra: dict | None = None):
        boundary = uuid.uuid4().hex
        parts = []
        for k, v in (extra or {}).items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{path.name}"\r\n'
                     f"Content-Type: {ctype}\r\n\r\n".encode() + path.read_bytes() + b"\r\n")
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        return self._req("PATCH", f"/api/collections/{coll}/records/{rid}", body,
                         f"multipart/form-data; boundary={boundary}", timeout=600)

    def download(self, record: dict, filename: str, dest: Path) -> Path:
        path = f"/api/files/{record['collectionId']}/{record['id']}/{urllib.parse.quote(filename)}"
        req = urllib.request.Request(PB_URL + path)
        req.add_header("Authorization", self.token)
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
        return dest


def nom_dossier_telmi(titre: str, uuid_: str, age, categorie: str) -> str:
    """Même nom de dossier que Telmi Sync (generateDirNameStory) : Catégorie_âge_Titre_uuid."""
    def normal(t: str) -> str:
        t = unicodedata.normalize("NFD", t or "")
        t = "".join(c for c in t if not unicodedata.combining(c))
        return re.sub(r"[^a-zA-Z0-9\-.]+", " ", t)
    def slug_(t: str) -> str:
        t = "".join(c for c in unicodedata.normalize("NFD", t or "") if not unicodedata.combining(c)).lower()
        return re.sub(r"[^a-z0-9]+", "-", t)
    a = "" if age in (None, "") else (("0" if int(age) < 10 else "") + str(int(age)))[:2]
    return f"{normal(categorie)[:32]}_{a}_{normal(titre)[:32]}_{slug_(uuid_)[:36]}"


# ── Modèle de texte ────────────────────────────────────────────────────────────
def llm_json(system: str, user: str, schema: dict, max_tokens: int, essais: int = 2) -> dict:
    """Réponse JSON du modèle ; une réponse coupée ou mal formée est redemandée une fois."""
    for essai in range(essais):
        try:
            return _llm_json(system, user, schema, max_tokens)
        except json.JSONDecodeError as e:
            if essai == essais - 1:
                raise RuntimeError(f"Réponse du modèle coupée ou mal formée ({e}). Relance.") from None


def _llm_json(system: str, user: str, schema: dict, max_tokens: int) -> dict:
    payload = {
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
        "temperature": 0.8,
        "response_format": {"type": "json_schema", "json_schema": {"name": "reponse", "schema": schema}},
    }
    req = urllib.request.Request(f"{LLM_URL}/v1/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=LLM_TIMEOUT) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        try:  # message de l'Atelier (moteurs.py), déjà clair
            detail = json.loads(detail)["error"] + ""
        except (ValueError, KeyError, TypeError):
            detail = f"Modèle de texte : erreur {e.code} {detail[:300]}"
        raise RuntimeError(detail) from None
    except OSError as e:
        raise RuntimeError(f"Modèle de texte injoignable ({e}). Si « texte_url » est rempli dans reglages.json, vérifie que ce programme est démarré.") from None
    content = str(data["choices"][0]["message"].get("content") or "")
    match = re.search(r"\{.*\}", content, re.S)
    if not match:
        raise RuntimeError("Le modèle n'a pas rendu de réponse exploitable, relance.")
    return json.loads(match.group(0))


def contexte_univers(u: dict, fiches: list[dict]) -> str:
    lignes = [f"Univers : {u.get('nom', '')}"]
    if u.get("heros"):
        lignes.append(f"Héros ou héroïne : {u['heros']}")
    if u.get("description"):
        lignes.append(f"Présentation : {u['description']}")
    noms = {"personnage": "Personnages", "lieu": "Lieux", "objet": "Objets"}
    for t, titre in noms.items():
        sel = [f for f in fiches if f.get("type") == t and (t != "objet" or interactif.usage_objet(f) == "objet")]
        if sel:
            lignes.append(f"\n{titre} à utiliser :")
            for f in sel:
                role = f" ({f['role']})" if f.get("role") else ""
                lignes.append(f"- {f['nom']}{role} : {(f.get('fiche_fr') or '').strip()[:600]}")
    jauges = [f for f in fiches if f.get("type") == "objet" and interactif.usage_objet(f) == "jauge"]
    if jauges:
        lignes.append("\nJauges de l'inventaire (des SYMBOLES, pas des objets ni des personnages : ne les fais jamais "
                      "apparaître comme une chose ou une créature dans l'histoire ni dans les images ; on montre seulement "
                      "ce qu'elles mesurent) :")
        for f in jauges:
            lignes.append(f"- jauge « {f['nom']} » : {(f.get('role') or '').strip() or 'jauge'}")
    return "\n".join(lignes)


def regles_ecriture(h: dict) -> str:
    age = int(h.get("age") or 6)
    return (
        "Tu es un conteur pour enfants francophone. Les histoires sont écoutées sur une petite console (Telmi) : "
        "texte lu à voix haute, une image par scène. Écris en français naturel et vivant, avec des phrases courtes, "
        f"adaptées à un enfant de {age} ans, au présent ou au passé simple (garde le même temps partout). "
        "Pas de liste, pas de titre dans le texte, pas de didascalies, pas d'émoji. "
        "Respecte scrupuleusement les fiches (noms, apparence, caractère, lieux)."
    )


SCHEMA_PLAN = {
    "type": "object",
    "properties": {
        "titre": {"type": "string"},
        "description": {"type": "string"},
        "couverture_en": {"type": "string"},
        "scenes": {"type": "array", "minItems": 3, "maxItems": 20, "items": {
            "type": "object",
            "properties": {
                "titre": {"type": "string"},
                "resume": {"type": "string"},
                "fiches": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["titre", "resume", "fiches"],
        }},
    },
    "required": ["titre", "description", "couverture_en", "scenes"],
}

SCHEMA_SCENE = {
    "type": "object",
    "properties": {"texte": {"type": "string"}, "image_en": {"type": "string"}},
    "required": ["texte", "image_en"],
}


SCHEMA_PLAN_TETE = {
    "type": "object",
    "properties": {"titre": {"type": "string"}, "description": {"type": "string"}, "couverture_en": {"type": "string"},
                   "arc": {"type": "array", "items": {"type": "string"}}},
    "required": ["titre", "arc", "description", "couverture_en"],
}
SCHEMA_PLAN_NOEUDS = {
    "type": "object",
    "properties": {"noeuds": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "titre": {"type": "string"}, "resume": {"type": "string"},
                       "fiches": {"type": "array", "items": {"type": "string"}}},
        "required": ["id", "titre", "resume", "fiches"],
    }}},
    "required": ["noeuds"],
}
SCHEMA_PLAN_INTERACTIF = {
    "type": "object",
    "properties": {
        "titre": {"type": "string"},
        "description": {"type": "string"},
        "couverture_en": {"type": "string"},
        "arc": {"type": "array", "items": {"type": "string"}},
        "noeuds": {"type": "array", "items": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "titre": {"type": "string"}, "resume": {"type": "string"},
                           "fiches": {"type": "array", "items": {"type": "string"}}},
            "required": ["id", "titre", "resume", "fiches"],
        }},
    },
    "required": ["titre", "description", "couverture_en", "arc", "noeuds"],
}


NOMS_DEFI = {"combat": "un combat", "apprivoiser": "apprivoiser quelqu'un", "epreuve": "une épreuve"}


def texte_defis(defis: dict) -> str:
    liste = ", ".join(f"étape {k} : {NOMS_DEFI[d['type']]}" + (f" ({d['adversaire']})" if d.get("adversaire") else "")
                      for k, d in sorted(defis.items()))
    return (f"Certaines étapes contiennent un DÉFI ({liste}) : l'enfant peut l'affronter ou l'éviter. Le défi se joue en tours, "
            "avec des tirages au sort ; quelle que soit l'issue, l'aventure reprend sa route (ce n'est pas la fin).\n")


def plan_interactif(pb: PB, h: dict, u: dict, fiches: list[dict]) -> None:
    """Quête à choix : structure par le code (interactif.py), titres et résumés par le modèle."""
    n = max(2, min(6, int(h.get("nb_scenes") or 3)))
    obj = [f for f in fiches if f.get("type") == "objet"]
    objets = [{"id": f["id"], "nom": f["nom"], "cle": f"o{i}"}
              for i, f in enumerate([f for f in obj if interactif.usage_objet(f) == "objet"], 1)]
    jauges = [{"id": f["id"], "nom": f["nom"], "cle": f"j{i}", "role": (f.get("role") or "").strip()}
              for i, f in enumerate([f for f in obj if interactif.usage_objet(f) == "jauge"], 1)]
    m = h.get("recits")
    m = 2 if m in (None, "") else max(0, min(3, int(m)))
    defis = interactif.lire_defis(h.get("defi"))
    noeuds = interactif.squelette_quete(n, objets, m, jauges)
    inv = interactif.inventaire(noeuds, objets, n, jauges)
    if defis:
        adversaires = {d.get("adversaire") for d in defis.values()}
        nom = {f["id"]: f["nom"] for f in fiches}
        hero = next((f for f in fiches if f.get("type") == "personnage" and f["id"] not in adversaires), None)
        defis = {k: {**d, "adversaire": nom.get(d.get("adversaire") or "")} for k, d in defis.items()}
        noeuds, extra = interactif.appliquer_defis(noeuds, n, objets, jauges, defis, hero["nom"] if hero else None)
        inv = interactif.inventaire(noeuds, objets, n, jauges) + extra
    a_ecrire = [x for x in noeuds if x["kind"] != "aiguillage"]
    noms = ", ".join(f["nom"] for f in fiches if f.get("type") != "objet") or "aucune (invente si besoin)"
    base = (
        f"{contexte_univers(u, fiches)}\n\n"
        f"Idée de l'histoire : {h.get('idee') or 'libre, une aventure douce et drôle'}\n"
        + (f"Titre souhaité : {h['titre']}\n" if h.get("titre") else "")
        + "\nC'est une histoire INTERACTIVE (« dont tu es le héros ») : l'enfant choisit à chaque étape, mais c'est "
        "d'abord une AVENTURE et une HISTOIRE, avec un vrai fil du début à la fin.\n"
        + (texte_defis(defis) if defis else "")
    )
    # 1) L'arc, le titre et la présentation (réponse courte)
    tete = llm_json(regles_ecriture(h), base + (
        f"\nÉcris d'abord l'« arc » de l'histoire en {n + 1} chapitres, une phrase chacun (chapitre 1 : départ et "
        f"lancement de la quête ; chapitres suivants : voyage et une difficulté chacun, qui monte en intensité ; "
        f"dernier : arrivée au but et dénouement). « description » : 1 ou 2 phrases pour présenter l'histoire aux "
        "parents. « couverture_en » : en anglais, description visuelle de la couverture, 40 mots au plus : nomme les fiches "
        "par leur NOM EXACT sans décrire leur apparence (l'appli les remplace par leurs images), décris l'action, le cadrage et l'ambiance."
    ), SCHEMA_PLAN_TETE, 1200)
    arc = [a.strip() for a in tete.get("arc", []) if isinstance(a, str) and a.strip()]
    arc_txt = "\n".join(f"{i}. {a}" for i, a in enumerate(arc, 1))
    # 2) Les nœuds, chapitre par chapitre (sinon la réponse dépasse la place du modèle et se coupe)
    def chapitre(x: dict) -> int:
        """intro et p0_* → 0 ; e<k>…, r<k>…, p<k>_* → k ; fins → n."""
        if x["id"] == "intro":
            return 0
        if x["id"].startswith("fin"):
            return n
        return int(re.match(r"[a-z]+(\d+)", x["id"]).group(1))
    groupes: dict[int, list[dict]] = {}
    for x in a_ecrire:
        groupes.setdefault(chapitre(x), []).append(x)
    par_id: dict = {}
    deja = ""
    for c in sorted(groupes):
        squelette = "\n".join(f"- {x['id']} : {x['role']}" for x in groupes[c])
        r = llm_json(regles_ecriture(h), base + (
            f"\nArc de l'histoire :\n{arc_txt}\n\n"
            + (f"Déjà prévu (nœuds précédents) :\n{deja}\n\n" if deja else "")
            + f"Voici les nœuds du chapitre {c + 1} (structure imposée), dans l'ordre :\n{squelette}\n\n"
            "Pour CHAQUE nœud (même id, même ordre) : « titre » court (pour un libellé de choix : le texte exact du "
            "choix, 3 à 8 mots), « resume » de 1 à 3 phrases (ce qui se passe), et « fiches » = les noms exacts des "
            f"fiches présentes, pris parmi : {noms}. Suis l'arc et enchaîne avec ce qui est déjà prévu."
        ), SCHEMA_PLAN_NOEUDS, 2500)
        for x in r.get("noeuds", []):
            if isinstance(x, dict) and x.get("id"):
                par_id[x["id"]] = x
        deja += "".join(f"- {x['id']} : {par_id.get(x['id'], {}).get('resume', '')}\n" for x in groupes[c]
                        if x["kind"] in ("intro", "recit", "situation", "resultat", "rencontre"))
        deja = deja[-2500:]
        pb.patch(H, h["id"], {"travail": f"Plan : chapitre {c + 1} sur {len(groupes)}"})
    plan = {"titre": tete.get("titre", ""), "description": tete.get("description", ""),
            "couverture_en": tete.get("couverture_en", ""), "arc": arc}
    sortie = []
    for x in noeuds:
        p = par_id.get(x["id"], {})
        sortie.append({**{k: x[k] for k in ("id", "kind", "role", "suite", "choix", "hasard", "objets", "aiguillage") if k in x},
                       "titre": (p.get("titre") or x["id"]).strip(), "resume": (p.get("resume") or "").strip(),
                       "fiches": [f for f in p.get("fiches", []) if isinstance(f, str)]})
    sortie[0]["arc"] = [a.strip() for a in plan.get("arc", []) if isinstance(a, str) and a.strip()]
    sortie[0]["inventaire"] = inv  # objets du pack (étoiles cachées + objets trouvés, avec leur fiche)
    titre = (h.get("titre") or "").strip() or plan["titre"].strip()
    pb.patch(H, h["id"], {"plan": sortie, "titre": titre, "annonce": h.get("annonce") or f"{titre}.",
                          "description": plan["description"].strip(), "couverture_en": plan["couverture_en"].strip(),
                          "travail": "", "erreur": ""})


def faire_plan(pb: PB, hid: str, _args: dict) -> None:
    h = pb.get(H, hid, "univers,fiches")
    u = h["expand"]["univers"]
    fiches = h.get("expand", {}).get("fiches", [])
    if h.get("mode") == "interactive":
        return plan_interactif(pb, h, u, fiches)
    n = max(3, min(20, int(h.get("nb_scenes") or 8)))
    noms = ", ".join(f["nom"] for f in fiches) or "aucune (invente si besoin)"
    user = (
        f"{contexte_univers(u, fiches)}\n\n"
        f"Idée de l'histoire : {h.get('idee') or 'libre, une aventure douce et drôle'}\n"
        + (f"Titre souhaité : {h['titre']}\n" if h.get("titre") else "")
        + f"\nPropose le plan d'une histoire SIMPLE (sans choix) en exactement {n} scènes : un début qui pose la "
        "situation, une difficulté qui monte, un moment fort, une fin heureuse et apaisante (pour le coucher). "
        "Pour chaque scène : un titre court, un résumé de 2 ou 3 phrases (ce qui se passe, qui agit, où), "
        f"et « fiches » = les noms exacts des fiches présentes dans la scène, pris parmi : {noms}. "
        "« description » : 1 ou 2 phrases pour présenter l'histoire aux parents. "
        "« couverture_en » : en anglais, une description visuelle de la couverture, 40 mots au plus : nomme les "
        "personnages principaux et le lieu par le NOM EXACT de leur fiche, sans décrire leur apparence (l'appli les "
        "remplace par leurs images), et décris l'action, le cadrage et l'ambiance."
    )
    plan = llm_json(regles_ecriture(h), user, SCHEMA_PLAN, 2000)
    scenes = [{"titre": s["titre"].strip(), "resume": s["resume"].strip(),
               "fiches": [x for x in s.get("fiches", []) if isinstance(x, str)]} for s in plan["scenes"]]
    titre = (h.get("titre") or "").strip() or plan["titre"].strip()
    pb.patch(H, hid, {
        "plan": scenes,
        "titre": titre,
        "annonce": h.get("annonce") or f"{titre}.",
        "description": plan["description"].strip(),
        "couverture_en": plan["couverture_en"].strip(),
        "travail": "",
        "erreur": "",
    })


LONGUEURS = {"intro": "entre 120 et 200 mots", "recit": "entre 120 et 200 mots, sans proposer de choix",
             "situation": "entre 100 et 180 mots, qui se termine par une question "
             "annonçant les choix possibles", "resultat": "entre 50 et 110 mots", "fin": "entre 120 et 200 mots, qui conclut "
             "l'histoire en douceur", "scene": "entre 120 et 200 mots",
             "rencontre": "entre 100 et 180 mots, qui lance le défi", "preparation": "entre 40 et 90 mots",
             "tour": "entre 20 et 50 mots, qui se termine par une question annonçant les choix",
             "tirage": "entre 20 et 50 mots, valable à n'importe quel tour"}


def ecrire_scenes(pb: PB, hid: str, args: dict) -> None:
    h = pb.get(H, hid, "univers,fiches")
    u = h["expand"]["univers"]
    fiches = h.get("expand", {}).get("fiches", [])
    par_nom = {f["nom"].lower(): f for f in fiches}
    plan = h.get("plan") or []
    if not plan:
        raise RuntimeError("Pas encore de plan : propose ou écris d'abord le plan.")
    inter = any("kind" in p for p in plan)
    # Scène n° ordre = nœud plan[ordre - 1] ; les aiguillages (silencieux) n'ont pas de scène
    valides = [i for i, p in enumerate(plan, 1) if p.get("kind") != "aiguillage"]
    existantes = {int(s["ordre"]): s for s in pb.list(S, f'histoire = "{hid}"', "ordre")}
    cible = args.get("scene")
    if cible is None:
        for ordre, sc in list(existantes.items()):
            if ordre not in valides:
                pb.delete(S, sc["id"])
                del existantes[ordre]
        a_faire = [i for i in valides if not (existantes.get(i) or {}).get("texte")]
    else:
        a_faire = [int(cible)]
    index = {p.get("id"): i for i, p in enumerate(plan, 1)}
    parents: dict = {}
    for i, p in enumerate(plan, 1):
        for t in [p.get("suite")] + [c["scene"] for c in p.get("choix", []) + p.get("hasard", [])]:
            if t:
                parents.setdefault(index.get(t), i)
    plan_txt = "\n".join(f"{p.get('id', i)}. {p['titre']} : {p['resume']}" for i, p in enumerate(plan, 1)
                         if p.get("kind") not in ("aiguillage", "entree"))
    arc = plan[0].get("arc") or []
    if arc:
        plan_txt = "Arc de l'histoire :\n" + "\n".join(f"- {a}" for a in arc) + "\n\nNœuds :\n" + plan_txt
    for rang, i in enumerate(a_faire, 1):
        p = plan[i - 1]
        pb.patch(H, hid, {"travail": f"Écriture de la scène {i} ({rang}/{len(a_faire)})"})
        presentes = [par_nom[n.lower()] for n in p.get("fiches", []) if n.lower() in par_nom]
        if p.get("kind") == "entree":
            # Entrée de menu : le libellé du choix, lu par la console
            data = {"histoire": hid, "ordre": i, "titre": p["titre"], "texte": p["titre"].rstrip(".") + ".",
                    "prompt_en": "", "fiches": []}
        else:
            if inter:
                par = parents.get(i)
                choix_fait = plan[par - 1]["titre"] if par and plan[par - 1].get("kind") == "entree" else ""
                avant_i = parents.get(par) if choix_fait else par
                if p.get("kind") == "recit" and par and plan[par - 1].get("kind") == "resultat":
                    # Plusieurs chemins se rejoignent : partir du dernier texte commun (la situation de l'étape)
                    avant_i = next((j for j in range(i - 1, 0, -1)
                                    if plan[j - 1].get("kind") in ("situation", "recit", "intro")), avant_i)
                avant = (existantes.get(avant_i) or {}).get("texte", "") if avant_i else ""
                longueur = LONGUEURS.get(p.get("kind", ""), LONGUEURS["scene"])
                quoi = f"le nœud « {p['id']} » ({p.get('role', '')}) : « {p['titre']} » — {p['resume']}"
            else:
                choix_fait = ""
                avant = (existantes.get(i - 1) or {}).get("texte", "")
                longueur = LONGUEURS["scene"] + (" et conclut l'histoire en douceur" if i == len(plan) else " sans conclure l'histoire")
                quoi = f"la scène {i} sur {len(plan)} : « {p['titre']} » — {p['resume']}"
            consigne = args.get("consigne", "") if cible is not None else ""
            user = (
                f"{contexte_univers(u, presentes or fiches)}\n\n"
                f"Titre de l'histoire : {h.get('titre', '')}\n"
                + ("C'est une histoire interactive : l'enfant choisit à chaque étape (ne propose pas d'autres choix que ceux du plan).\n" if inter else "")
                + f"Plan :\n{plan_txt}\n\n"
                + (f"Fin du texte précédent : « …{avant[-700:]} »\n" if avant else "C'est le début de l'histoire.\n")
                + (f"L'enfant vient de choisir : « {choix_fait} ».\n" if choix_fait else "")
                + f"\nÉcris maintenant {quoi}\n"
                + (f"Consigne pour cette version : {consigne}\n" if consigne else "")
                + f"« texte » : {longueur}, à lire à voix haute, qui enchaîne avec ce qui précède. "
                "« image_en » : en anglais, la description de l'illustration de ce moment, 60 mots au plus. Nomme chaque "
                "fiche présente par son NOM EXACT (tel qu'écrit dans sa fiche), sans décrire son apparence : l'appli la "
                "remplace par son image de référence. Décris seulement ce qui change dans ce moment : action, pose, "
                "expression, place dans le cadre, cadrage, lumière, et les éléments qui ne sont pas des fiches."
            )
            r = llm_json(regles_ecriture(h), user, SCHEMA_SCENE, 1200)
            data = {"histoire": hid, "ordre": i, "titre": p["titre"], "texte": r["texte"].strip(),
                    "prompt_en": r["image_en"].strip(), "fiches": [f["id"] for f in presentes]}
        if i in existantes:
            existantes[i] = pb.patch(S, existantes[i]["id"], data)
        else:
            existantes[i] = pb.create(S, data)
    pb.patch(H, hid, {"travail": "", "erreur": ""})


# ── Pack Telmi ─────────────────────────────────────────────────────────────────
def run(cmd: list[str], **kw) -> None:
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} a échoué : {r.stderr.decode('utf-8', 'replace')[-800:]}")


def image(src: Path | None, dest: Path, w: int, h: int, mode: str = "crop") -> None:
    if src is None:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x1e2440:s={w}x{h}",
             "-frames:v", "1", str(dest)])
        return
    if mode == "pad":  # image entière sur fond flou (couverture carrée -> écran titre 4:3)
        vf = (f"split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20[f];"
              f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease[i];[f][i]overlay=(W-w)/2:(H-h)/2")
    else:
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-frames:v", "1", str(dest)])


def voix(text: str, dest: Path, voix_piper: str = "", vitesse: float = 1.0) -> None:
    v = (voix_piper or "").strip() or PIPER_VOICE
    wav = dest.with_suffix(".wav")
    if PIPER_URL:
        payload = {"model": v, "voice": v, "input": text, "response_format": "wav", "speed": vitesse}
        req = urllib.request.Request(f"{PIPER_URL}/v1/audio/speech", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        if PIPER_API_KEY:
            req.add_header("Authorization", f"Bearer {PIPER_API_KEY}")
        try:
            with urllib.request.urlopen(req, timeout=300) as r, open(wav, "wb") as f:
                shutil.copyfileobj(r, f)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Piper : erreur {e.code} {e.read().decode('utf-8', 'replace')[:200]}") from None
        except OSError as e:
            raise RuntimeError(f"Piper injoignable ({e}) : vérifie « piper_url » dans reglages.json.") from None
    else:
        piper_local.dire(text, v, vitesse, wav)
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-vn", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-ar", "44100", "-ac", "1", "-b:a", "96k", str(dest)])
    wav.unlink()


def slug(text: str) -> str:
    a = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", a.lower()).strip("-") or "histoire"


def fabriquer_pack(pb: PB, hid: str, _args: dict) -> None:
    h = pb.get(H, hid, "univers")
    nom_univers = h.get("expand", {}).get("univers", {}).get("nom", "")
    scenes = sorted(pb.list(S, f'histoire = "{hid}"', "ordre"), key=lambda s: int(s["ordre"]))
    for s in scenes:
        s["ordre"] = int(s["ordre"])
    if not scenes:
        raise RuntimeError("Aucune scène écrite.")
    vides = [str(s["ordre"]) for s in scenes if not (s.get("texte") or "").strip()]
    if vides:
        raise RuntimeError(f"Scènes sans texte : {', '.join(vides)}")
    if not h.get("uuid"):
        h = pb.patch(H, hid, {"uuid": str(uuid.uuid4())})
    plan = h.get("plan") or []
    par_ordre = {s["ordre"]: s for s in scenes}
    inventaire: list[dict] = []
    if any("kind" in p for p in plan):
        # Histoire interactive : le graphe vient du plan, les textes des scènes (scène n° = nœud n°)
        enregistrements = {}
        graphe = {}
        for i, p in enumerate(plan, 1):
            g = {k: p[k] for k in ("suite", "choix", "hasard", "objets", "aiguillage") if k in p}
            if not p.get("aiguillage"):
                sc = par_ordre.get(i)
                if not sc:
                    raise RuntimeError(f"Scène « {p['titre']} » ({p['id']}) pas encore écrite.")
                g.update({"texte": sc["texte"], "image_ok": "1"})
                enregistrements[p["id"]] = sc
            graphe[p["id"]] = g
        inventaire = (plan[0].get("inventaire") or []) if plan else []
        depart = plan[0]["id"]
        # Une entrée de menu montre l'image de la scène où elle mène
        images = {n: (enregistrements.get(g.get("suite") or g["hasard"][0]["scene"]) if plan[i].get("kind") == "entree" else enregistrements.get(n))
                  for i, (n, g) in enumerate(graphe.items()) if n in enregistrements}
    else:
        noms = [f"scene{s['ordre']:02d}" for s in scenes]
        graphe = {n: {"texte": s["texte"], "image_ok": "1", **({"suite": noms[i + 1]} if i + 1 < len(noms) else {})}
                  for i, (n, s) in enumerate(zip(noms, scenes))}
        enregistrements = dict(zip(noms, scenes))
        images = dict(enregistrements)
        depart = noms[0]
    story = {
        "titre": h["titre"] or "Histoire", "uuid": h["uuid"], "annonce": h.get("annonce") or h["titre"],
        "depart": depart, "scenes": graphe,
        "objets": [{k: v for k, v in o.items() if k != "fiche"} for o in inventaire],
    }
    telmi.check_story(story)
    problemes, _fins = telmi.check_paths(story)
    if problemes:
        raise RuntimeError("Parcours invalide : " + " ; ".join(problemes))
    nodes, notes, keys = telmi.build_nodes(story)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        out = tmp / "pack"
        (out / "images").mkdir(parents=True)
        (out / "audios").mkdir()
        sources = tmp / "src"
        sources.mkdir()
        cache: dict[str, Path | None] = {}

        def source(rec: dict | None) -> Path | None:
            if not rec or not rec.get("image"):
                return None
            if rec["id"] not in cache:
                cache[rec["id"]] = pb.download(rec, rec["image"], sources / f"{rec['id']}{Path(rec['image']).suffix}")
            return cache[rec["id"]]

        avec_voix = [n for n in graphe if n in enregistrements]
        total = len(avec_voix) + 1
        pb.patch(H, hid, {"travail": f"Pack : voix de l'annonce (1/{total})"})
        vp = (h.get("voix") or "").strip()
        vitesse = max(0.7, min(1.4, float(h.get("vitesse") or 1)))
        voix(story["annonce"], out / "title.mp3", vp, vitesse)
        premiere = None
        for i, n in enumerate(avec_voix, 2):
            pb.patch(H, hid, {"travail": f"Pack : scène {enregistrements[n]['ordre']} ({i}/{total})"})
            src = source(images.get(n))
            premiere = premiere or src
            image(src, out / "images" / f"{keys[n]}.png", 640, 480)
            voix(enregistrements[n]["texte"], out / "audios" / f"{keys[n]}.mp3", vp, vitesse)
        for i, o in enumerate(inventaire):
            icone = None
            if o.get("fiche"):
                try:
                    icone = source(pb.get("hist_fiches", o["fiche"]))
                except RuntimeError:
                    icone = None
            image(icone, out / "images" / f"i{i}.png", 128, 128)
        couv = pb.download(h, h["couverture"], sources / f"couverture{Path(h['couverture']).suffix}") \
            if h.get("couverture") else premiere
        image(couv, out / "cover.png", 512, 512)
        if h.get("ecran_titre"):  # écran titre 4:3 dessiné à part
            titre_src = pb.download(h, h["ecran_titre"], sources / f"ecran_titre{Path(h['ecran_titre']).suffix}")
            image(titre_src, out / "title.png", 640, 480)
        else:
            image(couv, out / "title.png", 640, 480, "pad" if h.get("couverture") else "crop")
        metadata = {"title": story["titre"], "uuid": story["uuid"], "image": "cover.png",
                    "version": int(h.get("version") or 1), "category": h.get("categorie") or nom_univers,
                    "description": h.get("description", ""), "age": int(h.get("age") or 6)}
        for name, content in (("metadata.json", metadata), ("nodes.json", nodes), ("notes.json", notes)):
            (out / name).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        archive = tmp / f"{slug(story['titre'])}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(p for p in out.rglob("*") if p.is_file()):
                zf.write(f, f.relative_to(out).as_posix())
        pb.patch(H, hid, {"travail": "Pack : envoi"})
        pb.upload(H, hid, "pack", archive, "application/zip", {"travail": "", "erreur": ""})


# ── File des travaux ───────────────────────────────────────────────────────────
TRAVAUX = {"plan": (faire_plan, "Plan"), "ecrire": (ecrire_scenes, "Écriture"), "pack": (fabriquer_pack, "Pack")}
file_travaux: queue.Queue = queue.Queue()
en_file: dict[str, str] = {}  # histoire -> type de travail (en attente ou en cours)
verrou = threading.Lock()


def ouvrier() -> None:
    while True:
        kind, hid, token, args = file_travaux.get()
        pb = PB(token)
        try:
            pb.patch(H, hid, {"travail": f"{TRAVAUX[kind][1]} en cours…", "erreur": ""})
            TRAVAUX[kind][0](pb, hid, args)
        except Exception as e:  # noqa: BLE001 — tout est renvoyé à l'appli
            traceback.print_exc()
            try:
                pb.patch(H, hid, {"travail": "", "erreur": str(e)[:900]})
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        finally:
            with verrou:
                en_file.pop(hid, None)
            file_travaux.task_done()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _store(self, method: str) -> None:
        """Routes /store… : synchrones (une modification du store à la fois)."""
        pb = PB(self.headers.get("Authorization", ""))
        try:
            moi = pb.moi()
        except RuntimeError:
            return self._send(401, {"error": "Connexion expirée"})
        action = self.path.split("?")[0].strip("/").split("/")[1:] or [""]
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        try:
            if method == "GET" and action[0] == "depots":
                return self._send(200, {"depots": [{"repo": d["repo"], "nom": d["nom"], "admin": store.peut_gerer(d, moi)}
                                                   for d in store.DEPOTS]})
            n = int(self.headers.get("Content-Length") or 0)
            args: dict = {}
            h: dict = {}
            repo = (q.get("depot") or [""])[0]
            if method == "POST" and action[0] == "publier":
                args = json.loads(self.rfile.read(n) or b"{}")
                h = pb.get(H, str(args.get("histoire", "")))
                u = pb.get("hist_univers", h.get("univers", "")) if h.get("univers") else {}
                repo = u.get("store") or ""
            d = store.depot(repo)
            admin = store.peut_gerer(d, moi)
            with store.choisir(d["repo"]):
                if method == "GET":
                    return self._send(200, {**store.etat(), "admin": admin})
                if not admin:
                    return self._send(403, {"error": f"Tu ne gères pas le store « {d['nom']} »."})
                auteur = str(moi.get("name") or moi.get("username") or "")
                if action[0] == "envoyer":
                    if n > 400 * 1024 * 1024:
                        return self._send(413, {"error": "Zip trop gros (400 Mo au plus)."})
                    return self._send(200, {"pack": store.publier(self.rfile.read(n), auteur=auteur)})
                if action[0] == "publier":
                    if not h.get("pack"):
                        return self._send(400, {"error": "Fabrique d'abord le pack."})
                    with tempfile.TemporaryDirectory() as tmp:
                        data = pb.download(h, h["pack"], Path(tmp) / "pack.zip").read_bytes()
                    pack = store.publier(data, int(h.get("version") or 1), auteur=auteur)
                    pb.patch(H, h["id"], {"version": int(pack["version"])})
                    return self._send(200, {"pack": pack, "depot": d["repo"], "nom": d["nom"]})
                args = json.loads(self.rfile.read(n) or b"{}")
                if action[0] == "modifier":
                    return self._send(200, {"pack": store.modifier(str(args.get("uuid", "")), args)})
                uuids = [str(x) for x in args.get("uuids", [])]
                if action[0] in ("retirer", "remettre"):
                    return self._send(200, {"n": store.deplacer(uuids, action[0] == "retirer")})
                if action[0] == "supprimer":
                    return self._send(200, {"n": store.supprimer(uuids)})
                return self._send(404, {"error": "inconnu"})
        except (store.StoreErreur, RuntimeError, ValueError) as e:
            traceback.print_exc()
            return self._send(502, {"error": str(e)})

    def _sd(self) -> None:
        """Zip pour la carte SD : Stories/<dossier au nom de Telmi Sync>/… à extraire à la racine de la carte."""
        pb = PB(self.headers.get("Authorization", ""))
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        try:
            h = pb.get(H, (q.get("histoire") or [""])[0])
        except RuntimeError:
            return self._send(404, {"error": "Histoire introuvable"})
        if not h.get("pack"):
            return self._send(400, {"error": "Fabrique d'abord le pack."})
        with tempfile.TemporaryDirectory() as tmp:
            src = pb.download(h, h["pack"], Path(tmp) / "pack.zip")
            out = io.BytesIO()
            with zipfile.ZipFile(src) as zin:
                md = json.loads(zin.read("metadata.json"))
                dossier = nom_dossier_telmi(md.get("title", ""), md.get("uuid", ""), md.get("age"), md.get("category", ""))
                with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as zout:
                    for info in zin.infolist():
                        if not info.is_dir():
                            zout.writestr(f"Stories/{dossier}/{info.filename}", zin.read(info))
        data = out.getvalue()
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{urllib.parse.quote('SD - ' + dossier + '.zip')}")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/sd"):
            return self._sd()
        if self.path.startswith("/store"):
            return self._store("GET")
        if self.path.split("?")[0] in ("/etat", "/"):
            with verrou:
                self._send(200, {"file": len(en_file), "travaux": en_file})
        else:
            self._send(404, {"error": "inconnu"})

    def do_POST(self):  # noqa: N802
        if self.path.startswith("/store"):
            return self._store("POST")
        kind = self.path.strip("/").split("?")[0]
        if kind not in TRAVAUX:
            return self._send(404, {"error": "inconnu"})
        token = self.headers.get("Authorization", "")
        try:
            args = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            hid = str(args["histoire"])
            assert re.fullmatch(r"[a-z0-9]{15}", hid)
        except (ValueError, KeyError, AssertionError):
            return self._send(400, {"error": "histoire manquante"})
        pb = PB(token)
        try:
            pb.get(H, hid)
        except RuntimeError:
            return self._send(404, {"error": "histoire introuvable pour ce compte"})
        with verrou:
            if hid in en_file:
                return self._send(409, {"error": "Un travail est déjà en cours sur cette histoire."})
            en_file[hid] = kind
            position = len(en_file)
        attente = f"En file d'attente ({position - 1} avant)" if position > 1 else f"{TRAVAUX[kind][1]} : démarrage…"
        try:
            pb.patch(H, hid, {"travail": attente, "erreur": ""})
        except RuntimeError as e:
            with verrou:
                en_file.pop(hid, None)
            return self._send(502, {"error": str(e)})
        file_travaux.put((kind, hid, token, args))
        self._send(202, {"ok": True, "position": position})

    def log_message(self, fmt, *a):  # journal compact
        sys.stderr.write("conteur: " + (fmt % a) + "\n")


if __name__ == "__main__":
    threading.Thread(target=ouvrier, daemon=True).start()
    print(f"Conteur prêt sur le port {PORT} (PB {PB_URL}, modèle {LLM_URL}, Piper {PIPER_URL or "local"} voix {PIPER_VOICE})")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
