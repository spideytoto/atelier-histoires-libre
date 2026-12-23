"""Voix Piper sur cet ordinateur : la voix choisie est téléchargée une fois, puis gardée en mémoire."""
from __future__ import annotations

import os
import re
import threading
import wave
from pathlib import Path

DOSSIER = Path(os.environ.get("VOIX_DIR", "donnees/voix"))
_voix: dict = {}
_verrou = threading.Lock()


def _charger(nom: str):
    try:
        from piper_tts import PiperVoice
        from piper_tts.download_voices import download_voice
    except ImportError:
        raise RuntimeError("Piper n'est pas installé : pip install -r requirements.txt") from None
    if not re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}-[\w]+-[a-z_]+", nom):
        raise RuntimeError(f"Nom de voix invalide : {nom} (exemple : fr_FR-siwis-medium)")
    DOSSIER.mkdir(parents=True, exist_ok=True)
    modele = DOSSIER / f"{nom}.onnx"
    if not (modele.is_file() and Path(f"{modele}.json").is_file()):
        try:
            modele = DOSSIER / f"{download_voice(nom, DOSSIER)}.onnx"  # une voix renommée garde ses anciens noms
        except Exception as e:  # noqa: BLE001 - réseau, nom inconnu…
            raise RuntimeError(f"Téléchargement de la voix {nom} impossible ({e}).") from None
    return PiperVoice.load(modele)


def dire(texte: str, nom: str, vitesse: float, wav: Path) -> None:
    with _verrou:  # un seul calcul à la fois, et une seule voix gardée
        if nom not in _voix:
            v = _charger(nom)
            _voix.clear()
            _voix[nom] = v
        from piper_tts import SynthesisConfig
        base = float(getattr(_voix[nom].config, "length_scale", 1.0) or 1.0)
        reglage = SynthesisConfig(length_scale=base / max(0.5, min(2.0, vitesse or 1.0)))
        with wave.open(str(wav), "wb") as f:
            _voix[nom].synthesize_wav(texte, f, syn_config=reglage)
