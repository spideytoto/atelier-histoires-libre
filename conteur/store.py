"""Stores Telmi sur GitHub (un ou plusieurs dépôts, variable STORES) : publier, modifier, corbeille.

API GitHub avec un jeton limité à ces dépôts (Contents en lecture et écriture), réglage « github_jeton » de reglages.json (jamais dans Git).

- store.json      : ce que Telmi Sync propose ;
- corbeille.json  : histoires retirées (même format) ; leur release reste sur GitHub pour pouvoir les remettre ;
- thumbs/<tag>.jpg, README.md ; une release <tag> par histoire avec le zip <tag>.zip.
Chaque modification de fichiers = un seul commit (API Git Data).
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import subprocess
import tempfile
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

TOKEN = os.environ.get("GITHUB_TOKEN", "")
BRANCH = os.environ.get("STORE_BRANCH", "main")
AUTEUR = os.environ.get("STORE_AUTEUR", "")
COMPTE = os.environ.get("STORE_COMPTE", "")  # propriétaire des dépôts écrits sans « compte/ »
ACCUEILS = json.loads(os.environ.get("STORE_ACCUEILS") or "{}")  # {"compte/depot": "phrase d'accueil du README"}
VOIX = os.environ.get("STORE_VOIX", "Piper")
API = os.environ.get("GITHUB_API", "https://api.github.com")
UPLOADS = os.environ.get("GITHUB_UPLOADS", "https://uploads.github.com")


class StoreErreur(RuntimeError):
    pass


def lire_depots(texte: str) -> list[dict]:
    """STORES = « owner/depot=Nom affiché|admin1,admin2 ; owner/autre=Nom » (admins : e-mail ou id PocketBase).
    Les comptes « admin » de PocketBase gèrent tous les stores ; les admins listés gèrent seulement le leur."""
    depots = []
    for bout in texte.split(";"):
        bout = bout.strip()
        if not bout:
            continue
        repo, _, reste = bout.partition("=")
        nom, _, admins = reste.partition("|")
        repo = repo.strip()
        if repo and "/" not in repo and COMPTE:
            repo = f"{COMPTE}/{repo}"
        if repo.count("/") != 1:
            print(f"store ignoré (attendu : compte/depot) : {repo}")
            continue
        depots.append({"repo": repo, "nom": nom.strip() or repo.split("/")[-1],
                       "admins": {a.strip().lower() for a in admins.split(",") if a.strip()}})
    return depots  # vide = pas de store : l'appli cache tout ce qui le concerne


DEPOTS = lire_depots(os.environ.get("STORES", ""))

verrou = threading.Lock()  # une modification du store à la fois
_courant = threading.local()


def depot(repo: str | None) -> dict:
    """Le store demandé (vide = le premier de la liste) ; refuse un dépôt hors de STORES."""
    if not DEPOTS:
        raise StoreErreur("Aucun store n'est réglé (voir docs/store.md).")
    if not repo:
        return DEPOTS[0]
    for d in DEPOTS:
        if d["repo"].lower() == repo.lower():
            return d
    raise StoreErreur(f"Store inconnu : {repo} (à ajouter dans « stores » de reglages.json).")


def peut_gerer(d: dict, moi: dict) -> bool:
    return bool(moi.get("admin")) or bool({str(moi.get("email", "")).lower(), str(moi.get("id", "")).lower()} & d["admins"])


class choisir:
    """with choisir(repo): … → toutes les fonctions du module travaillent sur ce dépôt (thread courant)."""
    def __init__(self, repo: str | None):
        self.d = depot(repo)

    def __enter__(self):
        _courant.d = self.d
        return self.d

    def __exit__(self, *_):
        _courant.d = None


def _d() -> dict:
    return getattr(_courant, "d", None) or DEPOTS[0]


def REPO_() -> str:
    return _d()["repo"]


def RAW_() -> str:
    return f"https://raw.githubusercontent.com/{REPO_()}/{BRANCH}"


def slug(text: str) -> str:
    """Comme publier.py : tag de release et nom de fichier."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-").lower() or "histoire"


def gh(method: str, path: str, data=None, raw: bytes | None = None, ctype: str = "application/json",
       base: str = API, ok404: bool = False, timeout: int = 120):
    if not TOKEN:
        raise StoreErreur("Il manque « github_jeton » dans reglages.json (voir docs/store.md).")
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    req = urllib.request.Request(base + path, data=body, method=method)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if body is not None:
        req.add_header("Content-Type", ctype)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = r.read()
    except urllib.error.HTTPError as e:
        if ok404 and e.code == 404:
            return None
        raise StoreErreur(f"GitHub {method} {path.split('?')[0]} : {e.code} {e.read().decode('utf-8', 'replace')[:300]}") from None
    except OSError as e:
        raise StoreErreur(f"GitHub injoignable ({e})") from None
    return json.loads(out) if out else {}


def lire_json(nom: str) -> list[dict]:
    """Liste « data » de store.json ou corbeille.json (fraîche : API, pas le cache raw)."""
    r = gh("GET", f"/repos/{REPO_()}/contents/{nom}?ref={BRANCH}", ok404=True)
    if not r:
        return []
    return json.loads(base64.b64decode(r["content"]).decode("utf-8")).get("data", [])


def lire_store_complet() -> dict:
    r = gh("GET", f"/repos/{REPO_()}/contents/store.json?ref={BRANCH}", ok404=True)
    return json.loads(base64.b64decode(r["content"]).decode("utf-8")) if r else {"data": []}


def commit(fichiers: dict[str, bytes | None], message: str) -> None:
    """Un commit avec ces fichiers (None = supprimer)."""
    ref = gh("GET", f"/repos/{REPO_()}/git/ref/heads/{BRANCH}")
    parent = ref["object"]["sha"]
    base_tree = gh("GET", f"/repos/{REPO_()}/git/commits/{parent}")["tree"]["sha"]
    tree = []
    for path, contenu in fichiers.items():
        if contenu is None:
            tree.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
        else:
            blob = gh("POST", f"/repos/{REPO_()}/git/blobs",
                      {"content": base64.b64encode(contenu).decode(), "encoding": "base64"})
            tree.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    t = gh("POST", f"/repos/{REPO_()}/git/trees", {"base_tree": base_tree, "tree": tree})
    c = gh("POST", f"/repos/{REPO_()}/git/commits", {"message": message, "tree": t["sha"], "parents": [parent]})
    gh("PATCH", f"/repos/{REPO_()}/git/refs/heads/{BRANCH}", {"sha": c["sha"]})


def readme(data: list[dict]) -> bytes:
    url = f"{RAW_()}/store.json"
    lignes = [
        f"# {_d()['nom']}", "",
        ACCUEILS.get(REPO_(), "Store [Telmi](https://telmi.fr) : histoires créées avec l'Atelier d'histoires."), "",
        "Pour l'ajouter dans Telmi Sync : menu **Stores**, puis **+ Ajouter un store**, puis coller :", "",
        "```", url, "```", "", "## Histoires", "",
    ]
    for p in sorted(data, key=lambda p: p["title"]):
        lignes.append(f"- [{p['age']}+] **{p['title']}** (version {p.get('version', '?')}) : [télécharger]({p['download']})")
    lignes.append("")
    return "\n".join(lignes).encode("utf-8")


def fichiers_listes(store: dict, corbeille: list[dict]) -> dict[str, bytes]:
    return {
        "store.json": (json.dumps(store, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "corbeille.json": (json.dumps({"data": corbeille}, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "README.md": readme(store["data"]),
    }


def tag_de(p: dict) -> str:
    """Tag de release d'une entrée (…/releases/download/<tag>/<fichier>)."""
    m = re.search(r"/releases/download/([^/]+)/", p.get("download", ""))
    return urllib.parse.unquote(m.group(1)) if m else slug(p.get("title", ""))


# ── Lecture ────────────────────────────────────────────────────────────────────
def etat() -> dict:
    return {"store": lire_json("store.json"), "corbeille": lire_json("corbeille.json"), "depot": REPO_(), "nom": _d()["nom"]}


# ── Publication (zip) ─────────────────────────────────────────────────────────
def lire_pack(zip_bytes: bytes) -> tuple[dict, str, bytes | None]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile:
        raise StoreErreur("Ce fichier n'est pas un zip valide.") from None
    with zf:
        noms = set(zf.namelist())
        prefixe = ""
        if "metadata.json" not in noms:
            trouves = sorted(n for n in noms if n.endswith("/metadata.json") and n.count("/") == 1)
            if trouves:
                prefixe = trouves[0][: -len("metadata.json")]
        if prefixe + "metadata.json" not in noms or prefixe + "nodes.json" not in noms:
            raise StoreErreur("Ce zip n'est pas un pack Telmi (metadata.json ou nodes.json absent).")
        meta = json.loads(zf.read(prefixe + "metadata.json").decode("utf-8"))
        image = None
        for c in (meta.get("image"), "cover.png", "title.png"):
            if c and prefixe + c in noms:
                image = zf.read(prefixe + c)
                break
    for k in ("title", "uuid"):
        if not meta.get(k):
            raise StoreErreur(f"metadata.json n'a pas de « {k} ».")
    return meta, prefixe, image


def avec_version(zip_bytes: bytes, prefixe: str, version: int) -> bytes:
    """Réécrit metadata.json du zip avec la nouvelle version (Telmi Sync propose alors la mise à jour)."""
    src = zipfile.ZipFile(io.BytesIO(zip_bytes))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == prefixe + "metadata.json":
                meta = json.loads(data.decode("utf-8"))
                meta["version"] = version
                data = json.dumps(meta, ensure_ascii=False).encode("utf-8")
            dst.writestr(item, data)
    return out.getvalue()


def miniature(image: bytes | None) -> bytes | None:
    if image is None:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        src, dest = Path(tmp) / "cover.png", Path(tmp) / "thumb.jpg"
        src.write_bytes(image)
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", "scale=512:-2",
                            "-q:v", "3", str(dest)], capture_output=True)
        return dest.read_bytes() if r.returncode == 0 else None


def envoyer_release(tag: str, asset: str, zip_bytes: bytes, titre: str, notes: str) -> None:
    rel = gh("GET", f"/repos/{REPO_()}/releases/tags/{urllib.parse.quote(tag)}", ok404=True)
    if rel:
        gh("PATCH", f"/repos/{REPO_()}/releases/{rel['id']}", {"name": titre, "body": notes})
        for a in rel.get("assets", []):
            if a["name"] == asset:
                gh("DELETE", f"/repos/{REPO_()}/releases/assets/{a['id']}")
    else:
        rel = gh("POST", f"/repos/{REPO_()}/releases",
                 {"tag_name": tag, "target_commitish": BRANCH, "name": titre, "body": notes})
    gh("POST", f"/repos/{REPO_()}/releases/{rel['id']}/assets?name={urllib.parse.quote(asset)}",
       raw=zip_bytes, ctype="application/zip", base=UPLOADS, timeout=900)


def publier(zip_bytes: bytes, version_min: int = 1, auteur: str = "") -> dict:
    """Publie (ou met à jour) un pack. Une histoire déjà publiée ou à la corbeille prend version + 1."""
    with verrou:
        meta, prefixe, image = lire_pack(zip_bytes)
        store = lire_store_complet()
        store.setdefault("data", [])
        corbeille = lire_json("corbeille.json")
        ancien = next((p for p in store["data"] + corbeille if p.get("uuid") == meta["uuid"]), None)
        version = max(int(meta.get("version") or 1), version_min)
        if ancien:
            version = max(version, int(ancien.get("version") or 0) + 1)
        if version != meta.get("version"):
            zip_bytes = avec_version(zip_bytes, prefixe, version)
        tag = tag_de(ancien) if ancien else slug(meta["title"])
        if not ancien:  # titre déjà pris par une autre histoire : ne jamais écraser son zip
            pris = {tag_de(p) for p in store["data"] + corbeille}
            base, i = tag, 2
            while tag in pris or gh("GET", f"/repos/{REPO_()}/releases/tags/{urllib.parse.quote(tag)}", ok404=True):
                tag, i = f"{base}-{i}", i + 1
        asset = f"{tag}.zip"
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        thumb = miniature(image)
        thumb_rel = f"thumbs/{tag}.jpg"
        thumb_url = f"{RAW_()}/{thumb_rel}" if thumb else ((ancien or {}).get("thumbs") or {}).get("small", "")
        pack = {
            "age": int(meta.get("age") or 6),
            "title": meta["title"],
            "description": meta.get("description", ""),
            "thumbs": {"small": thumb_url, "medium": thumb_url},
            "download": f"https://github.com/{REPO_()}/releases/download/{tag}/{asset}",
            "download_count": 0,
            "awards": [],
            "created_at": ancien["created_at"] if ancien else now,
            "updated_at": now,
            "uuid": meta["uuid"],
            "version": str(version),
            "category": meta.get("category") or "Histoire",
            "author": (ancien or {}).get("author") or auteur or AUTEUR,
            "voice": (ancien or {}).get("voice") or VOIX,
        }
        notes = (pack["description"] or pack["title"]) + f"\n\n> Version : {version}\n> UUID : {pack['uuid']}"
        envoyer_release(tag, asset, zip_bytes, f"[{pack['age']}+] {pack['title']}", notes)
        store["data"] = [p for p in store["data"] if p.get("uuid") != meta["uuid"]] + [pack]
        corbeille = [p for p in corbeille if p.get("uuid") != meta["uuid"]]
        store.setdefault("banner", {"image": pack["thumbs"]["medium"], "background": "#2e144b",
                                    "link": f"https://github.com/{REPO_()}"})
        fichiers = fichiers_listes(store, corbeille)
        if thumb:
            fichiers[thumb_rel] = thumb
        commit(fichiers, f"Publie {pack['title']} (version {version})")
        return pack


# ── Gestion ────────────────────────────────────────────────────────────────────
def modifier(uuid: str, champs: dict) -> dict:
    """Titre, description, âge, catégorie d'une entrée (store ou corbeille) ; le zip ne change pas."""
    with verrou:
        store = lire_store_complet()
        corbeille = lire_json("corbeille.json")
        p = next((x for x in store.get("data", []) + corbeille if x.get("uuid") == uuid), None)
        if not p:
            raise StoreErreur("Histoire introuvable dans le store.")
        for k in ("title", "description", "category"):
            if isinstance(champs.get(k), str) and champs[k].strip():
                p[k] = champs[k].strip()
        if str(champs.get("age", "")).isdigit():
            p["age"] = int(champs["age"])
        p["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        commit(fichiers_listes(store, corbeille), f"Modifie {p['title']}")
        return p


def deplacer(uuids: list[str], vers_corbeille: bool) -> int:
    """Retirer (store → corbeille) ou remettre (corbeille → store). La release reste sur GitHub."""
    with verrou:
        store = lire_store_complet()
        store.setdefault("data", [])
        corbeille = lire_json("corbeille.json")
        src, dst = (store["data"], corbeille) if vers_corbeille else (corbeille, store["data"])
        bouges = [p for p in src if p.get("uuid") in uuids]
        if not bouges:
            return 0
        restants = [p for p in src if p.get("uuid") not in uuids]
        dst += bouges
        if vers_corbeille:
            store["data"] = restants
        else:
            corbeille = restants
        titres = ", ".join(p["title"] for p in bouges)
        commit(fichiers_listes(store, corbeille), ("Retire du store : " if vers_corbeille else "Remet sur le store : ") + titres)
        return len(bouges)


def supprimer(uuids: list[str]) -> int:
    """Supprime pour de bon des histoires de la CORBEILLE : release, tag, miniature, entrée."""
    with verrou:
        store = lire_store_complet()
        corbeille = lire_json("corbeille.json")
        cibles = [p for p in corbeille if p.get("uuid") in uuids]
        if not cibles:
            return 0
        fichiers: dict[str, bytes | None] = {}
        for p in cibles:
            tag = tag_de(p)
            rel = gh("GET", f"/repos/{REPO_()}/releases/tags/{urllib.parse.quote(tag)}", ok404=True)
            if rel:
                gh("DELETE", f"/repos/{REPO_()}/releases/{rel['id']}")
            gh("DELETE", f"/repos/{REPO_()}/git/refs/tags/{urllib.parse.quote(tag)}", ok404=True)
            thumb = (p.get("thumbs") or {}).get("small", "")
            if thumb.startswith(RAW_() + "/") and not any((q.get("thumbs") or {}).get("small") == thumb
                                                      for q in store.get("data", []) if q not in cibles):
                if gh("GET", f"/repos/{REPO_()}/contents/{thumb[len(RAW_()) + 1:]}?ref={BRANCH}", ok404=True):
                    fichiers[thumb[len(RAW_()) + 1:]] = None
        corbeille = [p for p in corbeille if p not in cibles]
        fichiers.update(fichiers_listes(store, corbeille))
        commit(fichiers, "Supprime : " + ", ".join(p["title"] for p in cibles))
        return len(cibles)
