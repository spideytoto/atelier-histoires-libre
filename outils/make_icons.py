#!/usr/bin/env python3
"""Génère les icônes de l'appli dans appli/public/ (pip install cairosvg pillow)."""
import io
from pathlib import Path

import cairosvg
from PIL import Image

PUB = Path(__file__).resolve().parent.parent / "appli" / "public"

# Pictogramme : livre ouvert ambre, lune et étoiles qui s'en échappent, sur bleu nuit.
PICTO = """
  <path d="M256 196 C206 168 150 160 96 168 L96 368 C150 360 206 368 256 396 Z" fill="#fde7b0"/>
  <path d="M256 196 C306 168 362 160 416 168 L416 368 C362 360 306 368 256 396 Z" fill="#fbd27a"/>
  <path d="M256 196 L256 396" stroke="#b45309" stroke-width="8" stroke-linecap="round"/>
  <path d="M96 368 C150 360 206 368 256 396 C306 368 362 360 416 368 L416 384 C362 376 306 384 256 412 C206 384 150 376 96 384 Z" fill="#d97706"/>
  <g fill="none" stroke="#e9b85c" stroke-width="7" stroke-linecap="round" opacity=".9">
    <path d="M130 214 C170 208 205 214 232 228"/><path d="M130 246 C170 240 205 246 232 260"/><path d="M130 278 C170 272 205 278 232 292"/>
    <path d="M280 228 C307 214 342 208 382 214"/><path d="M280 260 C307 246 342 240 382 246"/><path d="M280 292 C307 278 342 272 382 278"/>
  </g>
  <path d="M300 92 A46 46 0 1 0 344 150 A36 36 0 1 1 300 92 Z" fill="#fbbf24"/>
  <path d="M196 92 l8 18 18 8 -18 8 -8 18 -8 -18 -18 -8 18 -8 Z" fill="#fde68a"/>
  <path d="M392 96 l5 11 11 5 -11 5 -5 11 -5 -11 -11 -5 11 -5 Z" fill="#fde68a"/>
  <path d="M244 132 l4 9 9 4 -9 4 -4 9 -4 -9 -9 -4 9 -4 Z" fill="#fde68a"/>
"""


def svg(rounded: bool, scale: float = 1.0) -> str:
    bg = '<rect width="512" height="512" rx="112" fill="#1e2440"/>' if rounded else '<rect width="512" height="512" fill="#1e2440"/>'
    off = 256 * (1 - scale)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">{bg}'
            f'<g transform="translate({off} {off + 6 * scale}) scale({scale})">{PICTO}</g></svg>')


def png(src: str, size: int, name: str) -> None:
    data = cairosvg.svg2png(bytestring=src.encode(), output_width=size, output_height=size)
    (PUB / name).write_bytes(data)


def main() -> None:
    PUB.mkdir(exist_ok=True)
    (PUB / "favicon.svg").write_text(svg(True), encoding="utf-8")
    for size, name in ((32, "favicon-32.png"), (192, "icon-192.png"), (512, "icon-512.png")):
        png(svg(True), size, name)
    png(svg(False), 180, "apple-touch-icon.png")
    # Android « maskable » : fond plein, pictogramme réduit à 80 % (zone sûre).
    for size in (192, 512):
        png(svg(False, 0.8), size, f"icon-maskable-{size}.png")
    # favicon.ico (16, 32, 48) pour les vieux navigateurs et Homarr
    im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg(True).encode(), output_width=256, output_height=256)))
    im.save(PUB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("icônes écrites dans", PUB)


if __name__ == "__main__":
    main()
