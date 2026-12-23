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


def port_libre() -> int:
    """Un port dont les trois suivants sont libres aussi (atelier.py en utilise quatre)."""
    for p in range(21000, 40000, 10):
        try:
            for i in range(4):
                with socket.socket() as s:
                    s.bind(("127.0.0.1", p + i))
            return p
        except OSError:
            continue
    raise RuntimeError("aucun port libre")


class Essai(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.faux = faux_moteurs.demarrer()
        threading.Thread(target=cls.faux.serve_forever, daemon=True).start()
        moteurs = f"http://127.0.0.1:{cls.faux.server_port}"
        cls.tmp = tempfile.mkdtemp()
        port = port_libre()
        cls.url = f"http://127.0.0.1:{port}"
        cls.atelier = subprocess.Popen(
            [sys.executable, str(RACINE / "atelier.py"), "--sans-navigateur", "--donnees", cls.tmp],
            env={**os.environ, "ATELIER_PORT": str(port), "ATELIER_TEXTE_URL": moteurs, "ATELIER_IMAGES_URL": moteurs,
                 "ATELIER_PIPER_URL": moteurs, "PYTHONUTF8": "1", "ATTENTE_SECONDES": "0.2"})
        fin = time.time() + 120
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

    def travail(self, nom, hid):
        code, r = self.appel("POST", f"/conteur/{nom}", {"histoire": hid})
        self.assertEqual(code, 202, r)
        for _ in range(300):
            time.sleep(0.3)
            h = self.appel("GET", f"/api/collections/hist_histoires/records/{hid}")[1]
            if not h["travail"]:
                self.assertEqual(h["erreur"], "")
                return h
        self.fail(f"{nom} : trop long")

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
        self.assertEqual(self.appel("DELETE", f"/api/atelier/compte/{moi}", jeton=admin)[0], 204)
        # Dix codes faux : pause
        codes = [self.appel("POST", "/api/pin-login", {"pin": "ZZ0000"}, jeton="")[0] for _ in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])
        type(self).jeton = admin
        type(self).moi = r["record"]["id"]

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
        envoye = faux_moteurs.recu["images"][-1]
        self.assertEqual((envoye["prompt"], len(envoye["ref_images"])), ("a dragon", 1))  # rien d'ajouté à la consigne
        self.assertEqual(self.appel("DELETE", f"/images/jobs/{j['id']}")[0], 200)
        for mode in ("simple", "interactive"):
            with self.subTest(mode):
                h = self.creer("hist_histoires", proprietaire=self.moi, univers=u["id"], mode=mode, titre="Essai", idee="un œuf",
                               age=6, nb_scenes=3, recits=1, version=1, fiches=[f["id"], o["id"]])
                h = self.travail("plan", h["id"])
                self.assertGreaterEqual(len(h["plan"]), 3)
                self.travail("ecrire", h["id"])
                if not shutil.which("ffmpeg"):
                    self.skipTest("ffmpeg absent")
                h = self.travail("pack", h["id"])
                pack = self.appel("GET", f"/api/files/hist_histoires/{h['id']}/{h['pack']}", brut=True)[1]
                noms = zipfile.ZipFile(io.BytesIO(pack)).namelist()
                self.assertTrue({"metadata.json", "nodes.json"} <= set(noms), noms)
                code, sd = self.appel("GET", f"/conteur/sd?histoire={h['id']}", brut=True)
                self.assertEqual(code, 200)
                self.assertTrue(all(n.startswith("Stories/") for n in zipfile.ZipFile(io.BytesIO(sd)).namelist()))


if __name__ == "__main__":
    unittest.main()
