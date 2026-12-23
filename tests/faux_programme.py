"""Tient lieu de llama-server et de sd-server : mêmes options, réponses de faux_moteurs.py. Note tout dans $FAUX_JOURNAL."""
import json
import os
import sys

import faux_moteurs

if "--list-devices" in sys.argv:
    print("Available devices:\n  Vulkan0: NVIDIA GeForce GTX 1660 Ti (6144 MiB, 5900 MiB free)\n  Vulkan1: Intel(R) UHD Graphics 770 (15900 MiB, 15000 MiB free)")
    raise SystemExit


def option(*noms):
    return next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a in noms), "")


def noter(**k):
    with open(os.environ["FAUX_JOURNAL"], "a", encoding="utf-8") as f:
        f.write(json.dumps(k) + "\n")


class Programme(faux_moteurs.Faux):
    def do_GET(self):  # noqa: N802
        if self.path in ("/health", "/sdcpp/v1/capabilities"):
            return self.rendre({})
        super().do_GET()

    def do_POST(self):  # noqa: N802
        avant = len(faux_moteurs.recu["images"])
        super().do_POST()
        for d in faux_moteurs.recu["images"][avant:]:
            noter(dessin=d["prompt"], references=len(d["ref_images"]))


modele = option("-m", "--diffusion-model")
if os.path.getsize(modele) < 10:
    raise SystemExit("modèle illisible")
noter(demarre="images" if "--diffusion-model" in sys.argv else "texte", modele=os.path.basename(modele))
faux_moteurs.ThreadingHTTPServer(("127.0.0.1", int(option("--port", "--listen-port"))), Programme).serve_forever()
