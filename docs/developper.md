# Comprendre et modifier le code

```
navigateur ── atelier.py (port 8100) ─┬─ appli/dist        l'interface (React, Vite, Tailwind)
                                      ├─ /api/      PocketBase        comptes et données (port 8101)
                                      ├─ /conteur/  conteur/server.py écriture, packs, store (8102)
                                      ├─ /images/   images/server.py  file des dessins (8103)
                                      ├─ /llm/      modèle de texte
                                      └─ /moteurs/  moteurs.py        choix et téléchargement des modèles
conteur et file des dessins ── moteurs.py (8104) ── llama-server ou sd-server, un seul à la fois
```

- `atelier.py` télécharge PocketBase (version fixée, empreinte vérifiée), lance les programmes, sert l'interface et relaie. Les journaux sont dans `donnees/journaux/`.
- `moteurs.py` tient le catalogue des modèles, les télécharge (reprise, empreinte vérifiée) et démarre le bon moteur quand on en a besoin. Pour changer de version de moteur : `LLAMA`, `SD` et les empreintes de `PROGRAMMES`. Sur Mac, le moteur d'images est compilé par nous (`installateur/mac/compiler-images.sh`) : la version officielle n'utilise pas la puce graphique.
- `base/pb_migrations` crée les collections. **Pour ajouter un champ : une nouvelle migration**, jamais une modification de l'ancienne.
- `base/pb_hooks` : comptes et connexion par PIN.
- `conteur/interactif.py` construit la structure des histoires à choix ; le modèle n'écrit que les textes. `conteur/telmi.py` vérifie l'histoire et produit le format Telmi.

- Chaque étape du plan a une `cle`, et sa scène porte la même : c'est ainsi que les textes suivent quand le plan change (`aligner` dans `conteur/server.py`). Un plan plus ancien prend `n1`, `n2`…
- `hist_scenes.repliques` : `[{cle, qui, texte}]`, `qui` = fiche du personnage, vide = conteur. `texte` garde toujours la scène entière. `enregistrements` : `{clé de réplique ou "scene": {fichier, texte lu}}`, les sons sont dans `sons`.

- `appli/src/installation.tsx` regroupe ce qu'une installation particulière peut changer (base, connexion, textes). Le remplacer suffit pour brancher l'interface sur un serveur déjà en place.

**Règle du projet :** rien n'est ajouté en cachette aux consignes d'image. Tout ce qui part au modèle est visible et modifiable dans l'appli.

## Travailler sur l'interface

```bash
python tests/faux_moteurs.py 8080        # terminal 1 : faux moteurs, sans carte graphique
ATELIER_TEXTE_URL=http://127.0.0.1:8080 ATELIER_IMAGES_URL=http://127.0.0.1:8080 python atelier.py --sans-navigateur   # terminal 2
cd appli && npm run dev                  # terminal 3 : http://localhost:8083
```

## Vérifier

```bash
python -m unittest discover tests -v     # essai complet, du premier compte au pack Telmi
python outils/controle_prive.py          # aucun e-mail, adresse de maison ou jeton dans le dépôt
```

Sur GitHub (onglet Actions) :

- à chaque changement : essai complet sous Linux et Windows, fabrication puis installation des versions Windows et Mac, image Docker ;
- à la demande, « Essai avec de vrais modèles » : télécharge un petit modèle de texte et un d'images, écrit une histoire, dessine et fabrique le pack. Le résultat est à relire par un humain.

## Publier une version

Sur GitHub : [nouvelle version](https://github.com/spideytoto/atelier-histoires-libre/releases/new), une étiquette du type `v0.2.0`, puis « Publish release ». En ligne de commande :

```bash
git tag v0.2.0 && git push origin v0.2.0
```

Une demi-heure plus tard, les installateurs Windows et Mac, essayés, sont ajoutés à la version, et l'image Docker est publiée.
