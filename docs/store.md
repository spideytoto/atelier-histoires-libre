# Publier dans un store Telmi

Facultatif. Un store est un dépôt GitHub public que Telmi Sync sait lire : tes histoires y deviennent téléchargeables **par tout le monde**.

1. Crée sur GitHub un dépôt **public** avec un README (par exemple `mes-histoires`).
2. Crée un jeton : *Settings* → *Developer settings* → *Fine-grained tokens*. Choisis **ce seul dépôt**, et la permission *Contents : Read and write*.
3. Dans `donnees/reglages.json` :
   ```json
   "stores": "mon-compte/mes-histoires=Mes histoires",
   "github_jeton": "github_pat_…"
   ```
   Pour plusieurs stores, sépare-les par un point-virgule.
4. Relance l'Atelier : l'icône boutique apparaît, et la page d'une histoire propose « Publier ».
5. Dans Telmi Sync : *Stores* → *+ Ajouter un store* → `https://raw.githubusercontent.com/mon-compte/mes-histoires/main/store.json`

Le jeton est un mot de passe : ne partage jamais ton dossier `donnees/`.

Avant de publier, retire ce qui désigne un enfant (prénom, école, photo utilisée comme modèle).
