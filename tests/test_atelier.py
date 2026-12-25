"""Essai complet, sans carte graphique : premier compte, univers, dessin, histoire, pack Telmi.

    python -m unittest discover tests -v

Lance le vrai atelier.py (et télécharge PocketBase) avec les faux moteurs de faux_moteurs.py.
"""
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import faux_moteurs

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
import moteurs  # noqa: E402

# Pour essayer un Atelier installé (Windows, Mac) : ATELIER_INSTALLE=dossier d'installation
INSTALLE = Path(os.environ["ATELIER_INSTALLE"]) if os.environ.get("ATELIER_INSTALLE") else None
PYTHON = "python/python.exe" if os.name == "nt" else "python/bin/python3"
LANCER = [str(INSTALLE / PYTHON), str(INSTALLE / "atelier.py")] if INSTALLE else [sys.executable, str(RACINE / "atelier.py")]


def port_libre() -> int:
    """Un port dont les quatre suivants sont libres aussi (atelier.py en utilise cinq)."""
    for p in range(21000, 40000, 10):
        try:
            for i in range(5):
                with socket.socket() as s:
                    s.bind(("127.0.0.1", p + i))
            return p
        except OSError:
            continue
    raise RuntimeError("aucun port libre")


class Conseil(unittest.TestCase):
    def test_mac(self):
        """Sur Mac, la mémoire est commune : elle ne compte pas deux fois."""
        for ram, part, texte, images in ((8, 5461, "gemma-e4b", ""), (16, 10922, "gemma-12b", "klein-4b-leger"),
                                         (24, 16384, "gemma-26b-leger", "klein-9b-leger"), (32, 21845, "gemma-26b", "klein-9b")):
            cartes = moteurs.lire_cartes(f"Available devices:\n  MTL0: Apple M2 ({part} MiB, {part} MiB free)\n  BLAS: Accelerate (0 MiB, 0 MiB free)\n")
            self.assertEqual(len(cartes), 1)
            self.assertEqual(moteurs.conseiller(ram, cartes), {"texte": texte, "images": images}, ram)


class Essai(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.faux = faux_moteurs.demarrer()
        cls.hub = faux_moteurs.demarrer(classe=faux_moteurs.FauxHub)
        for s in (cls.faux, cls.hub):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        moteurs = f"http://127.0.0.1:{cls.faux.server_port}"
        cls.tmp = tempfile.mkdtemp()
        cls.journal = Path(cls.tmp) / "faux.log"
        programme = str(RACINE / "tests" / "faux_programme.py")
        port = port_libre()
        cls.url = f"http://127.0.0.1:{port}"
        cls.atelier = subprocess.Popen(
            [*LANCER, "--sans-navigateur", "--donnees", cls.tmp],
            env={**os.environ, "ATELIER_PORT": str(port), "ATELIER_TEXTE_PROGRAMME": programme, "ATELIER_IMAGES_PROGRAMME": programme,
                 "ATELIER_SOURCE_MODELES": f"http://127.0.0.1:{cls.hub.server_port}", "FAUX_JOURNAL": str(cls.journal), "MOTEURS_GRACE": "1",
                 "ATELIER_PIPER_URL": moteurs, "PYTHONUTF8": "1", "ATTENTE_SECONDES": "0.2"})
        fin = time.time() + 300
        while time.time() < fin:
            try:
                urllib.request.urlopen(cls.url + "/api/atelier/etat", timeout=2).close()
                break
            except OSError:
                if cls.atelier.poll() is not None:
                    raise RuntimeError("atelier.py s'est arrêté")
                time.sleep(0.3)
        cls.jeton = ""

    @classmethod
    def tearDownClass(cls):
        cls.atelier.terminate()
        cls.atelier.wait(20)
        cls.faux.shutdown()
        cls.hub.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def appel(self, methode, chemin, corps=None, jeton=None, ctype="application/json", brut=False, entetes=None):
        data = corps if isinstance(corps, (bytes, type(None))) else json.dumps(corps).encode()
        req = urllib.request.Request(self.url + chemin, data=data, method=methode, headers=entetes or {})
        if data is not None:
            req.add_header("Content-Type", ctype)
        req.add_header("Authorization", type(self).jeton if jeton is None else jeton)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                rep = r.read()
                return r.status, rep if brut else (json.loads(rep) if rep else {})
        except urllib.error.HTTPError as e:
            rep = e.read()
            return e.code, rep if brut else (json.loads(rep) if rep else {})

    def creer(self, coll, **champs):
        code, r = self.appel("POST", f"/api/collections/{coll}/records", champs)
        self.assertEqual(code, 200, r)
        return r

    def travail(self, nom, hid, **args):
        code, r = self.appel("POST", f"/conteur/{nom}", {"histoire": hid, **args})
        self.assertEqual(code, 202, r)
        for _ in range(300):
            time.sleep(0.3)
            h = self.appel("GET", f"/api/collections/hist_histoires/records/{hid}")[1]
            if not h["travail"]:
                self.assertEqual(h["erreur"], "")
                return h
        self.fail(f"{nom} : trop long")

    def notes(self, cle):
        return [d[cle] for d in map(json.loads, self.journal.read_text(encoding="utf-8").splitlines()) if cle in d]

    def test_1_comptes(self):
        self.assertEqual(self.appel("GET", "/api/atelier/etat"), (200, {"premier": True}))
        self.assertEqual(self.appel("POST", "/api/atelier/compte", {"nom": "A", "pin": "1234"})[0], 400)
        code, r = self.appel("POST", "/api/atelier/compte", {"nom": "Admin", "pin": "ab1234"})
        self.assertEqual(code, 200, r)
        self.assertTrue(r["record"]["admin"])
        self.assertNotIn("pin_hash", r["record"])
        admin = r["token"]
        self.assertEqual(self.appel("GET", "/api/atelier/etat")[1], {"premier": False})
        # Plus personne ne peut créer de compte sans être administrateur
        self.assertEqual(self.appel("POST", "/api/atelier/compte", {"nom": "X", "pin": "CD1234"}, jeton="")[0], 403)
        self.assertEqual(self.appel("POST", "/api/atelier/compte", {"nom": "B", "pin": "AB1234"}, jeton=admin)[0], 400)  # déjà pris
        code, b = self.appel("POST", "/api/atelier/compte", {"nom": "B", "pin": "CD1234"}, jeton=admin)
        self.assertEqual(code, 200, b)
        code, s = self.appel("POST", "/api/pin-login", {"pin": "cd1234"}, jeton="")
        self.assertEqual(code, 200, s)
        simple, moi = s["token"], s["record"]["id"]
        self.assertFalse(s["record"]["admin"])
        # Un compte simple ne peut ni se nommer administrateur, ni créer, ni supprimer un compte
        self.assertGreaterEqual(self.appel("PATCH", f"/api/collections/users/records/{moi}", {"admin": True}, jeton=simple)[0], 400)
        self.assertEqual(self.appel("POST", "/api/atelier/compte", {"nom": "Y", "pin": "EF1234"}, jeton=simple)[0], 403)
        self.assertEqual(self.appel("DELETE", f"/api/atelier/compte/{moi}", jeton=simple)[0], 403)
        self.assertGreaterEqual(self.appel("POST", "/api/collections/users/records", {"password": "12345678", "passwordConfirm": "12345678", "email": "a@b.fr"}, jeton="")[0], 400)
        self.assertEqual(self.appel("GET", "/moteurs/etat", jeton=simple)[0], 403)
        self.assertEqual(self.appel("GET", "/moteurs/etat", jeton="")[0], 401)
        self.assertEqual(self.appel("DELETE", f"/api/atelier/compte/{moi}", jeton=admin)[0], 204)
        # Dix codes faux : pause
        codes = [self.appel("POST", "/api/pin-login", {"pin": "ZZ0000"}, jeton="")[0] for _ in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])
        type(self).jeton = admin
        type(self).moi = r["record"]["id"]

    def installer(self, ident, **options):
        code, e = self.appel("POST", "/moteurs/telecharger", {"id": ident, **options})
        self.assertEqual(code, 200, e)
        for _ in range(100):
            time.sleep(0.2)
            e = self.appel("GET", "/moteurs/etat")[1]
            if e["travail"]["etat"] != "cours":
                return e
        self.fail("téléchargement trop long")

    def test_1b_moteurs(self):
        code, e = self.appel("GET", "/moteurs/etat")
        self.assertEqual(code, 200, e)
        self.assertEqual([(c["vram"], c["integree"]) for c in e["machine"]["cartes"]], [(6.0, False), (15.5, True)])
        self.assertGreater(e["machine"]["ram"], 1)
        # Sans modèle : un message clair, pas une panne
        code, r = self.appel("POST", "/llm/v1/chat/completions", {"messages": []})
        self.assertEqual(code, 500)
        self.assertIn("page Moteurs", r["error"])
        self.assertEqual(self.appel("POST", "/moteurs/choisir", {"id": "gemma-e4b"})[0], 400)
        self.assertEqual(self.appel("POST", "/moteurs/telecharger", {"id": "klein-9b"})[0], 400)  # licence à accepter
        # Empreinte fausse : rien n'est installé
        faux_moteurs.FauxHub.pieges.add("gemma-4-E4B-it-Q4_K_M.gguf")
        e = self.installer("gemma-e4b")
        self.assertEqual((e["travail"]["etat"], e["choix"]["texte"]), ("erreur", ""), e["travail"])
        faux_moteurs.FauxHub.pieges.clear()
        for ident in ("gemma-e4b", "gemma-12b", "klein-4b"):
            self.assertEqual(self.installer(ident)["travail"]["etat"], "fini")
        e = self.installer("klein-9b-leger", accepte=True)
        self.assertEqual(e["choix"], {"texte": "gemma-12b", "images": "klein-9b-leger"})
        # Coupure au milieu : le téléchargement a repris au lieu de recommencer
        self.assertIn(("gemma-4-12b-it-Q4_K_M.gguf", 2_000_000), faux_moteurs.FauxHub.portions)
        # Supprimer un modèle garde le fichier partagé avec un autre
        code, e = self.appel("POST", "/moteurs/supprimer", {"id": "klein-4b"})
        self.assertEqual(code, 200, e)
        self.assertEqual({m["id"] for m in e["modeles"] if m["present"]}, {"gemma-e4b", "gemma-12b", "klein-9b-leger"})
        # Un modèle ajouté à la main apparaît
        (Path(self.tmp) / "modeles" / "texte" / "le-mien.gguf").write_bytes(b"modele perso")
        self.assertIn("perso:le-mien.gguf", {m["id"] for m in self.appel("GET", "/moteurs/etat")[1]["modeles"]})
        # Un modèle qui refuse de démarrer : le dire
        (Path(self.tmp) / "modeles" / "texte" / "casse.gguf").write_bytes(b"x")
        self.assertEqual(self.appel("POST", "/moteurs/choisir", {"id": "perso:casse.gguf"})[0], 200)
        code, r = self.appel("POST", "/llm/v1/chat/completions", {"messages": []})
        self.assertIn("n'a pas démarré", r["error"])
        self.assertEqual(self.appel("POST", "/moteurs/choisir", {"id": "gemma-12b"})[0], 200)

    def test_2_relais(self):
        self.assertEqual(self.appel("POST", "/llm/v1/chat/completions", {"messages": []}, jeton="")[0], 401)
        self.assertEqual(self.appel("GET", "/conteur/etat", jeton="")[0], 401)
        self.assertEqual(self.appel("GET", "/images/jobs", jeton="")[0], 401)
        self.assertEqual(self.appel("GET", "/api/collections/hist_univers/records", jeton="")[1].get("items"), [])
        self.assertEqual(self.appel("GET", "/", entetes={"Host": "pirate.example"}, brut=True)[0], 403)
        code, r = self.appel("POST", "/llm/v1/chat/completions", {"messages": [{"role": "user", "content": "bonjour"}]})
        self.assertEqual((code, "choices" in r), (200, True))
        self.assertEqual(self.appel("GET", "/conteur/store/depots"), (200, {"depots": []}))  # pas de store par défaut
        for piege in ("/../reglages.json", "/%2e%2e/%2e%2e/atelier.py"):
            self.assertNotIn(b"PocketBase", self.appel("GET", piege, brut=True)[1])

    def test_3_histoires(self):
        u = self.creer("hist_univers", proprietaire=self.moi, nom="Essai", slug="essai", heros="Ardoise")
        f = self.creer("hist_fiches", proprietaire=self.moi, univers=u["id"], type="personnage", nom="Ardoise", fiche_fr="petit dragon")
        o = self.creer("hist_fiches", proprietaire=self.moi, univers=u["id"], type="objet", nom="Feuille", usage="objet")
        # Dessin avec une image de référence
        jpeg = b"\xff\xd8essai"
        self.assertEqual(self.appel("POST", "/images/jobs?w=64&h=64&prompt=x", b"pas un jpeg", ctype="image/jpeg")[0], 400)
        code, j = self.appel("POST", f"/images/jobs?w=1024&h=768&prompt=a%20dragon&refs={len(jpeg)}", jpeg, ctype="image/jpeg")
        self.assertEqual(code, 201, j)
        for _ in range(100):
            time.sleep(0.2)
            etat = self.appel("GET", "/images/jobs")[1]["jobs"][0]
            if etat["status"] in ("done", "error"):
                break
        self.assertEqual(etat["status"], "done", etat)
        self.assertTrue(self.appel("GET", f"/images/jobs/{j['id']}/image", brut=True)[1].startswith(b"\x89PNG"))
        self.assertEqual((self.notes("dessin")[-1], self.notes("references")[-1]), ("a dragon", 1))  # rien d'ajouté à la consigne
        self.assertEqual(self.notes("demarre")[-1], "images")
        self.assertEqual(self.appel("DELETE", f"/images/jobs/{j['id']}")[0], 200)
        # Texte et dessin demandés ensemble : les deux aboutissent, un moteur après l'autre
        for i in range(2):
            self.assertEqual(self.appel("POST", f"/images/jobs?w=64&h=64&prompt=d{i}")[0], 201)
            code, r = self.appel("POST", "/llm/v1/chat/completions", {"messages": [{"role": "user", "content": "bonjour"}]})
            self.assertEqual((code, "choices" in r), (200, True), r)
        for _ in range(150):
            time.sleep(0.2)
            jobs = self.appel("GET", "/images/jobs")[1]["jobs"]
            if all(j["status"] == "done" for j in jobs):
                break
        self.assertEqual([j["status"] for j in jobs], ["done", "done"])
        for mode in ("simple", "interactive"):
            with self.subTest(mode):
                h = self.creer("hist_histoires", proprietaire=self.moi, univers=u["id"], mode=mode, titre="Essai", idee="un œuf",
                               age=6, nb_scenes=3, recits=1, version=1, fiches=[f["id"], o["id"]])
                h = self.travail("plan", h["id"])
                self.assertGreaterEqual(len(h["plan"]), 3)
                self.travail("ecrire", h["id"])
                if not shutil.which("ffmpeg") and os.name != "nt":
                    self.skipTest("ffmpeg absent")
                h = self.travail("pack", h["id"])
                pack = self.appel("GET", f"/api/files/hist_histoires/{h['id']}/{h['pack']}", brut=True)[1]
                noms = zipfile.ZipFile(io.BytesIO(pack)).namelist()
                self.assertTrue({"metadata.json", "nodes.json"} <= set(noms), noms)
                code, sd = self.appel("GET", f"/conteur/sd?histoire={h['id']}", brut=True)
                self.assertEqual(code, 200)
                self.assertTrue(all(n.startswith("Stories/") for n in zipfile.ZipFile(io.BytesIO(sd)).namelist()))

    def scenes(self, hid):
        """{clé: scène}, après avoir vérifié que chaque scène est au numéro de son étape."""
        plan = self.appel("GET", f"/api/collections/hist_histoires/records/{hid}")[1]["plan"]
        liste = self.appel("GET", f"/api/collections/hist_scenes/records?perPage=500&filter=histoire='{hid}'")[1]["items"]
        for s in liste:
            self.assertEqual(plan[s["ordre"] - 1]["cle"], s["cle"])
        return {s["cle"]: s for s in liste}

    def test_4_plan_simple(self):
        u = self.creer("hist_univers", proprietaire=self.moi, nom="Plan", slug="plan")
        h = self.creer("hist_histoires", proprietaire=self.moi, univers=u["id"], mode="simple", titre="Plan", idee="un œuf", age=6, nb_scenes=3, version=1)
        plan = self.travail("plan", h["id"])["plan"]
        self.travail("ecrire", h["id"])
        avant = self.scenes(h["id"])
        self.assertEqual(len(avant), 3)
        # Verrou sur la 1 et la 3 : seule la 2 change, sa scène est effacée
        for i in (0, 2):
            plan[i]["verrou"] = True
        self.appel("PATCH", f"/api/collections/hist_histoires/records/{h['id']}", {"plan": plan})
        neuf = self.travail("plan", h["id"], action="refaire")["plan"]
        self.assertEqual((neuf[0], neuf[2]), (plan[0], plan[2]))
        self.assertNotEqual(neuf[1]["resume"], plan[1]["resume"])
        self.assertEqual(set(self.scenes(h["id"])), {plan[0]["cle"], plan[2]["cle"]})
        # Une étape ajoutée à la main et un ordre changé : les textes suivent leur étape
        plan = [neuf[2], {"cle": "maison", "titre": "À moi", "resume": "", "fiches": []}, neuf[0], neuf[1]]
        self.appel("PATCH", f"/api/collections/hist_histoires/records/{h['id']}", {"plan": plan})
        self.travail("ranger", h["id"])
        apres = self.scenes(h["id"])
        self.assertEqual({c: s["texte"] for c, s in apres.items()}, {c: avant[c]["texte"] for c in apres})
        self.travail("ecrire", h["id"])
        self.assertEqual(len(self.scenes(h["id"])), 4)
        # Réécrire une scène ne touche qu'elle
        avant = self.scenes(h["id"])
        self.travail("ecrire", h["id"], cle="maison", consigne="plus drôle")
        self.assertEqual([c for c, s in self.scenes(h["id"]).items() if s["texte"] != avant[c]["texte"]], ["maison"])
        # Plan d'avant les clés : les scènes se retrouvent par leur numéro
        self.appel("PATCH", f"/api/collections/hist_histoires/records/{h['id']}", {"plan": [{k: v for k, v in p.items() if k != "cle"} for p in plan]})
        for s in self.scenes_brutes(h["id"]):
            self.appel("PATCH", f"/api/collections/hist_scenes/records/{s['id']}", {"cle": ""})
        self.travail("ranger", h["id"])
        self.assertEqual(sorted(self.scenes(h["id"])), ["n1", "n2", "n3", "n4"])

    def scenes_brutes(self, hid):
        return self.appel("GET", f"/api/collections/hist_scenes/records?perPage=500&filter=histoire='{hid}'")[1]["items"]

    def test_5_plan_interactif(self):
        u = self.creer("hist_univers", proprietaire=self.moi, nom="Quête", slug="quete")
        o = self.creer("hist_fiches", proprietaire=self.moi, univers=u["id"], type="objet", nom="Feuille", usage="objet")
        h = self.creer("hist_histoires", proprietaire=self.moi, univers=u["id"], mode="interactive", titre="Quête", idee="un œuf", age=6, nb_scenes=2,
                       recits=1, version=1, fiches=[o["id"]], defi=[{"etape": 2, "type": "combat", "coeurs": 3, "objectif": 3, "difficulte": "normal"}])
        depart = self.travail("plan", h["id"])["plan"]
        self.travail("ecrire", h["id"])
        ecrites = self.scenes(h["id"])
        ids = {p["id"]: p["cle"] for p in depart}
        # Une étape au milieu : l'ancienne étape 2 (et son défi) devient la 3, textes compris
        r = self.travail("plan", h["id"], action="ajouter", etape=1)
        neufs = {p["id"]: p["cle"] for p in r["plan"]}
        self.assertEqual((r["nb_scenes"], r["defi"][0]["etape"], len(r["plan"][0]["arc"])), (3, 3, len(depart[0]["arc"]) + 1))
        self.assertEqual({k: neufs[k] for k in ("intro", "e1", "e3", "d3_tour", "fin_belle")},
                         {"intro": ids["intro"], "e1": ids["e1"], "e3": ids["e2"], "d3_tour": ids["d2_tour"], "fin_belle": ids["fin_belle"]})
        self.assertNotIn(neufs["e2"], ids.values())
        self.assertEqual({c: s["texte"] for c, s in self.scenes(h["id"]).items()}, {c: s["texte"] for c, s in ecrites.items()})
        # Il manque des textes : pas de pack bancal
        self.assertEqual(self.appel("POST", "/conteur/pack", {"histoire": h["id"]})[0], 202)
        for _ in range(100):
            time.sleep(0.2)
            x = self.appel("GET", f"/api/collections/hist_histoires/records/{h['id']}")[1]
            if not x["travail"]:
                break
        self.assertIn("pas encore écrites", x["erreur"])
        # Refaire tout sauf le début et l'étape 1
        garde = {p["cle"] for p in r["plan"] if p["id"] in ("intro", "e1", "e1_a", "e1_b", "r1_a", "r1_b") or p["id"].startswith(("p0_", "p1_"))}
        plan = [{**p, "verrou": p["cle"] in garde} for p in r["plan"]]
        self.appel("PATCH", f"/api/collections/hist_histoires/records/{h['id']}", {"plan": plan})
        r2 = self.travail("plan", h["id"], action="refaire")
        self.assertEqual({p["cle"] for p in r2["plan"]} & {p["cle"] for p in plan if p["kind"] != "aiguillage"}, garde)
        self.assertEqual(set(self.scenes(h["id"])), garde)
        self.assertEqual((r2["titre"], r2["plan"][0]["arc"][:2]), ("Quête", r["plan"][0]["arc"][:2]))
        # Retirer l'étape 1 : rien n'est demandé au modèle, le pack reste jouable
        self.travail("ecrire", h["id"])
        r3 = self.travail("plan", h["id"], action="retirer", etape=1)
        self.assertEqual((r3["nb_scenes"], r3["defi"][0]["etape"]), (2, 2))
        self.assertEqual({p["cle"] for p in r3["plan"] if p["kind"] != "aiguillage"}, set(self.scenes(h["id"])))
        self.travail("pack", h["id"])

    def test_6_dialogues_et_voix(self):
        u = self.creer("hist_univers", proprietaire=self.moi, nom="Voix", slug="voix")
        a = self.creer("hist_fiches", proprietaire=self.moi, univers=u["id"], type="personnage", nom="Ardoise", voix="fr_FR-tom-medium", voix_hauteur=4, voix_vitesse=1.2)
        b = self.creer("hist_fiches", proprietaire=self.moi, univers=u["id"], type="personnage", nom="Brume")
        h = self.creer("hist_histoires", proprietaire=self.moi, univers=u["id"], mode="simple", titre="Voix", idee="un œuf", age=6, nb_scenes=3, version=1,
                       dialogues=True, fiches=[a["id"], b["id"]], voix="fr_FR-siwis-medium", vitesse=0.9)
        self.travail("plan", h["id"])
        self.travail("ecrire", h["id"])
        sc = self.scenes_brutes(h["id"])[0]
        self.assertGreaterEqual(len(sc["repliques"]), 2)
        self.assertTrue({r["qui"] for r in sc["repliques"]} <= {a["id"], b["id"], ""})
        # Répliques corrigées à la main, une voix enregistrée sur la 3e
        rep = [{"cle": "r1", "qui": "", "texte": "Il fait nuit."}, {"cle": "r2", "qui": a["id"], "texte": "Qui est là ?"}, {"cle": "r3", "qui": b["id"], "texte": "Moi !"}]
        url = f"/api/collections/hist_scenes/records/{sc['id']}"
        corps = b'--x\r\nContent-Disposition: form-data; name="sons+"; filename="voix.wav"\r\nContent-Type: audio/wav\r\n\r\n' + faux_moteurs.wav() + b"\r\n--x--\r\n"
        code, r = self.appel("PATCH", url, corps, ctype="multipart/form-data; boundary=x")
        self.assertEqual((code, len(r["sons"])), (200, 1), r)
        self.assertEqual(self.appel("PATCH", url, {"repliques": rep, "enregistrements": {"r3": {"fichier": r["sons"][0], "texte": "Moi !"}}})[0], 200)
        if not shutil.which("ffmpeg") and os.name != "nt":
            self.skipTest("ffmpeg absent")
        faux_moteurs.recu["voix"].clear()
        code, son = self.appel("POST", "/conteur/ecouter", {"scene": sc["id"]}, brut=True)
        self.assertEqual(code, 200, son[:300])
        self.assertEqual(faux_moteurs.recu["voix"], [("fr_FR-siwis-medium", "Il fait nuit.", 0.9), ("fr_FR-tom-medium", "Qui est là ?", 1.08)])
        # Trois morceaux d'une demi-seconde et deux pauses de 0,35 s, à 96 kb/s
        self.assertAlmostEqual(len(son) * 8 / 96000, 2.2, delta=0.2)
        self.assertEqual(self.appel("POST", "/conteur/ecouter", {"texte": "Bonjour", "hauteur": -4, "voix": "fr_FR-tom-medium"}, brut=True)[0], 200)
        self.travail("pack", h["id"])
        # Scène entière enregistrée : Piper ne lit plus rien
        self.appel("PATCH", url, {"enregistrements": {"scene": {"fichier": r["sons"][0], "texte": "x"}}})
        faux_moteurs.recu["voix"].clear()
        self.assertEqual(self.appel("POST", "/conteur/ecouter", {"scene": sc["id"]}, brut=True)[0], 200)
        self.assertEqual(faux_moteurs.recu["voix"], [])
        # Réécrite, la scène perd ses voix enregistrées ; sans dialogues, elle redevient un seul texte
        self.appel("PATCH", f"/api/collections/hist_histoires/records/{h['id']}", {"dialogues": False})
        self.travail("ecrire", h["id"], cle=sc["cle"])
        sc = next(s for s in self.scenes_brutes(h["id"]) if s["id"] == sc["id"])
        self.assertEqual((sc["sons"], bool(sc["enregistrements"]), bool(sc["repliques"])), ([], False, False))


if __name__ == "__main__":
    unittest.main()
