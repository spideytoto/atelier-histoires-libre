# Choisir ses modèles

Les modèles ne sont pas fournis avec l'Atelier : la page **Moteurs** les télécharge chez Hugging Face, quand tu le demandes. Prends **le meilleur que ta machine supporte**, puis vérifie par un essai.

## La méthode

1. Commence par le modèle marqué « Conseillé ici ».
2. Clique sur **Faire un essai**, puis crée une histoire simple de 3 scènes avec une image par scène.
3. Trop lent, ou un message d'erreur ? Prends le modèle en dessous. Tout va bien ? Essaie celui au-dessus.

Compare toujours **avec la même idée et les mêmes personnages**, sinon tu compares les histoires et pas les modèles.

Le conseil vient de calculs sur la mémoire, pas de mesures sur ton ordinateur. C'est un point de départ.

## Le texte

Famille [Gemma 4](https://unsloth.ai/docs/models/gemma-4), licence Apache 2.0. « Mémoire » : mémoire de l'ordinateur plus celle de la carte graphique.

| Modèle | À télécharger | Conseillé à partir de |
|---|---|---|
| Gemma 4 26B | 16,9 Go | 26 Go de mémoire |
| Gemma 4 26B compressé | 12,9 Go | 21 Go |
| Gemma 4 12B | 7,1 Go | 14 Go |
| Gemma 4 E4B | 5 Go | 7 Go |

**Ce que nous avons mesuré :** le 26B écrit une scène en 20 secondes environ avec une carte de 6 Go (GTX 1660 Ti), 32 Go de mémoire et un Ryzen 7 5800X. C'est lui qui a servi à mettre au point l'Atelier. Les histoires à choix sont plus exigeantes : les deux plus petits modèles pourraient avoir du mal.

**Un autre modèle ?** Dépose un fichier `.gguf` dans le sous-dossier `modeles/texte` de tes données : il apparaît sur la page Moteurs.

## Les images

Famille [FLUX.2 klein](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence?mode=reply). Elle accepte plusieurs images de référence, ce qui garde le même visage d'une scène à l'autre. La taille compte les trois fichiers nécessaires.

| Modèle | À télécharger | Conseillé à partir de | Licence |
|---|---|---|---|
| **klein 9B** | 19 Go | carte de 16 Go, 32 Go de mémoire | usage non commercial |
| **klein 9B compressé** | 11 Go | carte de 8 Go, 16 Go de mémoire | usage non commercial |
| **klein 4B** | 8,9 Go | carte de 6 Go, 16 Go de mémoire | Apache 2.0 |
| **klein 4B compressé** | 5,3 Go | carte de 4 Go, 8 Go de mémoire | Apache 2.0 |

Le 9B a servi à mettre au point l'Atelier, avec une carte AMD de 16 Go. Sa licence non commerciale convient aux histoires de la maison ; si tu veux **vendre** quelque chose, prends le 4B.

**Sur Mac**, la mémoire est commune : le conseil en tient compte, voir [docs/mac.md](mac.md).

Sans carte graphique, compte sur tes propres dessins : le calcul serait beaucoup trop long.

## Un moteur à la fois

Le texte et les images passent chacun leur tour, pour ne pas saturer la carte. Changer de moteur prend le temps de recharger un modèle. Pour aller plus vite, écris toute l'histoire d'abord, puis demande toutes les images. Après 10 minutes sans travail, le moteur s'arrête et rend la mémoire.

## La voix

[Piper](https://github.com/OHF-Voice/piper1-gpl) tourne sur n'importe quel ordinateur, sans carte graphique. La voix par défaut est `fr_FR-siwis-medium` ; on en change dans chaque histoire, et dans la fiche de chaque personnage pour les dialogues. [Écouter les voix](https://rhasspy.github.io/piper-samples/).

Certains modèles contiennent plusieurs voix. Ajoute `#` et le nom ou le numéro de la voix : `fr_FR-upmc-medium#pierre`, `fr_FR-mls-medium#12`. Une voix prend environ 60 Mo, téléchargée la première fois.
Chaque voix a sa propre licence, à vérifier avant de publier.

## Utiliser ses propres moteurs

Pour ceux qui ont déjà un llama.cpp, un sd-server ou un ComfyUI : dans [reglages.json](reglages.md), donne leur adresse. L'Atelier ne s'occupe alors plus de les démarrer, et la page Moteurs l'indique.

```json
"texte_url": "http://127.0.0.1:8080",
"images_moteur": "comfyui",
"images_url": "http://127.0.0.1:8188"
```

ComfyUI : les fichiers attendus sont ceux du klein 4B. Pour le 9B, lance l'Atelier avec ces variables d'environnement :

```
KLEIN_UNET=flux-2-klein-9b-fp8.safetensors
KLEIN_CLIP=qwen_3_8b_fp8mixed.safetensors
```

Pour une version du moteur faite pour ta carte (CUDA, ROCm), donne plutôt le chemin du programme : `texte_programme` ou `images_programme`. L'Atelier continue de gérer les modèles et le tour de rôle.
