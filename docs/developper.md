# Comprendre et modifier le code

```
navigateur ── atelier.py (port 8100) ─┬─ appli/dist        l'interface (React, Vite, Tailwind)
                                      ├─ /api/      PocketBase        comptes et données (port 8101)
                                      ├─ /conteur/  conteur/server.py écriture, packs, store (8102)
                                      ├─ /images/   images/server.py  file des dessins (8103)
                                      └─ /llm/      moteur de texte
```

- `atelier.py` télécharge PocketBase (version fixée, empreinte vérifiée), lance les programmes, sert l'interface et relaie. Les journaux sont dans `donnees/journaux/`.
- `base/pb_migrations` crée les collections. **Pour ajouter un champ : une nouvelle migration**, jamais une modification de l'ancienne.
- `base/pb_hooks` : comptes et connexion par PIN.
- `conteur/interactif.py` construit la structure des histoires à choix ; le modèle n'écrit que les textes. `conteur/telmi.py` vérifie l'histoire et produit le format Telmi.

**Règle du projet :** rien n'est ajouté en cachette aux consignes d'image. Tout ce qui part au modèle est visible et modifiable dans l'appli.

## Travailler sur l'interface

```bash
python tests/faux_moteurs.py 8080        # terminal 1 : faux moteurs, sans carte graphique
python atelier.py --sans-navigateur      # terminal 2
cd appli && npm run dev                  # terminal 3 : http://localhost:8083
```

## Vérifier

```bash
python -m unittest discover tests -v     # essai complet, du premier compte au pack Telmi
python outils/controle_prive.py          # aucun e-mail, adresse de maison ou jeton dans le dépôt
```
