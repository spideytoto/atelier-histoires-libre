"""Histoires interactives : le code construit la structure (le graphe), le modèle écrit les textes.

Gabarit « Quête à choix » :
  intro → récit → étape 1 → récit → … → étape N → récit → aiguillage → fin belle | fin douce
Les scènes de « récit » (0 à 3 par chapitre, communes à tous les chemins) racontent l'aventure entre deux choix.
Chaque étape propose 2 choix (une bonne idée, une moins bonne) ; à partir de l'étape 2, un 3e choix
« utiliser l'objet trouvé avant » apparaît seulement si on l'a. Chaque bonne idée rapporte une étoile
(compteur caché) ; la bonne idée de l'étape k fait trouver l'objet k. La fin dépend des étoiles.
Ce que chaque étape a de particulier (bonne réponse, objet trouvé ou utilisé, jauge…) est noté dans « etapes » : on peut
ainsi ajouter ou retirer une étape sans que les autres changent de rôle.
Le résultat est un « plan » : liste de nœuds au format *.histoire.json (suite, choix, si, objets, aiguillage).
"""
from __future__ import annotations

import math
import random
import re

ETOILES = "etoiles"
ETAPES_MAX = 6
MOTS_JAUGE = re.compile(r"jauge|compteur|barre|points? de|niveau de", re.I)


def usage_objet(f: dict) -> str:
    """« jauge » (symbole d'inventaire, jamais dessiné ni personnage) ou « objet » (trouvé et utilisé).
    Champ « usage » de la fiche ; vide = proposé d'après le rôle (mêmes mots que l'app)."""
    u = (f.get("usage") or "").strip()
    if u in ("jauge", "objet"):
        return u
    return "jauge" if MOTS_JAUGE.search(f.get("role") or "") else "objet"


def seuil(n: int) -> int:
    return max(1, math.ceil(n * 0.6))


def recits(chapitre: int, n: int, m: int, vers: str) -> list[dict]:
    """m scènes de récit après le chapitre `chapitre` (0 = après l'intro), enchaînées jusqu'à `vers`."""
    sortie = []
    for j in range(1, m + 1):
        if chapitre == 0:
            but = "le voyage commence vers la première difficulté"
        elif chapitre < n:
            but = f"l'aventure continue après l'étape {chapitre} vers la difficulté suivante"
        else:
            but = "on approche du but de la quête, juste avant le dénouement"
        sortie.append({
            "id": f"p{chapitre}_{j}", "kind": "recit", "suite": f"p{chapitre}_{j + 1}" if j < m else vers,
            "role": f"Récit ({j}/{m}) : {but}. Fais avancer l'histoire (trajet, rencontre, dialogue, découverte, "
                    "émotion du héros), sans choix. Commun à tous les chemins : n'évoque pas un choix précis de l'enfant.",
        })
    return sortie


def etapes_defaut(n: int, objets: list[dict], m: int = 2, jauges: list[dict] | None = None) -> list[dict]:
    """Une nouvelle quête : liste indexée par chapitre (0 = départ, k = étape k). Objets et jauges par id de fiche."""
    n, m = max(2, min(ETAPES_MAX, n)), max(0, min(3, m))
    objs = objets[: min(3, n - 1)]
    sortie = [{"recits": m}]
    for k in range(1, n + 1):
        sortie.append({
            "recits": m, "bon": "a" if k % 2 else "b", "potion": k % 2 == 1,
            "trouve": objs[k - 1]["id"] if k - 1 < len(objs) else "",
            "utilise": objs[k - 2]["id"] if 2 <= k <= len(objs) + 1 else "",
            "jauge": jauges[(k - 1) % len(jauges)]["id"] if jauges else "",
        })
    return sortie


def etapes_du_plan(plan: list[dict]) -> list[dict]:
    """Les étapes d'un plan existant ; retrouvées d'après ses nœuds s'il date d'avant leur enregistrement."""
    if plan[0].get("etapes"):
        return plan[0]["etapes"]
    fiche = {o["id"]: o.get("fiche", "") for o in plan[0].get("inventaire") or []}
    n = sum(1 for x in plan if x.get("kind") == "situation")
    recits_de = lambda k: sum(1 for x in plan if re.fullmatch(rf"p{k}_\d+", x["id"]))  # noqa: E731
    sortie = [{"recits": recits_de(0)}]
    for k in range(1, n + 1):
        e = {"recits": recits_de(k), "bon": "a" if k % 2 else "b", "potion": k % 2 == 1, "trouve": "", "utilise": "", "jauge": ""}
        for x in plan:
            if not re.match(rf"[erd]{k}_", x["id"]):
                continue
            for o, op, _v in x.get("objets") or []:
                genre = {("o", "="): "trouve", ("o", "-="): "utilise", ("j", "+="): "jauge"}.get((o[0], op))
                if genre and re.fullmatch(r"[oj]\d+", o):
                    e[genre] = fiche.get(o, "")
        sortie.append(e)
    return sortie


def ajouter_etape(etapes: list[dict], apres: int) -> list[dict]:
    """Une étape de plus après l'étape `apres` (0 = au début). Les autres gardent leurs objets et leurs bonnes réponses."""
    voisine = etapes[max(1, apres)]
    neuve = {"recits": etapes[apres]["recits"], "bon": "b" if voisine["bon"] == "a" else "a", "potion": not voisine["potion"],
             "trouve": "", "utilise": "", "jauge": voisine["jauge"]}
    return etapes[: apres + 1] + [neuve] + etapes[apres + 1:]


def retirer_etape(etapes: list[dict], k: int) -> list[dict]:
    """Sans l'étape k. Un objet qu'on ne trouve plus ne peut plus être utilisé ensuite."""
    reste = etapes[:k] + etapes[k + 1:]
    trouves: set[str] = set()
    sortie = [reste[0]]
    for e in reste[1:]:
        sortie.append({**e, "utilise": e["utilise"] if e["utilise"] in trouves else ""})
        trouves.add(e["trouve"])
    return sortie


def renommer(ident: str, corresp: dict[int, int]) -> str | None:
    """Nouvel identifiant d'un nœud quand les étapes changent de numéro (e2_a → e3_a) ; None si son étape a disparu."""
    m = re.fullmatch(r"([erpd])(\d+)(.*)", ident)
    if not m:
        return ident
    k = corresp.get(int(m[2]))
    return None if k is None else f"{m[1]}{k}{m[3]}"


def chapitre(ident: str, n: int) -> int:
    """intro et p0_* → 0 ; e<k>…, r<k>…, p<k>_*, d<k>_* → k ; fins → n."""
    if ident == "intro":
        return 0
    if ident.startswith("fin"):
        return n
    return int(re.match(r"[a-z]+(\d+)", ident)[1])


def squelette_quete(n: int, objets: list[dict], m: int = 2, jauges: list[dict] | None = None, etapes: list[dict] | None = None) -> list[dict]:
    """n étapes ; m scènes de récit entre deux choix (0 à 3) ; objets = fiches objet trouvées [{id, nom, cle}] ;
    jauges = fiches « jauge » [{id, nom, cle, role}] : elles montent d'un cran à chaque bonne idée (une jauge par étape,
    à tour de rôle), s'affichent en barre dans l'inventaire et ne sont jamais des choses ou des personnages de la scène."""
    etapes = etapes or etapes_defaut(n, objets, m, jauges)
    n = len(etapes) - 1
    m = etapes[0]["recits"]
    fiche = {o["id"]: o for o in [*objets, *(jauges or [])]}
    noeuds: list[dict] = [{
        "id": "intro", "kind": "intro", "suite": "p0_1" if m else "e1",
        "role": "Début : présente le héros, le lieu et la quête (ce qu'il faut réussir). Termine en lançant l'aventure.",
    }]
    noeuds += recits(0, n, m, "e1")
    for k in range(1, n + 1):
        e = etapes[k]
        m = e["recits"]
        apres = f"e{k + 1}" if k < n else "final"
        suivant = f"p{k}_1" if m else apres
        bon, moins = ("a", "b") if e["bon"] == "a" else ("b", "a")
        trouve = fiche.get(e["trouve"])  # objet trouvé à cette étape
        utilisable = fiche.get(e["utilise"])  # objet trouvé avant
        choix = [{"scene": f"e{k}_a"}, {"scene": f"e{k}_b"}]
        if utilisable:
            choix.append({"scene": f"e{k}_o", "si": [[utilisable["cle"], ">=", 1]]})
        role = (f"Étape {k} sur {n} : une nouvelle difficulté sur le chemin de la quête. Décris la situation, puis "
                f"termine par une question qui annonce les choix. Choix A et B : l'un est une bonne idée (prudente, "
                f"gentille ou astucieuse), l'autre une idée moins bonne mais pas dangereuse")
        if utilisable:
            role += f" ; un 3e choix, seulement si on l'a, consiste à utiliser {utilisable['nom']}"
        noeuds.append({"id": f"e{k}", "kind": "situation", "choix": choix, "role": role + "."})
        for lettre in ("a", "b"):
            noeuds.append({"id": f"e{k}_{lettre}", "kind": "entree", "suite": f"r{k}_{lettre}",
                           "role": f"Libellé court du choix {lettre.upper()} de l'étape {k} "
                                   f"({'la bonne idée' if lettre == bon else 'l’idée moins bonne'}), 3 à 8 mots, à l'infinitif ou à l'impératif."})
        if utilisable:
            noeuds.append({"id": f"e{k}_o", "kind": "entree", "suite": f"r{k}_o",
                           "role": f"Libellé court du choix « utiliser {utilisable['nom']} » de l'étape {k}, 3 à 8 mots."})
        jauge = fiche.get(e["jauge"])
        gain = [[ETOILES, "+=", 1]] + ([[trouve["cle"], "=", 1]] if trouve else []) + ([[jauge["cle"], "+=", 1]] if jauge else [])
        noeuds.append({"id": f"r{k}_{bon}", "kind": "resultat", "suite": suivant, "objets": gain,
                       "role": f"Conséquence de la bonne idée de l'étape {k} : ça marche bien"
                               + (f", et le héros trouve {trouve['nom']} (dis-le clairement)" if trouve else "")
                               + (f". La jauge « {jauge['role'] or jauge['nom']} » monte d'un cran : montre-le par ce qui "
                                  "se passe dans l'histoire (ce n'est PAS un objet ni un personnage de plus)" if jauge else "") + "."})
        noeuds.append({"id": f"r{k}_{moins}", "kind": "resultat", "suite": suivant,
                       "role": f"Conséquence de l'idée moins bonne de l'étape {k} : ça ne marche qu'à moitié "
                               "(petit contretemps, rien de grave, qui change un peu ce qui arrive), puis l'aventure reprend sa route."})
        if utilisable:
            noeuds.append({"id": f"r{k}_o", "kind": "resultat", "suite": suivant,
                           "objets": [[ETOILES, "+=", 1], [utilisable["cle"], "-=", 1]],
                           "role": f"Conséquence de l'utilisation de {utilisable['nom']} à l'étape {k} : "
                                   "c'est la meilleure solution, tout s'arrange grâce à l'objet. Termine en reprenant la route."})
        noeuds += recits(k, n, m, apres)
    t = seuil(n)
    noeuds.append({"id": "final", "kind": "aiguillage", "aiguillage": True,
                   "choix": [{"scene": "fin_belle", "si": [[ETOILES, ">=", t]]},
                             {"scene": "fin_douce", "si": [[ETOILES, "<", t]]}],
                   "role": "(aiguillage silencieux)"})
    noeuds.append({"id": "fin_belle", "kind": "fin",
                   "role": "Fin heureuse : la quête est pleinement réussie grâce aux bons choix. Conclus en douceur."})
    noeuds.append({"id": "fin_douce", "kind": "fin",
                   "role": "Fin plus douce : la quête n'est qu'à moitié réussie, mais tout finit bien et le héros "
                           "apprend quelque chose. Conclus en douceur."})
    return noeuds


def inventaire(noeuds: list[dict], objets: list[dict], n: int, jauges: list[dict] | None = None) -> list[dict]:
    """Objets du format histoire.json : étoiles cachées + objets utilisés (compteur) + jauges (barre)."""
    utilises = {r[0] for x in noeuds for r in x.get("objets", [])}
    inv = [{"id": ETOILES, "nom": "Étoiles", "initial": 0, "max": n + 1, "affichage": 2}]
    for o in objets:
        if o["cle"] in utilises:
            inv.append({"id": o["cle"], "nom": o["nom"], "initial": 0, "max": 1, "affichage": 0, "fiche": o["id"]})
    for j in jauges or []:
        if j["cle"] in utilises:
            crans = sum(1 for x in noeuds for r in x.get("objets", []) if r[0] == j["cle"] and x["id"].endswith(("_a", "_b")))
            inv.append({"id": j["cle"], "nom": j["nom"], "initial": 0, "max": max(1, crans // 1), "affichage": 1, "fiche": j["id"]})
    return inv


def histoire(noeuds: list[dict], inv: list[dict]) -> dict:
    """Squelette au format *.histoire.json (sans textes) pour la vérification."""
    scenes = {}
    for x in noeuds:
        s = {k: x[k] for k in ("suite", "choix", "hasard", "objets", "aiguillage") if k in x}
        if not x.get("aiguillage"):
            s["texte"] = "…"
        scenes[x["id"]] = s
    return {"titre": "-", "uuid": "-", "annonce": "-", "depart": noeuds[0]["id"], "scenes": scenes, "objets": inv}


def simuler(story: dict, parties: int = 2000) -> dict[str, float]:
    """Joue au hasard : part de chaque fin (en %)."""
    objets = story.get("objets", [])
    index = {o["id"]: i for i, o in enumerate(objets)}
    tests = {"<": int.__lt__, "<=": int.__le__, "==": int.__eq__, ">": int.__gt__, ">=": int.__ge__, "!=": int.__ne__}
    fins: dict[str, int] = {}
    for _ in range(parties):
        inv = [o.get("initial", 0) for o in objets]
        nom = story["depart"]
        for _pas in range(500):
            s = story["scenes"][nom]
            for o, op, v in s.get("objets", []):
                i = index[o]
                inv[i] = max(0, min({"=": v, "+=": inv[i] + v, "-=": inv[i] - v}[op], objets[i].get("max", 1)))
            options = [c for c in (s.get("choix") or s.get("hasard") or [])
                       if all(tests[op](inv[index[o]], v) for o, op, v in c.get("si", []))]
            if "suite" in s:
                nom = s["suite"]
            elif options:
                if s.get("aiguillage"):
                    nom = options[0]["scene"]
                elif s.get("hasard"):
                    nom = random.choices(options, weights=[c.get("poids", 1) for c in options])[0]["scene"]
                else:
                    nom = random.choice(options)["scene"]
            else:
                fins[nom] = fins.get(nom, 0) + 1
                break
    return {k: round(100 * v / parties) for k, v in sorted(fins.items())}


# ── Défis en chemin : combat, apprivoiser, épreuve (même mécanique, habillage différent) ──
# Un défi se place à une étape : « affronter » y entre, « contourner » l'évite (sans récompense).
# Le défi se joue en tours (tirages au sort), puis l'histoire reprend toujours : victoire = étoile, objet, potion ;
# repli en douceur = contretemps (un cœur de moins au défi suivant). Les fins restent celles de la quête.
VOCAB = {
    "combat": {"heros": "Cœurs", "cible": "Cœurs ({a})", "action": "attaquer {a}", "entrer": "affronter {a}",
               "eviter": "contourner {a} (éviter le combat)",
               "rencontre": "{a} barre la route : le héros peut l'affronter ou le contourner",
               "debut": "le combat contre {a} commence (sans violence crue)",
               "reussi": "le coup du héros touche {a}, qui perd un cœur", "critique": "un coup magnifique : {a} perd deux cœurs",
               "rate": "le coup du héros rate", "riposte": "{a} contre-attaque", "touche": "le héros est touché et perd un cœur (jamais de blessure grave)",
               "esquive": "le héros esquive", "gagne": "le héros a vaincu {a} (sans le tuer : {a} s'enfuit, se rend ou devient gentil)",
               "echec": "le héros n'a plus de forces : il se replie sain et sauf, un peu fatigué, et repart sur sa route"},
    "apprivoiser": {"heros": "Patience", "cible": "Confiance ({a})", "action": "s'approcher doucement de {a}",
                    "entrer": "essayer d'apprivoiser {a}", "eviter": "laisser {a} tranquille et passer son chemin",
                    "rencontre": "le héros rencontre {a}, méfiant : il peut essayer de l'apprivoiser ou passer son chemin",
                    "debut": "le héros commence à gagner la confiance de {a}, pas à pas",
                    "reussi": "{a} se laisse approcher : sa confiance monte d'un cran", "critique": "{a} est conquis : sa confiance monte de deux crans",
                    "rate": "{a} hésite, rien ne change", "riposte": "{a} s'effraie ou grogne", "touche": "le héros perd un peu de patience",
                    "esquive": "le héros garde son calme", "gagne": "{a} fait confiance au héros et devient son ami",
                    "echec": "le héros n'a plus de patience : il laisse {a} tranquille pour aujourd'hui et repart sur sa route"},
    "epreuve": {"heros": "Énergie", "cible": "Réussite ({a})", "action": "tenter l'épreuve", "entrer": "tenter l'épreuve ({a})",
                "eviter": "faire le grand détour", "rencontre": "une épreuve se présente ({a}) : le héros peut la tenter ou faire un détour",
                "debut": "l'épreuve ({a}) commence : dis clairement ce qu'il faut réussir",
                "reussi": "un essai réussi : l'épreuve avance d'un cran", "critique": "un essai brillant : l'épreuve avance de deux crans",
                "rate": "l'essai échoue, sans gravité", "riposte": "l'épreuve se complique", "touche": "le héros perd un peu d'énergie",
                "esquive": "le héros tient bon", "gagne": "le héros réussit l'épreuve",
                "echec": "le héros n'a plus d'énergie : il renonce pour cette fois, apprend quelque chose et repart sur sa route"},
}
DIFFICULTE = {"facile": (4, 2), "normal": (3, 3), "difficile": (2, 4)}  # (poids « réussi », poids « touché »)
COURT = "Texte court, relu à chaque tour : valable quel que soit le tour, sans compter les tours."


def lire_defis(brut) -> dict[int, dict]:
    """Champ hist_histoires.defi : liste [{etape, type, adversaire, coeurs, objectif, difficulte}] ;
    l'ancien format (un seul défi final, dict) devient un défi à la dernière étape (etape = 0 → dernière)."""
    if isinstance(brut, dict):
        brut = [{**brut, "etape": brut.get("etape") or 0}]
    sortie = {}
    for d in brut or []:
        if isinstance(d, dict) and d.get("type") in VOCAB:
            sortie[int(d.get("etape") or 0)] = d
    return sortie


def noeuds_defi(k: int, d: dict, heros: str, suivant: str, trouve: dict | None, utilisable: dict | None,
                jauge: dict | None, cible: str, cle_heros: str, potion: bool) -> list[dict]:
    """Les nœuds du défi de l'étape k (ids d{k}_…), sortie vers `suivant` quelle que soit l'issue."""
    t = d["type"]
    adv = d.get("adversaire") or {"combat": "l'adversaire", "apprivoiser": "la créature", "epreuve": "l'épreuve"}[t]
    V = {c: v.format(a=adv) for c, v in VOCAB[t].items()}
    H = max(2, min(6, int(d.get("coeurs") or 4)))
    N = max(2, min(6, int(d.get("objectif") or 4)))
    reussi_p, touche_p = DIFFICULTE.get(d.get("difficulte") or "normal", DIFFICULTE["normal"])
    descend = t == "combat"
    pas = (lambda q: [[cible, "-=", q]]) if descend else (lambda q: [[cible, "+=", q]])
    gagne = [[cible, "==", 0]] if descend else [[cible, ">=", N]]
    pas_gagne = [[cible, ">", 0]] if descend else [[cible, "<", N]]
    depart = [[cible, "=", N if descend else 0]]
    D = f"d{k}_"
    choix_tour = [{"scene": D + "e_action"}, {"scene": D + "e_potion", "si": [["potions", ">=", 1]]}]
    if utilisable:
        choix_tour.append({"scene": D + "e_objet", "si": [[utilisable["cle"], ">=", 1]]})
    gain = [[ETOILES, "+=", 1]] + ([[trouve["cle"], "=", 1]] if trouve else []) + ([[jauge["cle"], "+=", 1]] if jauge else []) \
        + ([["potions", "+=", 1]] if potion else [])
    x = [
        {"id": D + "init", "kind": "aiguillage", "aiguillage": True, "role": "(aiguillage silencieux)",
         "choix": [{"scene": D + "prep2", "si": [["malus", ">=", 2]]}, {"scene": D + "prep1", "si": [["malus", "==", 1]]},
                   {"scene": D + "prep0", "si": [["malus", "==", 0]]}]},
    ]
    for mal, txt in ((0, "en pleine forme"), (1, "un peu gêné par un contretemps de la route (un cœur de moins)"),
                     (2, "gêné par les contretemps de la route (deux cœurs de moins)")):
        x.append({"id": f"{D}prep{mal}", "kind": "preparation", "suite": D + "tour",
                  "objets": [[cle_heros, "=", max(1, H - mal)], ["malus", "=", 0]] + depart,
                  "role": f"Défi de l'étape {k} : {V['debut']}. Le héros s'y lance {txt}."})
    x += [
        {"id": D + "tour", "kind": "tour", "choix": choix_tour, "role": f"Le défi de l'étape {k} continue : que faire ? Annonce les choix possibles. {COURT}"},
        {"id": D + "e_action", "kind": "entree", "hasard": [{"scene": D + "reussi", "poids": reussi_p}, {"scene": D + "rate", "poids": 2},
                                                           {"scene": D + "critique", "poids": 1}],
         "role": f"Libellé court du choix : {V['action']}, 2 à 6 mots."},
        {"id": D + "e_potion", "kind": "entree", "suite": D + "potion", "role": "Libellé court du choix « boire une potion », 2 à 6 mots."},
    ]
    if utilisable:
        x.append({"id": D + "e_objet", "kind": "entree", "suite": D + "objet",
                  "role": f"Libellé court du choix « utiliser {utilisable['nom']} », 2 à 6 mots."})
    x += [
        {"id": D + "reussi", "kind": "tirage", "suite": D + "verif", "objets": pas(1), "role": f"Réussi : {V['reussi']}. {COURT}"},
        {"id": D + "critique", "kind": "tirage", "suite": D + "verif", "objets": pas(2), "role": f"Coup de chance : {V['critique']}. {COURT}"},
        {"id": D + "rate", "kind": "tirage", "suite": D + "verif", "role": f"Raté : {V['rate']}. {COURT}"},
        {"id": D + "potion", "kind": "tirage", "suite": D + "riposte", "objets": [["potions", "-=", 1], [cle_heros, "+=", 2]],
         "role": f"Le héros boit une potion et retrouve deux cœurs. {COURT}"},
    ]
    if utilisable:
        x.append({"id": D + "objet", "kind": "tirage", "suite": D + "verif", "objets": [[utilisable["cle"], "-=", 1]] + pas(2),
                  "role": f"Le héros utilise {utilisable['nom']} : ça marche très bien (deux crans). {COURT}"})
    x += [
        {"id": D + "verif", "kind": "aiguillage", "aiguillage": True, "role": "(aiguillage silencieux)",
         "choix": [{"scene": D + "gagne", "si": gagne}, {"scene": D + "riposte", "si": pas_gagne}]},
        {"id": D + "riposte", "kind": "tirage", "hasard": [{"scene": D + "touche", "poids": touche_p}, {"scene": D + "esquive", "poids": 2}],
         "role": f"{V['riposte']}. {COURT}"},
        {"id": D + "touche", "kind": "tirage", "suite": D + "verif_heros", "objets": [[cle_heros, "-=", 1]], "role": f"{V['touche']}. {COURT}"},
        {"id": D + "esquive", "kind": "tirage", "suite": D + "verif_heros", "role": f"{V['esquive']}. {COURT}"},
        {"id": D + "verif_heros", "kind": "aiguillage", "aiguillage": True, "role": "(aiguillage silencieux)",
         "choix": [{"scene": D + "repli", "si": [[cle_heros, "==", 0]]}, {"scene": D + "tour", "si": [[cle_heros, ">", 0]]}]},
        {"id": D + "gagne", "kind": "resultat", "suite": suivant, "objets": gain,
         "role": f"Victoire : {V['gagne']}"
                 + (f" ; le héros trouve {trouve['nom']} (dis-le clairement)" if trouve else "")
                 + (" ; il gagne aussi une potion (dis-le)" if potion else "")
                 + (f" ; la jauge « {jauge['role'] or jauge['nom']} » monte d'un cran, montre-le par ce qui se passe" if jauge else "")
                 + ". Termine en reprenant la route de la quête."},
        {"id": D + "repli", "kind": "resultat", "suite": suivant, "objets": [["malus", "+=", 1]],
         "role": f"Repli en douceur : {V['echec']}. Ce contretemps comptera au prochain défi. Rien de grave, l'aventure continue."},
    ]
    return x


def appliquer_defis(noeuds: list[dict], n: int, objets: list[dict], jauges: list[dict], defis: dict[int, dict],
                    heros: str | None, etapes: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """Remplace les étapes choisies (squelette_quete) par un défi en chemin. Retourne (nœuds, objets en plus)."""
    if 0 in defis:  # ancien « défi final » : dernière étape
        defis = {**{k: v for k, v in defis.items() if k}, n: defis[0]}
    defis = {k: v for k, v in defis.items() if 1 <= k <= n}
    if not defis:
        return noeuds, []
    etapes = etapes or etapes_defaut(n, objets, 2, jauges)
    fiche = {o["id"]: o for o in [*objets, *jauges]}
    objs = {e["trouve"] for e in etapes[1:]} & set(fiche)
    types = {d["type"] for d in defis.values()}
    nom_heros = (VOCAB[types.pop()]["heros"] if len(types) == 1 else "Forces") + (f" ({heros})" if heros else "")
    H = max(max(2, min(6, int(d.get("coeurs") or 4))) for d in defis.values())
    visibles = len(objs) + len(jauges) + 2 + len(defis)  # objets, jauges, héros, potions, adversaires
    extra = [{"id": "heros", "nom": nom_heros, "initial": 0, "max": H, "affichage": 1},
             {"id": "potions", "nom": "Potions", "initial": 0, "max": 3, "affichage": 0},
             {"id": "malus", "nom": "Contretemps", "initial": 0, "max": 2, "affichage": 2}]
    par_id = {x["id"]: x for x in noeuds}
    for k, d in sorted(defis.items()):
        t = d["type"]
        adv = d.get("adversaire") or {"combat": "l'adversaire", "apprivoiser": "la créature", "epreuve": "l'épreuve"}[t]
        V = {c: v.format(a=adv) for c, v in VOCAB[t].items()}
        N = max(2, min(6, int(d.get("objectif") or 4)))
        cible = f"c{k}" if visibles <= 8 else "cible"
        if cible == "cible" and not any(o["id"] == "cible" for o in extra):
            extra.append({"id": "cible", "nom": "Défi en cours", "initial": 0, "max": 6, "affichage": 1})
        elif cible != "cible":
            extra.append({"id": cible, "nom": VOCAB[t]["cible"].format(a=d.get("adversaire") or {"combat": "adversaire", "apprivoiser": "créature", "epreuve": "épreuve"}[t]), "initial": 0, "max": N, "affichage": 1})
        suivant = par_id[f"r{k}_a"]["suite"]
        trouve, utilisable, jauge = (fiche.get(etapes[k][x]) for x in ("trouve", "utilise", "jauge"))
        # L'étape : 2 choix, entrer dans le défi ou l'éviter (sans étoile ni récompense)
        retirer = {f"e{k}_a", f"e{k}_b", f"e{k}_o", f"r{k}_a", f"r{k}_b", f"r{k}_o"}
        pos = next(i for i, x in enumerate(noeuds) if x["id"] == f"e{k}")
        e = noeuds[pos]
        e["choix"] = [{"scene": f"e{k}_a"}, {"scene": f"e{k}_b"}]
        e["role"] = (f"Étape {k} sur {n} : {V['rencontre']}. Décris la situation, puis termine par une question qui annonce "
                     "les deux choix (affronter ou éviter).")
        e["defi"] = t
        nouveaux = [
            {"id": f"e{k}_a", "kind": "entree", "suite": f"d{k}_init", "role": f"Libellé court du choix : {V['entrer']}, 3 à 8 mots."},
            {"id": f"e{k}_b", "kind": "entree", "suite": f"r{k}_b", "role": f"Libellé court du choix : {V['eviter']}, 3 à 8 mots."},
            {"id": f"r{k}_b", "kind": "resultat", "suite": suivant,
             "role": f"Le héros a choisi d'éviter : {V['eviter']}. Rien de grave, mais pas de récompense ; l'aventure reprend sa route."},
        ] + noeuds_defi(k, d, heros or "", suivant, trouve, utilisable, jauge, cible, "heros", potion=True)
        noeuds = [x for x in noeuds[:pos + 1] if x["id"] not in retirer] + nouveaux + [x for x in noeuds[pos + 1:] if x["id"] not in retirer]
    # Étapes sans défi : elles préparent les défis. Une bonne idée sur deux = une potion ;
    # idée moins bonne = un contretemps (un cœur de moins au prochain défi, deux au plus).
    for x in noeuds:
        m_ = re.fullmatch(r"r(\d+)_([abo])", x["id"])
        if not m_ or int(m_.group(1)) in defis:
            continue
        k = int(m_.group(1))
        if any(r[0] == ETOILES for r in x.get("objets", [])):
            if etapes[k]["potion"]:
                x["objets"] = x.get("objets", []) + [["potions", "+=", 1]]
                x["role"] += " Le héros gagne aussi une potion (dis-le)."
        else:
            x["objets"] = x.get("objets", []) + [["malus", "+=", 1]]
            x["role"] += " Ce contretemps laisse une trace (fatigue, égratignure…) qui comptera au prochain défi."
    return elaguer(noeuds, extra_inv(noeuds, objets, n, jauges, extra)), extra


def extra_inv(noeuds, objets, n, jauges, extra):
    return inventaire(noeuds, objets, n, jauges) + extra


def elaguer(noeuds: list[dict], inv: list[dict]) -> list[dict]:
    """Retire les nœuds jamais atteints (ex. « boire une potion » au premier défi s'il n'y a eu aucune potion avant),
    et les options qui y mènent, jusqu'à ce que le parcours soit valide."""
    from telmi import check_paths
    for _ in range(10):
        problemes, _fins = check_paths(histoire(noeuds, inv))
        morts = {p.split(" : ")[0] for p in problemes if p.endswith("jamais atteinte")}
        if not morts:
            return noeuds
        noeuds = [x for x in noeuds if x["id"] not in morts]
        for x in noeuds:
            for cle in ("choix", "hasard"):
                if cle in x:
                    x[cle] = [c for c in x[cle] if c["scene"] not in morts]
    return noeuds
