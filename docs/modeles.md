# Choisir ses modèles

Les modèles ne sont pas fournis : tu les télécharges chez leurs éditeurs. Prends **le meilleur que ta machine supporte**, puis vérifie par un essai.

## Avant tout : essaie

Les chiffres ci-dessous viennent des éditeurs et de tests publiés. Ce sont des points de départ, pas des promesses.

1. Commence par le modèle conseillé pour ta machine.
2. Fais une histoire simple de 3 scènes, avec une image par scène.
3. Trop lent, ou le programme s'arrête ? Prends la taille en dessous. Tout va bien ? Essaie celle au-dessus.

Compare toujours **avec la même idée et les mêmes personnages**, sinon tu compares les histoires et pas les modèles.

**Connaître sa machine.** Sous Windows : Gestionnaire des tâches → Performance. Note la **mémoire** (RAM) et la **mémoire dédiée du GPU** (VRAM).

## Le texte

Famille conseillée : [Gemma 4](https://unsloth.ai/docs/models/gemma-4), sous licence Apache 2.0. La mémoire indiquée est le total RAM + VRAM que le modèle occupe en version 4 bits ; il en faut un peu plus pour le reste de l'ordinateur.

| Modèle | Mémoire occupée | Pour quelle machine | Nom à télécharger |
|---|---|---|---|
| Gemma 4 26B-A4B | 16 à 18 Go | 32 Go de RAM, même avec une petite carte graphique | `unsloth/gemma-4-26B-A4B-it-GGUF:Q4_K_M` |
| Gemma 4 12B | 7 à 8 Go | 16 Go de RAM | voir la page Gemma 4 ci-dessus |
| Gemma 4 E4B | 5,5 à 6 Go | 8 à 16 Go de RAM | `unsloth/gemma-4-E4B-it-GGUF:Q4_K_M` |

**Ce que nous avons mesuré :** le 26B-A4B écrit 19 jetons par seconde (une scène en 20 secondes environ) avec une carte de 6 Go (GTX 1660 Ti), 32 Go de RAM et un Ryzen 7 5800X. C'est lui qui a servi à mettre au point l'Atelier. **Les deux plus petits n'ont pas encore été essayés avec l'Atelier** : les histoires interactives, plus exigeantes, pourraient leur poser problème.

**Installer** [llama.cpp](https://github.com/ggml-org/llama.cpp/releases), puis dans un terminal :

```bash
llama-server -hf unsloth/gemma-4-26B-A4B-it-GGUF:Q4_K_M -c 8192 -ngl 99 --n-cpu-moe 99 --reasoning-budget 0 --no-mmproj -np 1 --host 127.0.0.1 --port 8080
```

- Le modèle se télécharge au premier lancement.
- `--n-cpu-moe 99` garde une grande partie du 26B dans la RAM : c'est ce qui le fait tenir avec une petite carte. Inutile pour les autres modèles.
- `--reasoning-budget 0` empêche le modèle de « réfléchir » longuement avant de répondre.
- « Out of memory » : remplace `-ngl 99` par `-ngl 20`, ou prends un modèle plus petit.

## Les images

Famille conseillée : [FLUX.2 klein](https://bfl.ai/blog/flux2-klein-towards-interactive-visual-intelligence?mode=reply). Elle accepte plusieurs images de référence, ce qui garde le même visage d'une scène à l'autre.

| Modèle | Pour quelle machine | Licence |
|---|---|---|
| **klein 9B** | carte de 16 Go et 32 Go de RAM ; possible avec moins en version compressée, à essayer | usage non commercial, conditions à accepter sur la page de l'éditeur |
| **klein 4B** | carte de 8 Go ; possible avec 6 Go, plus lent | Apache 2.0, libre |

Le 9B a servi à mettre au point l'Atelier, avec une carte AMD de 16 Go. Pour faire des histoires à la maison, sa licence non commerciale ne gêne pas ; si tu veux **vendre** quelque chose, prends le 4B. Dans un test publié, une RTX 3060 Ti de 8 Go met [15 à 30 secondes par image](https://localaimaster.com/blog/run-flux-on-low-vram-gpu) avec le 4B.

Sans carte graphique, compte sur tes propres dessins : le calcul serait beaucoup trop long.

### Avec stable-diffusion.cpp

Il marche avec les cartes NVIDIA, AMD et Intel. Télécharge la version de ta carte sur sa [page des versions](https://github.com/leejet/stable-diffusion.cpp/releases) : CUDA pour NVIDIA, Vulkan pour les autres.

Il faut **trois fichiers**. Les liens sont dans [son guide FLUX.2](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/flux2.md) :

| | klein 9B | klein 4B |
|---|---|---|
| le modèle | FLUX.2 Klein 9B | FLUX.2 Klein 4B |
| le lecteur de consigne | Qwen3 **8B** | Qwen3 **4B** |
| le décodeur | FLUX.2 VAE | FLUX.2 VAE |

Ne mélange pas les deux colonnes : le 9B ne marche pas avec Qwen3 4B, ni l'inverse. Ne prends pas non plus une version « Base », beaucoup plus lente.

```bash
sd-server --diffusion-model flux-2-klein-4b.gguf --llm qwen3-4b.gguf --vae flux2-vae.safetensors --offload-to-cpu --listen-port 8188
```

Puis, dans `donnees/reglages.json` : `"images_moteur": "sdcpp"` et `"images_url": "http://127.0.0.1:8188"`, et relance l'Atelier.

> Ce moteur n'a pas encore été essayé par nous avec une vraie carte graphique.

### Avec ComfyUI

Si tu as déjà un ComfyUI qui dessine avec FLUX.2 klein : `"images_moteur": "comfyui"` et `"images_url": "http://127.0.0.1:8188"`. Les fichiers attendus par défaut sont ceux du 4B. Pour le 9B, lance l'Atelier avec ces variables :

```
KLEIN_UNET=flux-2-klein-9b-fp8.safetensors
KLEIN_CLIP=qwen_3_8b_fp8mixed.safetensors
```

### Texte et images sur la même carte

Les deux moteurs ouverts ensemble peuvent dépasser la mémoire de la carte. Si ça bloque, écris d'abord toute l'histoire, arrête le moteur de texte, puis lance les images.

## La voix

[Piper](https://github.com/OHF-Voice/piper1-gpl) tourne sur n'importe quel ordinateur, sans carte graphique. La voix par défaut est `fr_FR-siwis-medium` ; on en change dans chaque histoire. [Écouter les voix](https://rhasspy.github.io/piper-samples/). Chaque voix a sa propre licence, à vérifier avant de publier.
