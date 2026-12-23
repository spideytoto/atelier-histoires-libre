# Réglages

Ils sont dans `donnees/reglages.json`, créé au premier lancement. Arrête l'Atelier, modifie le fichier, relance.

| Réglage | Par défaut | Rôle |
|---|---|---|
| `adresse` | `127.0.0.1` | `127.0.0.1` : cet ordinateur seulement. `0.0.0.0` : toute la maison |
| `port` | `8100` | adresse de l'appli ; les trois ports suivants servent en interne |
| `texte_url` | `http://127.0.0.1:8080` | moteur de texte (llama.cpp) |
| `images_moteur` | `sdcpp` | `sdcpp` ou `comfyui` |
| `images_url` | vide | moteur d'images ; vide = pas de dessin |
| `voix` | `fr_FR-siwis-medium` | voix Piper par défaut |
| `piper_url` | vide | vide = Piper sur cet ordinateur ; sinon un serveur compatible `/v1/audio/speech` |
| `stores`, `github_jeton` | vides | publication, voir [store.md](store.md) |

Chaque réglage peut aussi venir d'une variable d'environnement : `ATELIER_PORT`, `ATELIER_TEXTE_URL`…

## Ouvrir l'Atelier au téléphone de la maison

1. Crée d'abord ton compte sur l'ordinateur : tant qu'il n'y a pas de compte, le premier venu peut devenir administrateur.
2. Mets `"adresse": "0.0.0.0"` et relance.
3. Sur le téléphone, connecté au même Wi-Fi : `http://ADRESSE-DE-L-ORDINATEUR:8100`.

**N'ouvre pas ce port sur Internet.** Un code PIN de 6 caractères et une connexion non chiffrée conviennent à une maison, pas au monde entier.

## Code PIN oublié

Un administrateur supprime le compte (icône Comptes) et en recrée un : les univers et les histoires restent. Si c'est le seul administrateur, arrête l'Atelier et lance ceci, puis ouvre l'adresse affichée par PocketBase pour supprimer les comptes de la collection `users` :

```bash
donnees/moteurs/pocketbase-*/pocketbase superuser upsert moi@exemple.fr UN-MOT-DE-PASSE --dir donnees/base
donnees/moteurs/pocketbase-*/pocketbase serve --dir donnees/base --hooksDir base/pb_hooks --migrationsDir base/pb_migrations --automigrate=false
```
