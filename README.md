# Atelier d'histoires

Crée chez toi des **histoires illustrées et racontées à voix haute** pour la conteuse [Telmi](https://telmi.fr) : une histoire simple, ou une aventure « dont tu es le héros » avec des choix, un inventaire, des défis et plusieurs fins.

Tout est fait par des modèles d'IA **installés sur ton ordinateur** : le texte, les images et la voix. Pas d'abonnement, pas de compte en ligne, et tes histoires restent chez toi.

> **Projet en construction.** L'Atelier fonctionne de bout en bout dans nos essais automatiques, avec de faux moteurs. L'installation en un clic et le choix assisté des modèles ne sont pas encore faits : il faut pour l'instant être à l'aise avec un terminal.

## Ce qu'on peut faire

1. **Créer un univers** : un héros, un style d'image, des personnages, des lieux, des objets. Chaque fiche a son portrait, réutilisé d'une image à l'autre pour garder la ressemblance.
2. **Donner une idée** : le modèle propose un plan, que tu corriges.
3. **Écrire et illustrer** les scènes. Tout reste modifiable, y compris la consigne exacte envoyée au dessin.
4. **Fabriquer le pack** : un zip pour Telmi Sync, ou à copier sur la carte SD.

## Quel ordinateur ?

Une carte graphique change tout pour les images. **Lis [docs/modeles.md](docs/modeles.md) avant de télécharger quoi que ce soit** : il aide à choisir les modèles selon ta machine.

Aucun tableau ne remplace un essai. Deux ordinateurs proches peuvent donner des vitesses très différentes : teste deux ou trois modèles sur la même petite histoire, et garde celui qui te convient.

## Installer

Il faut [Python](https://www.python.org/downloads/) 3.10 ou plus, [Node.js](https://nodejs.org) 20 ou plus et [ffmpeg](https://ffmpeg.org/download.html).

```bash
git clone https://github.com/spideytoto/atelier-histoires-libre
cd atelier-histoires-libre
python -m pip install -r requirements.txt
cd appli && npm ci && npm run build && cd ..
python atelier.py
```

Le navigateur s'ouvre sur `http://localhost:8100`. Crée ton compte (un nom et un code PIN), ajoute l'univers d'exemple, et regarde la notice (bouton **?**).

Il reste à brancher les deux moteurs :

| Pour | Programme | Comment faire |
|---|---|---|
| le texte | llama.cpp | [docs/modeles.md](docs/modeles.md#le-texte) |
| les images | stable-diffusion.cpp, ou ComfyUI si tu l'as déjà | [docs/modeles.md](docs/modeles.md#les-images) |
| la voix | Piper | rien à faire, la voix se télécharge au premier pack |

Sans moteur d'images, l'Atelier marche quand même : tu importes tes propres dessins.

## Tes données

Tout est dans le dossier `donnees/` : la base, les images, les voix, les réglages. **Pour sauvegarder, arrête l'Atelier et copie ce dossier.**

L'Atelier ne répond qu'à ton ordinateur. Pour l'ouvrir au téléphone de la maison : [docs/reglages.md](docs/reglages.md).

## À lire avant de donner une histoire à un enfant

Les modèles se trompent, et rien ne filtre ce qu'ils écrivent ou dessinent. **Un adulte relit le texte et regarde les images avant.**

## Documentation

- [Choisir ses modèles](docs/modeles.md)
- [Réglages](docs/reglages.md)
- [Publier ses histoires dans un store Telmi](docs/store.md)
- [Comprendre et modifier le code](docs/developper.md)

## Licence

Le code est sous [GPL-3.0](LICENSE) : tu peux l'utiliser, le modifier et le partager, à condition que les versions que tu distribues restent libres. Les modèles ne sont pas dans ce dépôt ; chacun a sa propre licence.

Projet indépendant, compatible avec Telmi. Merci à DantSu pour [Telmi OS](https://github.com/DantSu/Telmi-story-teller) et [Telmi Sync](https://github.com/DantSu/Telmi-Sync), et aux auteurs de [llama.cpp](https://github.com/ggml-org/llama.cpp), [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp), [Piper](https://github.com/OHF-Voice/piper1-gpl) et [PocketBase](https://pocketbase.io).
