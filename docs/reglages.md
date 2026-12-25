# Réglages

La plupart des gens n'ont rien à changer. Les réglages sont dans `reglages.json`, dans le dossier des données (`donnees/`, `%LOCALAPPDATA%\AtelierHistoires` sous Windows, `~/Library/Application Support/AtelierHistoires/donnees` sur Mac), créé au premier lancement. Arrête l'Atelier, modifie le fichier, relance.

| Réglage | Par défaut | Rôle |
|---|---|---|
| `adresse` | `127.0.0.1` | `127.0.0.1` : cet ordinateur seulement. `0.0.0.0` : toute la maison |
| `port` | `8100` | adresse de l'appli ; les quatre ports suivants servent en interne |
| `modeles_dossier` | vide | dossier des modèles, par exemple sur un autre disque ; vide = `modeles`, à côté de ce fichier. Sous Windows, double les barres : `"D:\\Modeles"` |
| `texte_url` | vide | adresse d'un moteur de texte que tu gères toi-même ; vide = l'Atelier s'en occupe |
| `images_moteur` | `sdcpp` | `sdcpp` ou `comfyui` |
| `images_url` | vide | adresse d'un moteur d'images que tu gères toi-même ; vide = l'Atelier s'en occupe |
| `texte_options`, `images_options` | vides | options ajoutées au lancement de llama-server ou de sd-server, par exemple `--fit-target 2048` |
| `texte_programme`, `images_programme` | vides | chemin de ton propre llama-server ou sd-server |
| `voix` | `fr_FR-siwis-medium` | voix Piper par défaut |
| `piper_url` | vide | vide = Piper sur cet ordinateur ; sinon un serveur compatible `/v1/audio/speech` (pour une voix `modele#nom`, l'Atelier lui envoie `modele` et `"speaker": "nom"`, que tous ne comprennent pas) |
| `stores`, `github_jeton` | vides | publication, voir [store.md](store.md) |

Chaque réglage peut aussi venir d'une variable d'environnement : `ATELIER_PORT`, `ATELIER_TEXTE_URL`…

## Ouvrir l'Atelier au téléphone de la maison

1. Crée d'abord ton compte sur l'ordinateur : tant qu'il n'y a pas de compte, le premier venu peut devenir administrateur.
2. Mets `"adresse": "0.0.0.0"` et relance.
3. Sur le téléphone, connecté au même Wi-Fi : `http://ADRESSE-DE-L-ORDINATEUR:8100`.

**N'ouvre pas ce port sur Internet.** Un code PIN de 6 caractères et une connexion non chiffrée conviennent à une maison, pas au monde entier.

## Code PIN oublié

Un administrateur supprime le compte (icône Comptes) et en recrée un : les univers et les histoires restent. Si c'est le seul administrateur, arrête l'Atelier et lance ceci, puis ouvre l'adresse affichée par PocketBase pour supprimer les comptes de la collection `users` :

Sous Windows, le programme est `moteurs\pocketbase-…\pocketbase.exe` dans le dossier des données, et `base` est dans `%LOCALAPPDATA%\Programs\AtelierHistoires`.

```bash
donnees/moteurs/pocketbase-*/pocketbase superuser upsert moi@exemple.fr UN-MOT-DE-PASSE --dir donnees/base
donnees/moteurs/pocketbase-*/pocketbase serve --dir donnees/base --hooksDir base/pb_hooks --migrationsDir base/pb_migrations --automigrate=false
```
