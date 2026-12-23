# Installer avec Docker (Linux, serveur maison)

Sous Windows, prends plutôt l'[installateur](../README.md#windows).

## Installer

```bash
mkdir atelier-histoires && cd atelier-histoires
curl -O https://raw.githubusercontent.com/spideytoto/atelier-histoires-libre/main/docker-compose.yml
docker compose up -d
```

Ouvre `http://ADRESSE-DE-LA-MACHINE:8100` et **crée ton compte tout de suite** : tant qu'il n'y en a pas, le premier venu sur le réseau peut devenir administrateur. Va ensuite dans **Moteurs** (icône puce) pour télécharger les modèles.

Avec Portainer : Stacks → Add stack, colle le contenu de [docker-compose.yml](../docker-compose.yml), et remplace `./donnees` par un vrai chemin, par exemple `/srv/atelier-histoires`.

## La carte graphique

| Carte | À faire |
|---|---|
| AMD, Intel | rien, c'est le réglage de départ |
| NVIDIA | installer [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), puis changer les lignes indiquées dans `docker-compose.yml` |
| aucune | efface les deux lignes `devices` ; le texte sera lent et les images trop longues |

La page **Moteurs** affiche les cartes vues. Si la tienne n'y est pas, l'Atelier ne s'en servira pas : regarde `docker logs atelier-histoires` et `donnees/journaux/`.

> L'image Docker est essayée automatiquement à chaque changement, mais pas encore avec une vraie carte graphique.

## Mettre à jour, sauvegarder

```bash
docker compose pull && docker compose up -d
```

Pour sauvegarder : `docker compose stop`, copie le dossier `donnees`, `docker compose start`.

**N'ouvre pas ce port sur Internet** ([pourquoi](reglages.md#ouvrir-latelier-au-téléphone-de-la-maison)).
