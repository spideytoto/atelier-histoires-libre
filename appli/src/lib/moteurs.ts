import { pb } from "./pb";

// ── Moteurs de texte et d'images (moteurs.py, administrateur seulement) ─────────
export type TypeMoteur = "texte" | "images";
export interface Modele { id: string; type: TypeMoteur; nom: string; avis: string; licence: string; accepter?: string; present: boolean; taille: number }
export interface Travail { id: string; nom: string; etat: "cours" | "fini" | "erreur" | "arrete"; fait: number; total: number; erreur: string; debut: number }
export interface EtatMoteurs {
  machine: { ram: number; cartes: { nom: string; vram: number; integree: boolean; partagee: boolean }[]; conseil: Record<TypeMoteur, string>; erreur: string };
  libre: number;
  dossier: string;
  /** Adresse d'un moteur géré ailleurs (reglages.json), vide sinon. */
  externes: Record<TypeMoteur, string>;
  choix: Record<TypeMoteur, string>;
  en_marche: TypeMoteur | "";
  travail: Travail | null;
  modeles: Modele[];
}

async function appel(action: string, corps?: object): Promise<EtatMoteurs> {
  const res = await fetch(`/moteurs/${action}`, {
    method: corps ? "POST" : "GET",
    headers: { "Content-Type": "application/json", Authorization: pb.authStore.token },
    body: corps && JSON.stringify(corps),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `L'Atelier ne répond pas (${res.status})`);
  return data;
}

export const lireMoteurs = () => appel("etat");
export const telechargerModele = (id: string, accepte: boolean) => appel("telecharger", { id, accepte });
export const arreterTelechargement = () => appel("arreter", {});
export const choisirModele = (id: string) => appel("choisir", { id });
export const supprimerModele = (id: string) => appel("supprimer", { id });

/** Une vraie question au modèle de texte. Renvoie sa réponse et le temps qu'il a mis (secondes). */
export async function essayerTexte(): Promise<{ texte: string; secondes: number }> {
  const debut = performance.now();
  const res = await fetch("/llm/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: pb.authStore.token },
    body: JSON.stringify({ messages: [{ role: "user", content: ESSAI_TEXTE }], max_tokens: 300 }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.error === "string" ? data.error : `Le modèle ne répond pas (${res.status})`);
  return { texte: String(data.choices?.[0]?.message?.content ?? "").trim(), secondes: Math.round((performance.now() - debut) / 1000) };
}
export const ESSAI_TEXTE = "Écris en français le début d'une histoire pour un enfant de 6 ans, en 5 phrases : un petit dragon trouve une lanterne.";
export const ESSAI_IMAGE = "Children's book illustration, watercolor. A small slate-blue dragon holding a glowing lantern in a night forest.";
