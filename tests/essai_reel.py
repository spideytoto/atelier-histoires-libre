"""Essai avec de VRAIS moteurs et de vrais modèles, sans carte graphique donc très lent : python tests/essai_reel.py DOSSIER

Télécharge environ 10 Go dans DOSSIER, écrit une petite histoire, dessine une image, fabrique le pack avec la voix.
Les résultats sont copiés dans DOSSIER/resultats pour être relus par un humain.
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
dossier = Path(sys.argv[1]).resolve()
sortie = dossier / "resultats"
sortie.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:8100"
jeton = ""


def appel(methode, chemin, corps=None, brut=False):
    req = urllib.request.Request(URL + chemin, method=methode, data=None if corps is None else json.dumps(corps).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": jeton})
    try:
        with urllib.request.urlopen(req, timeout=1800) as r:
            d = r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{chemin} : {e.code} {e.read().decode()}") from None
    return d if brut else json.loads(d or b"{}")


debut = time.time()


def dire(*a):
    print(f"[{time.time() - debut:5.0f} s]", *a, flush=True)


def attendre(quoi, lire, fini, minutes):
    fin = time.time() + minutes * 60
    while time.time() < fin:
        d = lire()
        if fini(d):
            dire(quoi, ": fini")
            return d
        time.sleep(3)
    raise SystemExit(f"{quoi} : toujours pas fini après {minutes} min")


def travail(nom, hid, minutes, **args):
    appel("POST", f"/conteur/{nom}", {"histoire": hid, **args})
    h = attendre(nom, lambda: appel("GET", f"/api/collections/hist_histoires/records/{hid}"), lambda h: not h["travail"], minutes)
    if h["erreur"]:
        raise SystemExit(f"{nom} : {h['erreur']}")
    return h


def dessiner(nom, consigne, minutes):
    ident = appel("POST", "/images/jobs?w=384&h=288&prompt=" + urllib.request.quote(consigne))["id"]
    j = attendre("image", lambda: next(j for j in appel("GET", "/images/jobs")["jobs"] if j["id"] == ident), lambda j: j["status"] in ("done", "error"), minutes)
    if j["status"] == "error":
        raise SystemExit(j["error"])
    (sortie / nom).write_bytes(appel("GET", f"/images/jobs/{ident}/image", brut=True))


atelier = subprocess.Popen([sys.executable, str(RACINE / "atelier.py"), "--sans-navigateur", "--donnees", str(dossier)], env={**os.environ, "PYTHONUTF8": "1"})
try:
    for _ in range(120):
        time.sleep(1)
        try:
            urllib.request.urlopen(URL + "/api/atelier/etat").close()
            break
        except OSError:
            pass
    r = appel("POST", "/api/atelier/compte", {"nom": "Essai", "pin": "AB1234"})
    jeton, moi = r["token"], r["record"]["id"]
    dire("machine :", appel("GET", "/moteurs/etat")["machine"])
    for modele in sys.argv[2:] or ["gemma-e4b", "klein-4b-leger"]:
        appel("POST", "/moteurs/telecharger", {"id": modele, "accepte": True})
        t = attendre(modele, lambda: appel("GET", "/moteurs/etat")["travail"], lambda t: t["etat"] != "cours", 30)
        if t["etat"] != "fini":
            raise SystemExit(f"{modele} : {t['erreur']}")
    r = appel("POST", "/llm/v1/chat/completions", {"max_tokens": 120, "messages": [{"role": "user", "content": "Raconte en deux phrases un petit dragon qui trouve une lanterne."}]})
    dire("texte :", r["choices"][0]["message"]["content"], r.get("timings", {}).get("predicted_per_second"), "jetons/s")
    if "thinking" in r["choices"][0]["message"]["content"].lower():
        raise SystemExit("le modèle a mis ses réflexions dans la réponse")
    creer = lambda coll, **c: appel("POST", f"/api/collections/{coll}/records", c)  # noqa: E731
    u = creer("hist_univers", proprietaire=moi, nom="L'île aux dragons", slug="ile", heros="Ardoise", public="6 ans", description="Une île où vivent de petits dragons.")
    f = creer("hist_fiches", proprietaire=moi, univers=u["id"], type="personnage", nom="Ardoise", role="héros", fiche_fr="Petit dragon bleu ardoise, curieux, grands yeux dorés.", voix="fr_FR-upmc-medium#pierre", voix_hauteur=4)
    g = creer("hist_fiches", proprietaire=moi, univers=u["id"], type="personnage", nom="Lumina", role="lanterne", fiche_fr="Vieille lanterne qui parle, timide, elle a peur du noir.")
    h = creer("hist_histoires", proprietaire=moi, univers=u["id"], mode="simple", titre="La lanterne", idee="Ardoise trouve une lanterne qui a peur du noir.",
              age=6, nb_scenes=3, recits=1, version=1, fiches=[f["id"], g["id"]], dialogues=True)
    h = travail("plan", h["id"], 20)
    # Étape 1 gardée, les autres refaites : le modèle doit rester dans l'histoire
    appel("PATCH", f"/api/collections/hist_histoires/records/{h['id']}", {"plan": [{**h["plan"][0], "verrou": True}, *h["plan"][1:]]})
    dire("plan :", [p["resume"] for p in h["plan"]])
    h = travail("plan", h["id"], 20, action="refaire")
    dire("plan refait :", [p["resume"] for p in h["plan"]])
    travail("ecrire", h["id"], 30)
    scenes = appel("GET", "/api/collections/hist_scenes/records?sort=ordre")["items"]
    (sortie / "histoire.json").write_text(json.dumps({"plan": h["plan"], "scenes": scenes}, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in scenes:
        dire("scène :", s.get("titre"), "|", s.get("texte", "").replace("\n", " "), "| image :", s.get("prompt_en"))
    h = travail("pack", h["id"], 15)
    (sortie / "pack.zip").write_bytes(appel("GET", f"/api/files/hist_histoires/{h['id']}/{h['pack']}", brut=True))
    dessiner("dragon.png", "Children's book illustration, watercolor. A small slate-blue dragon holding a glowing lantern in a night forest.", 60)
    # aussi dans le journal, pour qui ne peut pas ouvrir les fichiers joints
    petite = subprocess.run(["ffmpeg", "-v", "error", "-i", str(sortie / "dragon.png"), "-q:v", "6", "-f", "mjpeg", "-"], capture_output=True, check=True).stdout
    print("IMAGE_JPEG_BASE64", base64.b64encode(petite).decode(), flush=True)
    dire("TOUT EST PASSÉ")
finally:
    atelier.terminate()
    atelier.wait(30)
