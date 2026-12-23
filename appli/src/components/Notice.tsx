import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { HelpCircle, X } from "lucide-react";
import { INSTALLATION } from "../installation";
import { cn } from "../lib/utils";

const SECTIONS: { titre: string; texte: string[] }[] = [
  {
    titre: "À quoi sert l'atelier",
    texte: [
      "Créer des histoires illustrées pour la conteuse Telmi : une histoire simple, ou une histoire interactive « dont vous êtes le héros » avec inventaire, plusieurs fins et, au choix, des défis en chemin (combat, apprivoiser ou épreuve).",
      "Le texte, les images et les voix sont faits par des modèles installés sur ton ordinateur. Tes histoires ne partent pas sur Internet, sauf si tu choisis de les publier sur un store.","Un modèle peut se tromper ou écrire quelque chose qui ne convient pas. Relis toujours l'histoire et regarde les images avant de la donner à un enfant.",
    ],
  },
  {
    titre: "Pour commencer : les moteurs",
    texte: [
      "Un administrateur ouvre « Moteurs » (icône puce, en haut), choisit un modèle pour le texte et un pour les images, et les télécharge une seule fois. Compte 5 à 20 Go par modèle : le premier soir, laisse l'ordinateur allumé. Un téléchargement interrompu reprend où il en était.",
      "« Conseillé ici » tient compte de la mémoire et de la carte graphique. C'est un point de départ : fais un essai, et prends le modèle en dessous si c'est trop lent.",
      "Le texte et les images passent chacun leur tour, pour ne pas saturer la carte graphique. Un dessin demandé pendant l'écriture attend donc un peu. Après 10 minutes sans travail, le moteur s'arrête et rend la mémoire à l'ordinateur.",
      "Sans carte graphique adaptée, le texte marche quand même et tu importes tes propres images.",
    ],
  },
  {
    titre: "1. Choisir ou créer un univers",
    texte: [
      "Un univers regroupe un héros, un public (âge), un style d'image et ses personnages, lieux et objets.",
      "Les univers sont partagés entre tous les comptes de cet Atelier : une modification (fiche, image) se voit chez tout le monde.",
      "« Ajouter un univers » : ajoute à ta liste un univers d'un autre compte, ajoute l'univers d'exemple, ou en crée un nouveau.",
      "L'œil barré retire un univers de ta liste sans le supprimer pour les autres. La corbeille (seulement pour celui qui l'a créé) le supprime pour tout le monde.",
    ],
  },
  {
    titre: "2. Personnages, lieux et objets",
    texte: [
      "Ouvre un univers, puis l'onglet Personnages, Lieux ou Objets. Les objets serviront à l'inventaire des histoires interactives. Pour chaque objet, « Dans les histoires » dit s'il est un « Objet trouvé » (visible, se trouve et s'utilise) ou une « Jauge / symbole » (barre d'inventaire qui monte à chaque bonne idée, jamais dessinée ni traitée comme une créature) ; c'est proposé d'après le rôle, à confirmer. Touche une carte pour la voir en grand ou la modifier.",
      "Une fiche précise (cheveux, yeux, peau, tenue, détail distinctif) donne le même visage d'une image à l'autre. « Belle » ou « mystérieuse » ne suffisent pas.",
      "« Description pour l'image (anglais) » est ce qu'on envoie au modèle d'image. Si elle est vide, elle est traduite automatiquement depuis la fiche française.",
      "« Générer le portrait » (ou « la vue du lieu ») met la demande dans la file d'images. Les dessins se font un par un ; si le texte est en train de s'écrire, la demande attend. Sans modèle d'images, utilise « Charger une image ».",
      "Tu peux fermer l'appli pendant le dessin : l'image est récupérée à la prochaine ouverture de la fiche (un ⏳ marque les cartes en attente).",
      "Une fiche se modifie directement là où on la lit : change un champ, puis « Enregistrer » (en bas). Quitter avec des changements non enregistrés demande confirmation ; « Générer » enregistre d'abord la fiche.",
      "Bouton « Dupliquer » (deux feuilles) d'une fiche : crée une copie, image comprise, et l'ouvre. Change seulement ce qui diffère (tenue, saison, couleur…) ; la description anglaise sera refaite d'après la nouvelle fiche, et l'image copiée sert de modèle.",
      "Rien n'est caché : dans la fiche, écris la consigne en français (« Consigne pour l'image », « Partir du défaut » pour un point de départ), puis « Traduire la consigne » remplit en dessous « Consigne envoyée (anglais) », qui montre et laisse modifier tout le texte envoyé (vide = consigne par défaut ; « Partir du défaut » la recopie pour l'ajuster). Cadrages par défaut : personnage = corps entier visible, isolé sur fond uni gris clair, éclairage de studio, sans sol ni décor (aucune pose imposée : la pose vient de ta fiche). Le style s'insère avant la phrase du fond. Pour les personnages et les objets, c'est « Style des fiches » de l'univers s'il est rempli (mets-y seulement le rendu, ex. « film d'animation 3D », sans lumière ni matières, sinon elles ramènent un décor) ; sinon le style d'image complet ; lieu = vue d'ensemble sans personne ; objet = icône d'inventaire centrée sur fond sarcelle plein (dégradé vers les coins, sans disque ni cadre). S'y ajoutent la description anglaise de la fiche et le style de l'univers.",
      "« Garder la ressemblance » utilise l'image actuelle comme modèle, pour garder le même visage. On peut aussi choisir une image à la main (« Charger une image » dans la fiche).",
      "« Traduire la fiche » demande au modèle de texte la description anglaise. Le premier appel peut être long, le temps de charger le modèle.",
    ],
  },
  {
    titre: "3. Histoires",
    texte: [
      "Onglet Histoires → « Nouvelle histoire ». Écris l'idée, choisis l'âge, le nombre de scènes et touche les personnages, lieux et objets qui jouent, puis « Proposer un plan ».",
      "Relis le plan : change les titres et résumés, déplace ou retire des scènes. « Écrire les scènes » lance le conteur (de quelques secondes à plusieurs minutes par scène, selon ton ordinateur). Tu peux fermer l'appli pendant ce temps.",
      "Chaque scène se corrige à la main (« Enregistrer la scène ») ou se réécrit avec une consigne (« plus drôle », « plus court »…).",
      "« Illustrer » dessine l'image de la scène. Jusqu'à 4 fiches illustrées partent en image (image 1 à 4) pour garder la ressemblance : par défaut les personnages, puis les objets, puis le lieu ; « En image » sous la scène permet de choisir lesquelles et dans quel ordre (n'importe quelle fiche de l'histoire). Les autres ne passent que par la description anglaise. « Consigne envoyée au dessin » montre le texte exact, rien n'est ajouté par la file. Le conteur écrit la description de l'image avec les NOMS des fiches, sans décrire leur apparence : au moment de dessiner, une fiche envoyée en image devient « Nom (image N) » (l'en-tête dit « image 1 = Nom (character / place / object) »), une fiche sans image devient sa description courte en anglais. La consigne se modifie directement (scène, couverture, écran titre) : « Enregistrer ma consigne » l'envoie telle quelle au dessin, « Revenir à la consigne automatique » efface ta version. Plus il y a d'images, plus le dessin est long. Dessine aussi la couverture (carrée, 512×512) et l'écran titre (4:3, la première case affichée dans Telmi ; sans lui, la couverture est posée sur un fond flou), avec le même choix « En image » (jusqu'à 4 fiches) et sa consigne visible.",
      "Au-dessus de « Fabriquer le pack Telmi » : la voix du conteur et la vitesse de lecture de l'histoire, avec un essai (d'autres voix sur rhasspy.github.io/piper-samples, « Autre » pour un nom de modèle libre). « Fabriquer le pack Telmi » ajoute les voix et assemble le zip. « Télécharger le pack », puis glisse-le dans Telmi Sync. Sans Telmi Sync : « Zip pour la carte SD » (tous navigateurs) donne un zip à extraire à la racine de la carte (dossier Stories et nom compris) ; « Copier sur la carte SD » (Chrome, Edge, Chromium sur ordinateur seulement) écrit directement sur la carte choisie et remplace l'ancienne version. Après une modification, refais le pack.",
      "Interactive (quête à choix) : choisis le nombre d'étapes (2 à 6) et coche des objets. À chaque étape, l'enfant a 2 choix (une bonne idée, une moins bonne) ; un objet trouvé en chemin ouvre un 3e choix plus loin. Deux fins selon les bonnes idées. « Scènes de récit entre les choix » (0 à 3, 2 par défaut) ajoute des scènes communes à tous les chemins, qui racontent l'aventure entre deux choix ; le conteur prépare d'abord un « arc » en chapitres, affiché en haut du plan. Le plan montre l'arbre, vérifié (pas d'impasse) avec le taux de belle fin en jouant au hasard.",
      "Défis en chemin (interactive) : sous « Défis en chemin », choisis pour chaque étape « Aucun », « Combat », « Apprivoiser » ou « Épreuve » (la même mécanique habillée autrement). À cette étape, l'enfant choisit d'affronter le défi ou de l'éviter (pas de récompense, l'histoire continue). Le défi se joue en tours avec deux barres dans l'inventaire (forces du héros contre cœurs de l'adversaire, ou confiance / réussite à gagner) : l'enfant agit, boit une potion ou utilise l'objet trouvé avant, puis un tirage au sort décide (réussi, raté, coup de chance), et l'adversaire ou l'épreuve répond. Quelle que soit l'issue, la quête reprend sa route : une victoire rapporte une bonne idée, l'objet de l'étape et une potion ; un repli en douceur laisse un contretemps (un cœur de moins au défi suivant). Les étapes sans défi préparent les défis : une bonne idée sur deux donne une potion, une idée moins bonne laisse un contretemps (deux au plus). Un choix impossible (boire une potion quand aucune n'a pu être trouvée avant) est retiré du plan. Les fins restent celles de la quête. Pour chaque défi : l'adversaire parmi les personnages cochés (le premier autre personnage coché est le héros), les cœurs de chaque côté (2 à 6) et la difficulté (le poids des tirages, visible dans le plan : 🎲). Les scènes du défi sont courtes car relues à chaque tour. Les barres restent visibles dans l'inventaire de la Telmi en dehors des défis.",
      "Dans une histoire interactive, les « Choix » sont de courts libellés lus par la console : corrige-les directement. Les icônes des objets viennent de leurs fiches.",
    ],
  },
  {
    titre: "Changer le plan sans tout refaire",
    texte: [
      "Le cadenas d'une étape la garde telle quelle. « Refaire les étapes non verrouillées » demande d'autres idées au conteur pour le reste, en tenant compte de ce qui est gardé. La baguette d'une étape refait seulement celle-là.",
      "Histoire simple : « Ajouter une étape ici » en insère une où tu veux (écris-la, ou laisse-la vide et touche la baguette), les flèches la déplacent, la corbeille la retire. Le texte, l'image et la voix d'une scène suivent son étape.",
      "Histoire interactive : le plan est rangé en « Début », « Étape 1 », « Étape 2 »… et « Fins », chacun avec son cadenas. Tu peux ajouter ou retirer une étape entière, avec ses choix et leurs suites : les chemins et les défis sont recalculés, sans impasse (2 étapes au moins, 6 au plus). Un objet qu'on ne peut plus trouver n'est plus proposé ensuite.",
      "Une étape refaite ou retirée perd sa scène écrite : l'Atelier te prévient avant. Après un changement, touche « Écrire les manquantes », puis relis la scène qui suit, pour l'enchaînement. « Proposer un autre plan », lui, remplace tout, même les étapes verrouillées.",
    ],
  },
  {
    titre: "Les dialogues",
    texte: [
      "Coche « Avec des dialogues » avant d'écrire les scènes : le conteur raconte et les personnages choisis pour l'histoire parlent. Pour une scène déjà écrite, « Réécrire » la refait en dialogues, et « Découper en répliques » garde son texte et te laisse le partager.",
      "Chaque réplique se corrige, se déplace, s'ajoute ou se retire, et tu choisis qui la dit. Écris seulement les mots prononcés : pas de guillemets ni de « dit-il ».",
      "La voix d'un personnage se règle dans sa fiche : une voix, ou « Comme le conteur », avec sa hauteur et sa vitesse. « Essayer cette voix » la fait parler. Il y a peu de voix françaises : la hauteur aide à les distinguer.",
      "Le modèle se trompe parfois de personnage : relis qui dit quoi, et touche « Écouter la scène ».",
    ],
  },
  {
    titre: "Enregistrer vos propres voix",
    texte: [
      "« Ma voix » (micro) ou « Fichier » (un son déjà enregistré) remplace la voix de synthèse, pour l'annonce, une scène entière, un choix ou une seule réplique. Tout le reste est lu par la voix de synthèse. Une scène entière enregistrée remplace toutes ses répliques.",
      "Si le texte change après l'enregistrement, l'Atelier te le signale et garde ton enregistrement jusqu'à ce que tu le refasses ou le retires. « Réécrire » une scène efface ses enregistrements, après t'avoir prévenu.",
      "Le micro marche sur l'ordinateur où tourne l'Atelier (adresse localhost). Depuis un téléphone à une adresse en http, les navigateurs l'interdisent : enregistre-toi avec le dictaphone du téléphone, puis envoie le fichier.",
      "Les enregistrements restent dans l'Atelier, sauf si tu publies l'histoire : ils font alors partie du pack. Le volume est réglé tout seul pour s'accorder au reste.",
    ],
  },
  {
    titre: "4. Store Telmi (facultatif)",
    texte: [
      "Tu peux publier tes histoires dans un dépôt GitHub à toi, que Telmi Sync lit comme un store. Tant que ce n'est pas réglé (docs/store.md), l'icône boutique n'apparaît pas.",
      "Il peut y avoir plusieurs stores (par exemple un par âge) : on passe de l'un à l'autre en haut de l'écran Store. Chaque univers choisit le sien (crayon de l'univers → « Store Telmi où publier ses histoires ») ; « Publier » envoie l'histoire sur le store de son univers.",
      "Seuls les comptes qui gèrent un store le modifient (le compte admin gère tous les stores) : « Publier sur le store » dans la page d'une histoire, crayon pour changer le titre, la description, l'âge ou la catégorie, « Choisir un zip » pour ajouter ou remplacer un pack fait sur le PC.",
      "Cocher des histoires → « Mettre à la corbeille » : Telmi Sync ne les propose plus. Dans la corbeille, « Remettre » les replace sur le store ; « Supprimer » les efface pour de bon (zip compris).",
      "Telmi Sync peut mettre jusqu'à 5 minutes à voir un changement.",
    ],
  },
  {
    titre: "Compte et réglages",
    texte: [
      "Connexion avec un code PIN : 2 lettres puis 4 chiffres. Le premier compte créé est administrateur ; l'icône « Comptes », en haut, lui permet d'en ajouter ou d'en supprimer. Un code oublié ne se retrouve pas : supprime le compte et recrées-en un, les histoires restent.",
      "En haut : ☀/☾ change le thème (auto, clair, sombre), la porte te déconnecte.",
    ],
  },
];

/** Bouton « ? » qui ouvre la notice. Elle ne s'ouvre jamais toute seule. */
export default function Notice({ className }: { className?: string }) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Notice d'utilisation"
        title="Notice d'utilisation"
        className={cn("inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-foreground/80 hover:bg-accent", className)}
      >
        <HelpCircle className="h-4 w-4" />
      </button>
      {open && createPortal(
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-0 sm:items-center sm:p-4" onClick={() => setOpen(false)}>
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="notice-titre"
            onClick={(e) => e.stopPropagation()}
            className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-2xl border bg-card p-5 shadow-xl sm:rounded-2xl"
          >
            <div className="mb-3 flex items-center">
              <h2 id="notice-titre" className="flex-1 text-xl font-extrabold">Notice d'utilisation</h2>
              <button onClick={() => setOpen(false)} aria-label="Fermer" className="rounded-md p-1 hover:bg-accent">
                <X className="h-5 w-5" />
              </button>
            </div>
            {SECTIONS.map(INSTALLATION.notice).filter((s) => s !== null).map((s) => (
              <section key={s.titre} className="mb-4">
                <h3 className="mb-1 font-bold text-primary">{s.titre}</h3>
                {s.texte.map((t) => (
                  <p key={t} className="mb-1 text-sm text-muted-foreground">{t}</p>
                ))}
              </section>
            ))}
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}
