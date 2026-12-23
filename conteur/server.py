#!/usr/bin/env python3
"""Conteur de l'Atelier d'histoires : écrit les histoires avec le modèle local et fabrique les packs Telmi.

Service interne lancé par atelier.py, qui le relaie sur /conteur/ après avoir vérifié la connexion. Le jeton
PocketBase de la personne est gardé le temps du travail : le conteur lit et écrit les fiches, le plan et les scènes avec ses droits.

    POST /plan   {"histoire": id}                → propose un plan (titre, scènes) à partir de l'idée et des fiches
         + "action": refaire (+ "cibles"), ajouter ou retirer (+ "etape") → modifie le plan, garde le reste
    POST /ranger {"histoire": id}                → remet les scènes dans l'ordre du plan
    POST /ecrire {"histoire": id, "cle": étape?} → écrit les scènes sans texte (ou réécrit celle de cette étape)
    POST /pack   {"histoire": id}                → voix Piper + images + pack Telmi (zip) enregistré sur l'histoire
    POST /ecouter {"scene": id}                  → la scène lue (mp3), ou un essai de voix {"texte", "voix", "hauteur", "vitesse"}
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
import wave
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


# ── Dialogues : une scène = une suite de répliques, chacune dite par le conteur ou par un personnage ──
CONTEUR = "Conteur"


def schema_dialogue(noms: list[str]) -> dict:
    return {"type": "object", "required": ["repliques", "image_en"], "properties": {
        "repliques": {"type": "array", "minItems": 1, "maxItems": 40, "items": {
            "type": "object", "properties": {"qui": {"type": "string", "enum": [CONTEUR, *noms]}, "texte": {"type": "string"}},
            "required": ["qui", "texte"]}},
        "image_en": {"type": "string"}}}


def consigne_dialogue(noms: list[str], longueur: str) -> str:
    return (
        f"« repliques » : la scène ({longueur} en tout), découpée dans l'ordre où elle sera lue à voix haute. « qui » : "
        f"« {CONTEUR} » pour le récit, ou le nom du personnage qui parle ({', '.join(noms)}). Chaque personnage a sa propre voix : "
        "sa réplique contient seulement les mots qu'il prononce, sans guillemets, sans son nom et sans « dit-il ». Le conteur raconte "
        "tout le reste, et rapporte les paroles de ceux qui ne sont pas dans cette liste. Fais vraiment parler les personnages présents "
        "dans la scène, avec leur caractère : au moins deux répliques, et un personnage seul peut penser tout haut. Un personnage absent ne parle pas. "
    )


def lire_repliques(brut: list, par_nom: dict[str, dict]) -> list[dict]:
    """Réponse du modèle → [{cle, qui (id de fiche, vide = conteur), texte}] ; deux répliques de suite du conteur sont réunies."""
    sortie: list[dict] = []
    for x in brut:
        texte = re.sub(r'^[\s«»"“”—–-]+|[\s«»"“”]+$', "", str(x.get("texte") or "")) if x.get("qui") != CONTEUR else str(x.get("texte") or "").strip()
        if not texte:
            continue
        qui = (par_nom.get(str(x.get("qui") or "").lower()) or {}).get("id", "")
        if not qui and sortie and not sortie[-1]["qui"]:
            sortie[-1]["texte"] += " " + texte
        else:
            sortie.append({"cle": cle_neuve(), "qui": qui, "texte": texte})
    return sortie


def assembler(repliques: list[dict], noms: dict[str, str]) -> str:
    """Le texte entier de la scène (même forme que dans l'appli) : relu par le modèle pour la suite, et compté dans l'appli."""
    return "\n".join(f"{noms[r['qui']]} : « {r['texte']} »" if r.get("qui") in noms else r["texte"] for r in repliques)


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
NOMS_DEFI = {"combat": "un combat", "apprivoiser": "apprivoiser quelqu'un", "epreuve": "une épreuve"}


def texte_defis(defis: dict) -> str:
    liste = ", ".join(f"étape {k} : {NOMS_DEFI[d['type']]}" + (f" ({d['adversaire']})" if d.get("adversaire") else "")
                      for k, d in sorted(defis.items()))
    return (f"Certaines étapes contiennent un DÉFI ({liste}) : l'enfant peut l'affronter ou l'éviter. Le défi se joue en tours, "
            "avec des tirages au sort ; quelle que soit l'issue, l'aventure reprend sa route (ce n'est pas la fin).\n")


# ── Repères : chaque étape du plan a une clé, et sa scène la porte aussi ───────
# On peut donc déplacer, ajouter ou retirer des étapes sans perdre les scènes déjà écrites.
def cle_neuve() -> str:
    return uuid.uuid4().hex[:10]


def avec_cles(plan: list[dict]) -> list[dict]:
    """Un plan d'avant les clés prend n1, n2… : ses scènes, sans clé, se retrouvent par leur numéro (même règle dans l'appli)."""
    return [{**p, "cle": p.get("cle") or f"n{i}"} for i, p in enumerate(plan, 1)]


def aligner(pb: PB, hid: str, plan: list[dict]) -> dict[int, dict]:
    """Remet chaque scène au numéro de son étape et efface celles dont l'étape n'existe plus. Renvoie {numéro: scène}."""
    place = {p["cle"]: i for i, p in enumerate(plan, 1) if p.get("kind") != "aiguillage"}
    sortie: dict[int, dict] = {}
    scenes = pb.list(S, f'histoire = "{hid}"', "ordre")
    if any("cle" not in sc for sc in scenes):  # sans ce champ, on ne sait plus à quelle étape va une scène : ne rien toucher
        raise RuntimeError("La base de données est plus ancienne que l'appli (champ hist_scenes.cle absent) : redémarre l'Atelier.")
    if not plan:
        return {int(sc["ordre"]): sc for sc in scenes}
    for sc in scenes:
        cle = sc.get("cle") or f"n{int(sc['ordre'])}"
        i = place.get(cle)
        if not i or i in sortie:
            pb.delete(S, sc["id"])
        elif int(sc["ordre"]) != i or sc.get("cle") != cle:
            sortie[i] = pb.patch(S, sc["id"], {"ordre": i, "cle": cle})
        else:
            sortie[i] = sc
    return sortie


def ranger(pb: PB, hid: str, _args: dict) -> None:
    """Après un changement du plan fait à la main."""
    plan = avec_cles(pb.get(H, hid).get("plan") or [])
    aligner(pb, hid, plan)
    pb.patch(H, hid, {"plan": plan, "travail": "", "erreur": ""})


# ── Histoire interactive : structure par le code (interactif.py), titres et résumés par le modèle ──
def structure(h: dict, fiches: list[dict], defis: dict[int, dict], etapes: list[dict] | None = None) -> tuple[list, list, list, dict]:
    """(nœuds, inventaire, étapes, défis avec le nom des adversaires)"""
    obj = [f for f in fiches if f.get("type") == "objet"]
    objets = [{"id": f["id"], "nom": f["nom"], "cle": f"o{i}"}
              for i, f in enumerate([f for f in obj if interactif.usage_objet(f) == "objet"], 1)]
    jauges = [{"id": f["id"], "nom": f["nom"], "cle": f"j{i}", "role": (f.get("role") or "").strip()}
              for i, f in enumerate([f for f in obj if interactif.usage_objet(f) == "jauge"], 1)]
    if etapes is None:
        m = h.get("recits")
        etapes = interactif.etapes_defaut(int(h.get("nb_scenes") or 3), objets, 2 if m in (None, "") else int(m), jauges)
    n = len(etapes) - 1
    noeuds = interactif.squelette_quete(n, objets, jauges=jauges, etapes=etapes)
    inv = interactif.inventaire(noeuds, objets, n, jauges)
    if defis:
        adversaires = {d.get("adversaire") for d in defis.values()}
        nom = {f["id"]: f["nom"] for f in fiches}
        hero = next((f for f in fiches if f.get("type") == "personnage" and f["id"] not in adversaires), None)
        defis = {k: {**d, "adversaire": nom.get(d.get("adversaire") or "")} for k, d in defis.items()}
        noeuds, extra = interactif.appliquer_defis(noeuds, n, objets, jauges, defis, hero["nom"] if hero else None, etapes)
        inv = interactif.inventaire(noeuds, objets, n, jauges) + extra
    return noeuds, inv, etapes, defis


def consigne_interactive(h: dict, u: dict, fiches: list[dict], defis: dict) -> str:
    return (
        f"{contexte_univers(u, fiches)}\n\n"
        f"Idée de l'histoire : {h.get('idee') or 'libre, une aventure douce et drôle'}\n"
        + (f"Titre souhaité : {h['titre']}\n" if h.get("titre") else "")
        + "\nC'est une histoire INTERACTIVE (« dont tu es le héros ») : l'enfant choisit à chaque étape, mais c'est "
        "d'abord une AVENTURE et une HISTOIRE, avec un vrai fil du début à la fin.\n"
        + (texte_defis(defis) if defis else "")
    )


def ecrire_noeuds(pb: PB, h: dict, base: str, fiches: list[dict], noeuds: list[dict], n: int, arc: list[str],
                  garde: dict[str, dict], anciens: dict[str, str]) -> list[dict]:
    """Titres et résumés, chapitre par chapitre (sinon la réponse dépasse la place du modèle et se coupe).
    garde : nœuds déjà écrits, repris tels quels ; anciens : résumés d'une version refusée."""
    arc_txt = "\n".join(f"{i}. {a}" for i, a in enumerate(arc, 1))
    noms = ", ".join(f["nom"] for f in fiches if f.get("type") != "objet") or "aucune (invente si besoin)"
    groupes: dict[int, list[dict]] = {}
    for x in noeuds:
        if x["kind"] != "aiguillage":
            groupes.setdefault(interactif.chapitre(x["id"], n), []).append(x)
    par_id = dict(garde)
    fil = ("intro", "recit", "situation", "resultat", "rencontre", "fin")
    resume = lambda liste: "".join(f"- {x['id']} : {par_id[x['id']]['resume']}\n" for x in liste if x["kind"] in fil and par_id.get(x["id"], {}).get("resume"))  # noqa: E731
    deja = ""
    restants = [c for c in sorted(groupes) if any(x["id"] not in garde for x in groupes[c])]
    for c in sorted(groupes):
        manque = [x for x in groupes[c] if x["id"] not in garde]
        if manque:
            pb.patch(H, h["id"], {"travail": f"Plan : chapitre {c + 1} ({restants.index(c) + 1} sur {len(restants)})"})
            squelette = "\n".join(f"- {x['id']} : {x['role']}" for x in manque)
            meme = "".join(f"- {x['id']} : {par_id[x['id']]['titre']}. {par_id[x['id']]['resume']}\n" for x in groupes[c] if x["id"] in garde)
            suite = resume(groupes.get(c + 1, []))[:1200]
            refuse = "".join(f"- {anciens[x['id']]}\n" for x in manque if anciens.get(x["id"]))[:1200]
            r = llm_json(regles_ecriture(h), base + (
                f"\nArc de l'histoire :\n{arc_txt}\n\n"
                + (f"Déjà prévu (nœuds précédents) :\n{deja}\n\n" if deja else "")
                + (f"Déjà fixé dans ce chapitre (n'y touche pas, reste cohérent avec) :\n{meme}\n" if meme else "")
                + (f"Déjà fixé pour la suite (amène l'histoire jusque-là) :\n{suite}\n" if suite else "")
                + (f"Version refusée (propose autre chose) :\n{refuse}\n" if refuse else "")
                + f"Voici les nœuds du chapitre {c + 1} (structure imposée), dans l'ordre :\n{squelette}\n\n"
                "Pour CHAQUE nœud (même id, même ordre) : « titre » court (pour un libellé de choix : le texte exact du "
                "choix, 3 à 8 mots), « resume » de 1 à 3 phrases (ce qui se passe), et « fiches » = les noms exacts des "
                f"fiches présentes, pris parmi : {noms}. Suis l'arc et enchaîne avec ce qui est déjà prévu."
            ), SCHEMA_PLAN_NOEUDS, 2500)
            for x in r.get("noeuds", []):
                if isinstance(x, dict) and x.get("id") and x["id"] not in garde:
                    par_id[x["id"]] = {"titre": (x.get("titre") or "").strip(), "resume": (x.get("resume") or "").strip(),
                                       "fiches": [f for f in x.get("fiches") or [] if isinstance(f, str)]}
        deja = (deja + resume(groupes[c]))[-2500:]
    sortie = []
    for x in noeuds:
        p = par_id.get(x["id"], {})
        sortie.append({**{k: x[k] for k in ("id", "kind", "role", "suite", "choix", "hasard", "objets", "aiguillage", "defi") if k in x},
                       "cle": p.get("cle") or cle_neuve(), **({"verrou": True} if p.get("verrou") else {}),
                       "titre": p.get("titre") or x["id"], "resume": p.get("resume") or "", "fiches": p.get("fiches") or []})
    return sortie


def demander_arc(h: dict, base: str, n: int, fixes: dict[int, str] | None = None) -> dict:
    """Le titre, la présentation et l'arc (une phrase par chapitre)."""
    impose = "".join(f"- chapitre {c + 1} : {a}\n" for c, a in sorted((fixes or {}).items()))
    return llm_json(regles_ecriture(h), base + (
        f"\nÉcris d'abord l'« arc » de l'histoire en {n + 1} chapitres, une phrase chacun (chapitre 1 : départ et "
        f"lancement de la quête ; chapitres suivants : voyage et une difficulté chacun, qui monte en intensité ; "
        f"dernier : arrivée au but et dénouement). « description » : 1 ou 2 phrases pour présenter l'histoire aux "
        "parents. « couverture_en » : en anglais, description visuelle de la couverture, 40 mots au plus : nomme les fiches "
        "par leur NOM EXACT sans décrire leur apparence (l'appli les remplace par leurs images), décris l'action, le cadrage et l'ambiance."
        + (f"\nCes chapitres sont déjà fixés, recopie-les à leur place et accorde les autres avec eux :\n{impose}" if impose else "")
    ), SCHEMA_PLAN_TETE, 1200)


def liste_arc(tete: dict) -> list[str]:
    return [a.strip() for a in tete.get("arc", []) if isinstance(a, str) and a.strip()]


def plan_interactif(pb: PB, h: dict, u: dict, fiches: list[dict]) -> None:
    """Une nouvelle quête à choix."""
    noeuds, inv, etapes, defis = structure(h, fiches, interactif.lire_defis(h.get("defi")))
    base = consigne_interactive(h, u, fiches, defis)
    tete = demander_arc(h, base, len(etapes) - 1)
    arc = liste_arc(tete)
    sortie = ecrire_noeuds(pb, h, base, fiches, noeuds, len(etapes) - 1, arc, {}, {})
    sortie[0].update({"arc": arc, "inventaire": inv, "etapes": etapes})  # inventaire : objets du pack, avec leur fiche
    titre = (h.get("titre") or "").strip() or tete.get("titre", "").strip()
    pb.patch(H, h["id"], {"plan": sortie, "titre": titre, "annonce": h.get("annonce") or f"{titre}.",
                          "description": tete.get("description", "").strip(), "couverture_en": tete.get("couverture_en", "").strip()})
    aligner(pb, h["id"], sortie)
    pb.patch(H, h["id"], {"travail": "", "erreur": ""})


def modifier_interactif(pb: PB, h: dict, u: dict, fiches: list[dict], args: dict) -> None:
    """Ajoute, retire ou refait des étapes. Le code recalcule les chemins ; seuls les textes manquants sont écrits."""
    plan = avec_cles(h["plan"])
    etapes = interactif.etapes_du_plan(plan)
    arc = list(plan[0].get("arc") or [])
    n = len(etapes) - 1
    action, k = args["action"], int(args.get("etape") or 0)
    corresp = {j: j for j in range(n + 1)}
    refaits: set[str] = set()
    if action == "ajouter":
        if n >= interactif.ETAPES_MAX:
            raise RuntimeError(f"{interactif.ETAPES_MAX} étapes au plus.")
        if not 0 <= k <= n:
            raise RuntimeError("Étape inconnue.")
        etapes = interactif.ajouter_etape(etapes, k)
        corresp = {j: j if j <= k else j + 1 for j in range(n + 1)}
    elif action == "retirer":
        if n <= 2:
            raise RuntimeError("Une histoire à choix garde au moins 2 étapes.")
        if not 1 <= k <= n:
            raise RuntimeError("Étape inconnue.")
        etapes = interactif.retirer_etape(etapes, k)
        corresp = {j: j if j < k else j - 1 for j in range(n + 1) if j != k}
    else:
        cibles = args.get("cibles")
        refaits = {x["cle"] for x in plan if x["kind"] != "aiguillage" and (x["cle"] in cibles if cibles else not x.get("verrou"))}
        if not refaits:
            raise RuntimeError("Toutes les étapes sont verrouillées : ouvre le cadenas de celles à refaire.")
    # Les défis suivent leur étape
    bruts = {j or n: d for j, d in interactif.lire_defis(h.get("defi")).items()}
    bruts = {corresp[j]: {**d, "etape": corresp[j]} for j, d in bruts.items() if j in corresp}
    noeuds, inv, etapes, defis = structure(h, fiches, bruts, etapes)
    n = len(etapes) - 1
    par_id = {x["id"]: x for x in noeuds}
    garde, anciens, changees = {}, {}, set()
    for x in plan:
        ident = interactif.renommer(x["id"], corresp)
        if x["kind"] == "situation" and ident in par_id:
            avant = x.get("defi") or any(y["id"] == x["id"].replace("e", "d") + "_tour" for y in plan)
            apres = par_id[ident].get("defi")
            if bool(avant) != bool(apres) or (isinstance(avant, str) and avant != apres):
                changees.add(interactif.chapitre(ident, n))  # défi ajouté, retiré ou changé : l'étape est à réécrire
    for x in plan:
        ident = interactif.renommer(x["id"], corresp)
        if x["kind"] == "aiguillage" or ident not in par_id:
            continue
        if x["cle"] in refaits or (ident[0] in "erd" and interactif.chapitre(ident, n) in changees):
            anciens[ident] = f"{x['titre']}. {x['resume']}"
        else:
            garde[ident] = {c: x.get(c) for c in ("titre", "resume", "fiches", "cle", "verrou")}
    base = consigne_interactive(h, u, fiches, defis)
    if action == "retirer":
        arc = arc[:k] + arc[k + 1:]
    elif action == "ajouter":
        voisins = " ".join(f"Chapitre {t} : « {arc[i]} »" for t, i in (("d'avant", k), ("d'après", k + 1)) if i < len(arc))
        r = llm_json(regles_ecriture(h), base + f"\nOn ajoute un chapitre à l'arc. {voisins}\n« chapitre » : le nouveau chapitre, en une "
                     "phrase, avec une difficulté nouvelle, qui s'enchaîne avec ses voisins.",
                     {"type": "object", "properties": {"chapitre": {"type": "string"}}, "required": ["chapitre"]}, 300)
        arc.insert(k + 1, r["chapitre"].strip())
    elif not args.get("cibles"):
        fixes = {c: a for c, a in enumerate(arc) if all(x["id"] in garde for x in noeuds if x["kind"] != "aiguillage" and interactif.chapitre(x["id"], n) == c)}
        neuf = liste_arc(demander_arc(h, base, n, fixes))
        if len(neuf) == n + 1:
            arc = [fixes.get(c, a) for c, a in enumerate(neuf)]
    sortie = ecrire_noeuds(pb, h, base, fiches, noeuds, n, arc, garde, anciens)
    sortie[0].update({"arc": arc, "inventaire": inv, "etapes": etapes})
    # Le plan d'abord : si on s'arrête ici, aucune scène n'est perdue (elles sont rangées avant chaque écriture et chaque pack)
    pb.patch(H, h["id"], {"plan": sortie, "nb_scenes": n, "defi": [bruts[j] for j in sorted(bruts)]})
    aligner(pb, h["id"], sortie)
    pb.patch(H, h["id"], {"travail": "", "erreur": ""})


def refaire_simple(pb: PB, h: dict, u: dict, fiches: list[dict], args: dict) -> None:
    """Histoire simple : de nouvelles étapes à la place de celles qui ne sont pas verrouillées (ou des seules « cibles »)."""
    plan = avec_cles(h["plan"])
    cibles = args.get("cibles")
    a_refaire = [i for i, p in enumerate(plan) if (p["cle"] in cibles if cibles else not p.get("verrou"))]
    if not a_refaire:
        raise RuntimeError("Toutes les étapes sont verrouillées : ouvre le cadenas de celles à refaire.")
    noms = ", ".join(f["nom"] for f in fiches) or "aucune (invente si besoin)"
    lignes, refuse = [], []
    for i, p in enumerate(plan):
        if i in a_refaire:
            lignes.append(f"{i + 1}. [À ÉCRIRE]" + (" (la FIN : tout s'arrange, l'histoire se termine)" if i == len(plan) - 1 else ""))
            if p.get("resume"):
                refuse.append(f"- {p['titre']} : {p['resume']}")
        else:
            lignes.append(f"{i + 1}. {p['titre']} : {p['resume']}")
    c = len(a_refaire)
    schema = {"type": "object", "properties": {"scenes": {**SCHEMA_PLAN["properties"]["scenes"], "minItems": c, "maxItems": c}}, "required": ["scenes"]}
    r = llm_json(regles_ecriture(h), (
        f"{contexte_univers(u, fiches)}\n\n"
        f"Titre : {h.get('titre', '')}\nIdée de l'histoire : {h.get('idee') or 'libre, une aventure douce et drôle'}\n\n"
        "Voici le plan d'une histoire SIMPLE (sans choix), une ligne par scène :\n" + "\n".join(lignes) + "\n\n"
        + ("Version refusée de ces scènes (propose autre chose) :\n" + "\n".join(refuse) + "\n\n" if refuse else "")
        + f"Écris seulement les {c} scènes marquées [À ÉCRIRE], dans l'ordre. Les autres sont fixées : enchaîne avec celle d'avant "
        "et amène celle d'après, sans les répéter. La dernière scène du plan est une fin heureuse et apaisante. "
        "Pour chaque scène : un titre court, un résumé de 2 ou 3 phrases (ce qui se passe, qui agit, où), "
        f"et « fiches » = les noms exacts des fiches présentes dans la scène, pris parmi : {noms}."
    ), schema, 2000)
    neuves = r.get("scenes", [])
    if len(neuves) < c:
        raise RuntimeError("Le modèle n'a pas proposé toutes les étapes demandées, relance.")
    for i, x in zip(a_refaire, neuves):
        plan[i] = {"cle": cle_neuve(), "titre": x["titre"].strip(), "resume": x["resume"].strip(),
                   "fiches": [f for f in x.get("fiches", []) if isinstance(f, str)]}
    pb.patch(H, h["id"], {"plan": plan})
    aligner(pb, h["id"], plan)
    pb.patch(H, h["id"], {"travail": "", "erreur": ""})


def faire_plan(pb: PB, hid: str, args: dict) -> None:
    """Sans action : un nouveau plan. action = refaire (cibles, sinon tout ce qui n'est pas verrouillé), ajouter ou retirer (etape)."""
    h = pb.get(H, hid, "univers,fiches")
    u = h["expand"]["univers"]
    fiches = h.get("expand", {}).get("fiches", [])
    if args.get("action"):
        if not h.get("plan"):
            raise RuntimeError("Pas encore de plan.")
        if any("kind" in p for p in h["plan"]):
            return modifier_interactif(pb, h, u, fiches, args)
        return refaire_simple(pb, h, u, fiches, args)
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
    scenes = [{"cle": cle_neuve(), "titre": s["titre"].strip(), "resume": s["resume"].strip(),
               "fiches": [x for x in s.get("fiches", []) if isinstance(x, str)]} for s in plan["scenes"]]
    titre = (h.get("titre") or "").strip() or plan["titre"].strip()
    pb.patch(H, hid, {
        "plan": scenes,
        "titre": titre,
        "annonce": h.get("annonce") or f"{titre}.",
        "description": plan["description"].strip(),
        "couverture_en": plan["couverture_en"].strip(),
    })
    aligner(pb, hid, scenes)
    pb.patch(H, hid, {"travail": "", "erreur": ""})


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
    plan = avec_cles(plan)
    noms = {f["id"]: f["nom"] for f in fiches if f.get("type") == "personnage"}
    parleurs = list(noms.values()) if h.get("dialogues") else []
    # Scène n° ordre = nœud plan[ordre - 1] ; les aiguillages (silencieux) n'ont pas de scène
    existantes = aligner(pb, hid, plan)
    cible = next((i for i, p in enumerate(plan, 1) if p["cle"] == args.get("cle")), None)
    if cible is None:
        if args.get("cle"):
            raise RuntimeError("Cette scène n'est plus dans le plan.")
        a_faire = [i for i, p in enumerate(plan, 1) if p.get("kind") != "aiguillage" and not (existantes.get(i) or {}).get("texte")]
    else:
        a_faire = [cible]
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
            data = {"histoire": hid, "ordre": i, "cle": p["cle"], "titre": p["titre"], "texte": p["titre"].rstrip(".") + ".",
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
                + (consigne_dialogue(parleurs, longueur) if parleurs else f"« texte » : {longueur}, à lire à voix haute, qui enchaîne avec ce qui précède. ")
                +
                "« image_en » : en anglais, la description de l'illustration de ce moment, 60 mots au plus. Nomme chaque "
                "fiche présente par son NOM EXACT (tel qu'écrit dans sa fiche), sans décrire son apparence : l'appli la "
                "remplace par son image de référence. Décris seulement ce qui change dans ce moment : action, pose, "
                "expression, place dans le cadre, cadrage, lumière, et les éléments qui ne sont pas des fiches."
            )
            r = llm_json(regles_ecriture(h), user, schema_dialogue(parleurs) if parleurs else SCHEMA_SCENE, 2000 if parleurs else 1200)
            repliques = lire_repliques(r["repliques"], par_nom) if parleurs else []
            if parleurs:
                r["texte"] = assembler(repliques, noms)
            data = {"histoire": hid, "ordre": i, "cle": p["cle"], "titre": p["titre"], "texte": r["texte"].strip(),
                    "repliques": repliques, "enregistrements": None, "sons": [],  # une voix enregistrée ne va plus avec un texte réécrit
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


PAUSE = 0.35  # secondes entre deux répliques


def piper(text: str, wav: Path, v: str, vitesse: float) -> None:
    v = (v or "").strip() or PIPER_VOICE
    vitesse = max(0.5, min(2.0, vitesse))
    if not PIPER_URL:
        return piper_local.dire(text, v, vitesse, wav)
    nom, _, locuteur = v.partition("#")
    payload = {"model": nom, "voice": nom, "input": text, "response_format": "wav", "speed": vitesse, **({"speaker": locuteur} if locuteur else {})}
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


def normaliser(src: Path, dest: Path, hauteur: float = 0) -> None:
    """Même volume partout, en wav mono 44,1 kHz. hauteur : en demi-tons, sans changer la durée."""
    f = 2 ** (max(-6.0, min(6.0, hauteur)) / 12)
    ton = f"aresample=44100,asetrate={round(44100 * f)},aresample=44100,atempo={1 / f:.5f}," if abs(f - 1) > 0.001 else ""
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vn", "-af", f"{ton}loudnorm=I=-16:TP=-1.5:LRA=11",
         "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dest)])


class Voix:
    """Fabrique les sons d'une histoire : voix enregistrée si elle existe, sinon Piper avec la voix du conteur ou du personnage."""

    def __init__(self, pb: PB, h: dict, dossier: Path):
        self.pb, self.dossier = pb, dossier
        self.voix = (h.get("voix") or "").strip()
        self.vitesse = max(0.7, min(1.4, float(h.get("vitesse") or 1)))
        self.fiches = {f["id"]: f for f in pb.list("hist_fiches", f'univers = "{h["univers"]}" && type = "personnage"')} if h.get("univers") else {}
        self.n = 0

    def lire(self, texte: str, qui: str = "") -> Path:
        """Texte lu par Piper. La voix vide d'un personnage est celle du conteur ; sa vitesse s'ajoute à celle de l'histoire."""
        f = self.fiches.get(qui) or {}
        self.n += 1
        brut, wav = self.dossier / f"v{self.n}.brut", self.dossier / f"v{self.n}.wav"
        piper(texte, brut, f.get("voix") or self.voix, self.vitesse * float(f.get("voix_vitesse") or 1))
        normaliser(brut, wav, float(f.get("voix_hauteur") or 0))
        brut.unlink()
        return wav

    def enregistre(self, rec: dict, fichier: str, quoi: str) -> Path:
        self.n += 1
        brut, wav = self.dossier / f"brut{self.n}{Path(fichier).suffix}", self.dossier / f"v{self.n}.wav"
        self.pb.download(rec, fichier, brut)
        try:
            normaliser(brut, wav)
        except RuntimeError as e:
            raise RuntimeError(f"Voix enregistrée illisible ({quoi}) : refais-la ou retire-la. {str(e)[-200:]}") from None
        brut.unlink()
        return wav

    def scene(self, sc: dict, dest: Path) -> None:
        sons = {c: e["fichier"] for c, e in (sc.get("enregistrements") or {}).items() if e.get("fichier") in (sc.get("sons") or [])}
        quoi = f"scène {sc['ordre']}"
        if "scene" in sons:
            morceaux = [self.enregistre(sc, sons["scene"], quoi)]
        elif sc.get("repliques"):
            morceaux = [self.enregistre(sc, sons[r["cle"]], quoi) if r.get("cle") in sons else self.lire(r["texte"], r.get("qui") or "")
                        for r in sc["repliques"] if (r.get("texte") or "").strip() or r.get("cle") in sons]
        else:
            morceaux = [self.lire(sc["texte"])]
        self.finir(morceaux, dest)

    def annonce(self, h: dict, texte: str, dest: Path) -> None:
        self.finir([self.enregistre(h, h["annonce_son"], "annonce") if h.get("annonce_son") else self.lire(texte)], dest)

    def finir(self, morceaux: list[Path], dest: Path) -> None:
        """Met les morceaux bout à bout, avec une courte pause, en mp3."""
        tout = self.dossier / "tout.wav"
        with wave.open(str(tout), "wb") as w:
            w.setparams((1, 2, 44100, 0, "NONE", ""))
            for i, m in enumerate(morceaux):
                if i:
                    w.writeframes(b"\0\0" * int(44100 * PAUSE))
                with wave.open(str(m), "rb") as r:
                    w.writeframes(r.readframes(r.getnframes()))
                m.unlink()
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tout), "-b:a", "96k", str(dest)])


def slug(text: str) -> str:
    a = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", a.lower()).strip("-") or "histoire"


def fabriquer_pack(pb: PB, hid: str, _args: dict) -> None:
    h = pb.get(H, hid, "univers")
    nom_univers = h.get("expand", {}).get("univers", {}).get("nom", "")
    plan = avec_cles(h.get("plan") or [])
    scenes = [{**sc, "ordre": i} for i, sc in sorted(aligner(pb, hid, plan).items())]
    if not scenes:
        raise RuntimeError("Aucune scène écrite.")
    vides = [str(s["ordre"]) for s in scenes if not (s.get("texte") or "").strip()]
    if vides:
        raise RuntimeError(f"Scènes sans texte : {', '.join(vides)}")
    if not h.get("uuid"):
        h = pb.patch(H, hid, {"uuid": str(uuid.uuid4())})
    par_ordre = {s["ordre"]: s for s in scenes}
    if len(par_ordre) < sum(1 for p in plan if p.get("kind") != "aiguillage"):
        raise RuntimeError("Des étapes du plan ne sont pas encore écrites : « Écrire les manquantes », puis refais le pack.")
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
        voix = Voix(pb, h, sources)
        voix.annonce(h, story["annonce"], out / "title.mp3")
        premiere = None
        for i, n in enumerate(avec_voix, 2):
            pb.patch(H, hid, {"travail": f"Pack : scène {enregistrements[n]['ordre']} ({i}/{total})"})
            src = source(images.get(n))
            premiere = premiere or src
            image(src, out / "images" / f"{keys[n]}.png", 640, 480)
            voix.scene(enregistrements[n], out / "audios" / f"{keys[n]}.mp3")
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
TRAVAUX = {"plan": (faire_plan, "Plan"), "ranger": (ranger, "Rangement"), "ecrire": (ecrire_scenes, "Écriture"), "pack": (fabriquer_pack, "Pack")}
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

    def _ecouter(self) -> None:
        """Aperçu (mp3) : une scène entière {"scene": id}, ou un texte {"texte", "voix", "hauteur", "vitesse"}."""
        pb = PB(self.headers.get("Authorization", ""))
        try:
            args = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "son.mp3"
                if args.get("scene"):
                    sc = pb.get(S, str(args["scene"]))
                    Voix(pb, pb.get(H, sc["histoire"]), Path(tmp)).scene(sc, dest)
                else:
                    v = Voix(pb, {"voix": args.get("voix_conteur"), "vitesse": args.get("vitesse_conteur")}, Path(tmp))
                    v.fiches = {"x": {"voix": args.get("voix"), "voix_hauteur": args.get("hauteur"), "voix_vitesse": args.get("vitesse")}}
                    v.finir([v.lire(str(args.get("texte") or "")[:2000] or "Bonjour.", "x")], dest)
                data = dest.read_bytes()
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            traceback.print_exc()
            return self._send(502, {"error": str(e)[:900]})
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(data)))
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
        if kind == "ecouter":
            return self._ecouter()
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
