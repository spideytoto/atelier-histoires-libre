"""Faux modèle de texte, faux moteur d'images (API sd-server) et fausse voix : pour essayer l'Atelier sans carte graphique."""
from __future__ import annotations

import base64
import io
import json
import struct
import sys
import wave
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

recu: dict = {"images": []}


def png(w: int, h: int) -> bytes:
    ligne = b"\0" + b"\x2a\x7f\x8c" * w
    bloc = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(ligne * h)) + bloc(b"IEND", b"")


def wav() -> bytes:
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)  # noqa: E702
        w.writeframes(b"".join(struct.pack("<h", 6000 if i // 50 % 2 else -6000) for i in range(11025)))
    return f.getvalue()


def selon_schema(s: dict, nom: str = "", ids: list | None = None):
    """Une réponse qui respecte le schéma JSON demandé par le conteur."""
    if s["type"] == "object":
        return {k: selon_schema(v, k, ids) for k, v in s["properties"].items()}
    if s["type"] == "array":
        if nom == "noeuds":
            return [{**selon_schema(s["items"]), "id": i} for i in ids or []]
        return [selon_schema(s["items"], nom) for _ in range(max(3, s.get("minItems", 0)))]
    return "Ardoise" if nom == "fiches" else f"Ardoise avance ({nom or 'texte'})."


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def rendre(self, corps, code=200, ctype="application/json"):
        data = corps if isinstance(corps, bytes) else json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        d = recu["images"][int(self.path.rsplit("/", 1)[1])]
        self.rendre({"status": "completed", "result": {"images": [{"b64_json": base64.b64encode(png(d["width"], d["height"])).decode()}]}})

    def do_POST(self):  # noqa: N802
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/sdcpp/v1/img_gen":
            recu["images"].append(d)
            return self.rendre({"id": str(len(recu["images"]) - 1)}, 202)
        if self.path == "/v1/audio/speech":
            return self.rendre(wav(), ctype="audio/wav")
        demande = d["messages"][-1]["content"]
        if "response_format" in d:
            ids = [l[2:].split(" : ")[0] for l in demande.splitlines() if l.startswith("- ") and " : " in l]
            texte = json.dumps(selon_schema(d["response_format"]["json_schema"]["schema"], ids=ids))
        else:
            texte = "a small slate-blue dragon"
        self.rendre({"choices": [{"message": {"content": texte}}]})


def demarrer(port: int = 0) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Faux)


if __name__ == "__main__":
    s = demarrer(int(sys.argv[1]) if len(sys.argv) > 1 else 8080)
    print("Faux moteurs sur le port", s.server_port, flush=True)
    s.serve_forever()
