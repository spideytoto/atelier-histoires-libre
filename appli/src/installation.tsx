/** Tout ce qu'une installation particulière peut changer sans toucher au reste du code : base de données, connexion, textes.
 *  Pour l'adapter, remplace ce fichier (et src/data/exemples.json) au moment de construire l'appli. */
import type { ReactNode } from "react";

export const INSTALLATION = {
  /** Adresse de PocketBase ; ici la même que l'appli (relayé par atelier.py) */
  pb: window.location.origin,
  /** Comptes créés dans l'appli, et moteurs réglés dans la page Moteurs */
  autonome: true,
  /** Envoyé en plus du code PIN à la connexion */
  connexion: {} as Record<string, string>,
  /** Champs ajoutés à un univers à sa création, d'après le compte */
  universDuCompte: (_compte: Record<string, unknown> | null): Record<string, string> => ({}),
  /** Adresse de lecture d'un fichier de PocketBase par le code de la page */
  urlLecture: (url: string) => url,
  /** Boutons en plus, en haut de l'appli */
  boutons: null as ReactNode,
  aideConnexion: "Pas de compte ? L'administrateur de l'Atelier peut t'en créer un.",
  partage: "Ils sont partagés entre tous les comptes : une modification se voit chez tout le monde.",
  autresComptes: "Univers créés par les autres comptes",
  exemples: "Univers d'exemple",
  sourceExemples: "exemple",
  listeVide: "Ta liste est vide. Ajoute l'univers d'exemple pour découvrir l'Atelier, ou crée le tien.",
  /** Notice : change ou retire (null) une section */
  notice: (section: { titre: string; texte: string[] }): { titre: string; texte: string[] } | null => section,
};
