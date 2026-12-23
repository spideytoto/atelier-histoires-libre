"""Format des packs Telmi : vérification et graphe (nodes.json).

L'histoire arrive en dict (format *.histoire.json), les images et les voix sont fournies par le conteur.
"""
from __future__ import annotations

COMPARATORS = {"<": 0, "<=": 1, "==": 2, ">": 3, ">=": 4, "!=": 5}
OPERATORS = {"+=": 0, "-=": 1, "=": 2}


def options_of(scene: dict) -> list[dict]:
    """Options de sortie d'une scène : menu (choix) ou tirage (hasard)."""
    return scene.get("choix") or scene.get("hasard") or []


def menu_entries(story: dict) -> set[str]:
    """Scènes affichées comme entrées d'un menu : celles des « choix » d'une scène qui n'est pas un aiguillage."""
    return {c["scene"] for s in story["scenes"].values() if not s.get("aiguillage") for c in s.get("choix", [])}


def check_story(story: dict) -> dict:
    """Lit l'histoire et vérifie sa structure. Lève ValueError avec tous les problèmes."""
    problems = []
    for key in ("titre", "uuid", "annonce", "depart", "scenes"):
        if not story.get(key):
            problems.append(f"champ « {key} » manquant")
    if problems:
        raise ValueError("\n".join(problems))
    scenes = story["scenes"]
    objects = {o["id"]: o for o in story.get("objets", [])}
    entries = menu_entries(story)
    if story["depart"] not in scenes:
        problems.append("la scène de départ n'existe pas")
    elif story["depart"] in entries:
        problems.append("la scène de départ ne peut pas être une entrée de menu")
    for name, scene in scenes.items():
        silent = scene.get("aiguillage")
        if not scene.get("texte") and not silent:
            problems.append(f"{name} : texte manquant")
        if silent and (scene.get("texte") or scene.get("prompt")):
            problems.append(f"{name} : un aiguillage n'a ni texte ni image")
        exits = [k for k in ("suite", "choix", "hasard") if k in scene]
        if len(exits) > 1:
            problems.append(f"{name} : une seule sortie parmi suite / choix / hasard")
        if silent and exits != ["choix"]:
            problems.append(f"{name} : un aiguillage a des « choix » avec conditions")
        targets = [c["scene"] for c in options_of(scene)]
        if "suite" in scene:
            targets.append(scene["suite"])
        problems += [f"{name} : scène inconnue « {t} »" for t in targets if t not in scenes]
        for target in [scene["suite"]] if "suite" in scene else []:
            if target in entries:
                problems.append(f"{name} : « suite » pointe vers une entrée de menu")
        for option in scene.get("hasard", []):
            if option["scene"] in entries:
                problems.append(f"{name} : un tirage au sort pointe vers une entrée de menu « {option['scene']} »")
            if not isinstance(option.get("poids", 1), int) or option.get("poids", 1) < 1:
                problems.append(f"{name} : poids invalide pour {option['scene']}")
        if name in entries:
            if scene.get("objets"):
                problems.append(f"{name} : pas d'« objets » sur une entrée de menu (appliqués dès l'affichage du menu), les mettre sur la scène suivante")
            if not ("suite" in scene or "hasard" in scene):
                problems.append(f"{name} : une entrée de menu doit avoir une « suite » ou un « hasard »")
        rules = [(r, OPERATORS) for r in scene.get("objets", [])]
        rules += [(r, COMPARATORS) for c in options_of(scene) for r in c.get("si", [])]
        for rule, table in rules:
            if len(rule) != 3 or rule[0] not in objects or rule[1] not in table or not isinstance(rule[2], int):
                problems.append(f"{name} : règle invalide {rule}")
    if sum(1 for o in objects.values() if o.get("affichage", 0) < 2) > 8:
        problems.append("plus de 8 objets visibles : le lecteur n'en affiche que 8 (mettre « affichage »: 2 pour les cacher)")
    if problems:
        raise ValueError("\n".join(problems))
    return story


def check_paths(story: dict) -> tuple[list[str], int]:
    """Parcourt tous les états (scène + inventaire). Retourne (problèmes, nombre de fins atteignables)."""
    scenes = story["scenes"]
    objects = story.get("objets", [])
    index = {o["id"]: i for i, o in enumerate(objects)}
    tests = {"<": int.__lt__, "<=": int.__le__, "==": int.__eq__, ">": int.__gt__, ">=": int.__ge__, "!=": int.__ne__}

    def enter(name: str, inv: tuple) -> tuple:
        values = list(inv)
        for obj, op, number in scenes[name].get("objets", []):
            i = index[obj]
            new = {"=": number, "+=": values[i] + number, "-=": values[i] - number}[op]
            values[i] = max(0, min(new, objects[i].get("max", 1)))
        return name, tuple(values)

    start = enter(story["depart"], tuple(o.get("initial", 0) for o in objects))
    graph: dict = {}
    todo = [start]
    problems: set[str] = set()
    while todo:
        state = todo.pop()
        if state in graph:
            continue
        name, inv = state
        scene = scenes[name]
        following = []
        if "suite" in scene:
            following = [enter(scene["suite"], inv)]
        elif options_of(scene):
            following = [enter(c["scene"], inv) for c in options_of(scene)
                         if all(tests[op](inv[index[o]], n) for o, op, n in c.get("si", []))]
            if not following:
                problems.add(f"{name} : aucune option possible avec l'inventaire {inv}")
        graph[state] = following
        todo += following
    endings = {s for s in graph if not ({"suite", "choix", "hasard"} & scenes[s[0]].keys())}
    can_finish = set(endings)
    changed = True
    while changed:
        changed = False
        for state, following in graph.items():
            if state not in can_finish and any(f in can_finish for f in following):
                can_finish.add(state)
                changed = True
    problems |= {f"{s[0]} : aucune fin accessible (boucle sans sortie) avec {s[1]}" for s in graph if s not in can_finish}
    reached = {s[0] for s in graph}
    problems |= {f"{n} : scène jamais atteinte" for n in scenes if n not in reached}
    return sorted(problems), len({s[0] for s in endings})


def build_nodes(story: dict) -> tuple[dict, dict, dict]:
    """Retourne (nodes.json, notes.json, correspondance scène -> clé Telmi)."""
    scenes = story["scenes"]
    keys = {name: f"s{i}" for i, name in enumerate(scenes)}
    objects = story.get("objets", [])
    index = {o["id"]: i for i, o in enumerate(objects)}
    entries = menu_entries(story)
    # Image d'une scène : « image_ok » posé par le conteur (fichier présent ou aplat prévu)
    refs = {n: s.get("image_ok", "") for n, s in scenes.items()}
    actions: dict = {"start": [{"stage": keys[story["depart"]]}]}
    stages: dict = {}

    def option(choice: dict) -> dict:
        built = {"stage": keys[choice["scene"]]}
        if choice.get("si"):
            built["conditions"] = [{"comparator": COMPARATORS[op], "item": index[o], "number": n}
                                   for o, op, n in choice["si"]]
        return built

    for name, scene in scenes.items():
        key = keys[name]
        target = None
        if "suite" in scene:
            actions[f"a_{key}"] = [{"stage": keys[scene["suite"]]}]
            target = {"action": f"a_{key}", "index": 0}
        elif "choix" in scene:
            actions[f"a_{key}"] = [option(c) for c in scene["choix"]]
            target = {"action": f"a_{key}", "index": 0}
        elif "hasard" in scene:
            actions[f"a_{key}"] = [option(c) for c in scene["hasard"] for _ in range(c.get("poids", 1))]
            target = {"action": f"a_{key}", "index": -1}
        silent = scene.get("aiguillage")
        stage = {"image": f"{key}.png" if refs[name] or (scene.get("image") and not silent) else None,
                 "audio": None if silent else f"{key}.mp3",
                 "ok": target, "home": None,
                 "control": {"ok": True, "home": True, "autoplay": name not in entries}}
        if name == story["depart"] and objects:
            stage["inventoryReset"] = True
        if scene.get("objets"):
            stage["items"] = [{"type": OPERATORS[op], "item": index[o], "number": n} for o, op, n in scene["objets"]]
        stages[key] = stage
    nodes: dict = {"startAction": {"action": "start", "index": 0}, "stages": stages, "actions": actions}
    if objects:
        nodes["inventory"] = [{"name": o["nom"], "initialNumber": o.get("initial", 0), "maxNumber": o.get("max", 1),
                               "display": o.get("affichage", 0), "image": f"i{i}.png"} for i, o in enumerate(objects)]
    notes = {keys[n]: {"title": n, "notes": s.get("texte", "(aiguillage)")} for n, s in scenes.items()}
    return nodes, notes, keys
