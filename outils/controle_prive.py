#!/usr/bin/env python3
"""Refuse les informations personnelles dans le dépôt : e-mails, adresses de réseau privé, adresses MAC, jetons."""
import re
import subprocess
import sys

MOTIFS = {
    "e-mail": r"[\w.+-]+@(?!atelier\.invalid|exemple\.fr|b\.fr)[\w-]+\.[a-z]{2,}",
    "adresse de réseau privé": r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
    "adresse MAC": r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b",
    "jeton": r"\b(?:github_pat_\w{20,}|gh[pousr]_\w{20,}|hf_\w{20,}|sk-[\w-]{20,})",
}
IGNORES = ("appli/package-lock.json", "LICENSE")

fichiers = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.splitlines()
trouves = 0
for f in fichiers:
    if f in IGNORES:
        continue
    try:
        lignes = open(f, encoding="utf-8").read().splitlines()
    except (UnicodeDecodeError, FileNotFoundError):
        continue
    for n, ligne in enumerate(lignes, 1):
        for nom, motif in MOTIFS.items():
            if re.search(motif, ligne):
                print(f"{f}:{n} : {nom}")
                trouves += 1
sys.exit(1 if trouves else 0)
