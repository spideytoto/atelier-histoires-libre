# Atelier d'histoires

Crée chez toi des **histoires illustrées et racontées à voix haute** pour la conteuse [Telmi](https://telmi.fr) : une histoire simple, ou une aventure « dont tu es le héros » avec des choix, un inventaire, des défis et plusieurs fins.

Tout est fait par des modèles d'IA **installés sur ton ordinateur** : le texte, les images et la voix. Pas d'abonnement, pas de compte en ligne, et tes histoires restent chez toi.

> **Version d'essai.** Tout est essayé automatiquement à chaque changement, mais **pas encore avec une vraie carte graphique** : tu fais partie des premiers. Que ça marche ou non, [raconte-le ici](https://github.com/spideytoto/atelier-histoires-libre/issues/new?template=anomalie.yml), avec ta carte et les modèles choisis.

## Ce qu'on peut faire

1. **Créer un univers** : un héros, un style d'image, des personnages, des lieux, des objets. Chaque fiche a son portrait, réutilisé d'une image à l'autre pour garder la ressemblance.
2. **Donner une idée** : le modèle propose un plan. Verrouille ce qui te plaît, fais refaire le reste, ajoute ou retire des étapes, même dans une histoire à choix.
3. **Écrire et illustrer** les scènes. Tout reste modifiable, y compris la consigne exacte envoyée au dessin.
4. **Donner des voix** : un conteur, des dialogues où chaque personnage a la sienne, ou vos propres voix, au micro ou depuis un fichier audio.
5. **Fabriquer le pack** : un zip pour Telmi Sync, ou à copier sur la carte SD.

## Quel ordinateur ?

Windows 10 ou 11, ou Linux, avec un processeur de PC courant (64 bits). Ou un **Mac à puce Apple** (M1 et suivants), avec macOS 14 ou plus récent : 16 Go de mémoire pour commencer, 32 Go pour être à l'aise. [Le détail pour Mac](docs/mac.md).

| | Pour commencer | Confortable |
|---|---|---|
| Mémoire | 16 Go | 32 Go |
| Carte graphique | 6 à 8 Go (NVIDIA, AMD ou Intel) | 16 Go |
| Place libre | 20 Go | 40 Go |

Sans carte graphique, l'Atelier écrit quand même, et tu importes tes propres dessins.

**Essaie plusieurs modèles.** L'Atelier regarde ta machine et te conseille le meilleur qu'elle devrait supporter, mais deux ordinateurs proches peuvent donner des vitesses très différentes. [Comment choisir](docs/modeles.md).

## Installer

### Windows

1. Télécharge **[Atelier-histoires-installation.exe](https://github.com/spideytoto/atelier-histoires-libre/releases/latest/download/Atelier-histoires-installation.exe)** et double-clique dessus.
2. Windows affiche « Windows a protégé votre ordinateur » : c'est normal pour un petit projet gratuit, dont le programme n'est pas signé. Clique sur **Informations complémentaires**, puis **Exécuter quand même**.
3. Choisis où ranger les modèles (un disque avec de la place), puis ouvre l'Atelier.

Au premier démarrage, il télécharge ses outils (environ 150 Mo), puis ton navigateur s'ouvre. Une fenêtre noire reste ouverte : c'est l'Atelier. **La fermer l'arrête.**

### Mac

Ouvre l'application **Terminal**, colle cette ligne et appuie sur Entrée :

```bash
curl -fsSL https://github.com/spideytoto/atelier-histoires-libre/releases/latest/download/installer-mac.sh | bash
```

L'Atelier apparaît dans tes Applications et s'ouvre. Une fenêtre de Terminal reste ouverte : c'est lui. **La fermer l'arrête.** [Autre disque, mise à jour, désinstallation](docs/mac.md).

### Linux et serveurs maison

Avec Docker : [docs/docker.md](docs/docker.md).

Sans Docker, il faut Python 3.10 ou plus, Node.js 20 ou plus et ffmpeg :

```bash
git clone https://github.com/spideytoto/atelier-histoires-libre
cd atelier-histoires-libre
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
(cd appli && npm ci && npm run build)
.venv/bin/python atelier.py
```

### Ensuite, sur tous les systèmes

1. Crée ton compte : un nom et un code PIN (2 lettres, 4 chiffres).
2. Ouvre **Moteurs**, télécharge un modèle pour le texte et un pour les images, et fais un essai. Compte 5 à 20 Go par modèle.
3. Ajoute l'univers d'exemple, et regarde la notice (bouton **?**).

La voix se télécharge toute seule au premier pack.

## Tes données

Tout est dans un seul dossier : `donnees/`, ou celui choisi à l'installation sous Windows (au départ `%LOCALAPPDATA%\AtelierHistoires`), ou `~/Library/Application Support/AtelierHistoires/donnees` sur Mac. **Pour sauvegarder, arrête l'Atelier et copie ce dossier** ; `modeles` et `moteurs` peuvent être laissés de côté, ils se retéléchargent.

L'Atelier ne répond qu'à ton ordinateur. Pour l'ouvrir au téléphone de la maison : [docs/reglages.md](docs/reglages.md).

## À lire avant de donner une histoire à un enfant

Les modèles se trompent, et rien ne filtre ce qu'ils écrivent ou dessinent. **Un adulte relit le texte et regarde les images avant.**

## Documentation

- [Choisir ses modèles](docs/modeles.md)
- [Installer sur Mac](docs/mac.md)
- [Installer avec Docker](docs/docker.md)
- [Réglages](docs/reglages.md)
- [Publier ses histoires dans un store Telmi](docs/store.md)
- [Comprendre et modifier le code](docs/developper.md)

## Licence

Le code est sous [GPL-3.0](LICENSE) : tu peux l'utiliser, le modifier et le partager, à condition que les versions que tu distribues restent libres. Les modèles ne sont pas dans ce dépôt ; chacun a sa propre licence.

Projet indépendant, compatible avec Telmi. Merci à DantSu pour [Telmi OS](https://github.com/DantSu/Telmi-story-teller) et [Telmi Sync](https://github.com/DantSu/Telmi-Sync), et aux auteurs de [llama.cpp](https://github.com/ggml-org/llama.cpp), [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp), [Piper](https://github.com/OHF-Voice/piper1-gpl) et [PocketBase](https://pocketbase.io).
