"""Voix Piper sur cet ordinateur : la voix choisie est téléchargée une fois, puis gardée en mémoire.

Une voix à plusieurs locuteurs se choisit avec « # » : fr_FR-upmc-medium#pierre, ou fr_FR-mls-medium#12."""
from __future__ import annotations

import os
import re
import threading
import wave
from pathlib import Path

DOSSIER = Path(os.environ.get("VOIX_DIR", "donnees/voix"))
GARDEES = 4  # voix en mémoire (environ 60 Mo chacune) : les dialogues passent de l'une à l'autre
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


def _locuteur(config, choix: str) -> int | None:
    if not choix:
        return None
    noms = {str(k).lower(): int(n) for k, n in (config.speaker_id_map or {}).items()}
    n = int(choix) if choix.isdigit() else noms.get(choix.lower(), -1)
    if not 0 <= n < config.num_speakers:
        connus = ", ".join(list(noms)[:20]) if config.num_speakers > 1 else "une seule voix dans ce modèle"
        raise RuntimeError(f"Voix « {choix} » inconnue ({connus}).")
    return n


def dire(texte: str, nom: str, vitesse: float, wav: Path) -> None:
    nom, _, choix = nom.partition("#")
    with _verrou:  # un seul calcul à la fois
        v = _voix.pop(nom, None) or _charger(nom)
        _voix[nom] = v  # la plus récente à la fin
        while len(_voix) > GARDEES:
            del _voix[next(iter(_voix))]
        from piper_tts import SynthesisConfig
        base = float(getattr(v.config, "length_scale", 1.0) or 1.0)
        reglage = SynthesisConfig(speaker_id=_locuteur(v.config, choix.strip()), length_scale=base / max(0.5, min(2.0, vitesse or 1.0)))
        with wave.open(str(wav), "wb") as f:
            v.synthesize_wav(texte, f, syn_config=reglage)
