# Installer sur Mac

Il faut un **Mac à puce Apple** (M1 ou plus récent : menu Pomme, « À propos de ce Mac ») et **macOS 14** ou plus récent. Les Mac à puce Intel ne sont pas pris en charge.

> **Version d'essai.** Elle est essayée automatiquement sur un Mac loué par GitHub, pas encore chez une vraie personne. [Raconte comment ça se passe](https://github.com/spideytoto/atelier-histoires-libre/issues/new?template=anomalie.yml), avec ton modèle de Mac et sa mémoire.

## Installer

Ouvre l'application **Terminal** (Cmd + Espace, tape « Terminal »), colle cette ligne et appuie sur Entrée :

```bash
curl -fsSL https://github.com/spideytoto/atelier-histoires-libre/releases/latest/download/installer-mac.sh | bash
```

Aucun mot de passe n'est demandé. « Atelier d'histoires » apparaît dans tes Applications et s'ouvre : une fenêtre de Terminal, puis ton navigateur. **Fermer la fenêtre de Terminal arrête l'Atelier.**

Pourquoi le Terminal ? macOS bloque les applications dont l'auteur ne paie pas l'abonnement développeur d'Apple. Installée ainsi, elle s'ouvre normalement. Tu peux [lire le programme d'installation](../installateur/mac/installer-mac.sh) avant de le lancer.

### Ranger les modèles sur un autre disque

Les modèles prennent 5 à 20 Go chacun. Pour tout mettre ailleurs, donne le dossier à l'installation :

```bash
curl -fsSL https://github.com/spideytoto/atelier-histoires-libre/releases/latest/download/installer-mac.sh | DONNEES="/Volumes/Mon disque/Atelier" bash
```

Le choix est retenu pour les mises à jour. Des histoires déjà créées ne sont pas déplacées : copie d'abord l'ancien dossier.

## Quels modèles ?

Sur Mac, la mémoire est commune au processeur et à la puce graphique, et macOS n'en laisse qu'une partie aux images. La page **Moteurs** en tient compte. Ordre d'idée, calculé et pas encore mesuré :

| Mémoire du Mac | Texte | Images |
|---|---|---|
| 8 Go | Gemma 4 E4B, à l'étroit | aucun : importe tes dessins |
| 16 Go | Gemma 4 12B | klein 4B compressé |
| 24 Go | Gemma 4 26B compressé | klein 9B compressé |
| 32 Go et plus | Gemma 4 26B | klein 9B |

Ferme les autres applications pendant les dessins. Trop lent, ou un message d'erreur ? Prends le modèle en dessous.

## Mettre à jour

Ferme l'Atelier, puis relance la ligne d'installation. Tes histoires et tes modèles ne bougent pas.

## Désinstaller

```bash
rm -rf "/Applications/Atelier d'histoires.app" "$HOME/Applications/Atelier d'histoires.app"
rm -rf "$HOME/Library/Application Support/AtelierHistoires/programme"
```

Pour effacer **aussi tes histoires et les modèles**, c'est définitif :

```bash
rm -rf "$HOME/Library/Application Support/AtelierHistoires"
```

Si tu avais choisi un autre dossier, efface-le aussi dans le Finder.
