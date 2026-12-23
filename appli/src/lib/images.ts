import { INSTALLATION } from "../installation";
import { Fiche, TYPES, Univers, pb, saveFiche } from "./pb";

// ── Modèle de texte (relayé sur /llm/) ─────────
async function llm(messages: { role: string; content: string }[], maxTokens = 300): Promise<string> {
  const res = await fetch("/llm/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: pb.authStore.token },
    body: JSON.stringify({ messages, max_tokens: maxTokens, temperature: 0.4 }),
  });
  if (res.status === 401 || res.status === 403) throw new Error("Accès au modèle refusé : reconnecte-toi.");
  if (!res.ok) {
    const { error } = await res.json().catch(() => ({}));
    throw new Error(typeof error === "string" ? error : `Le modèle de texte ne répond pas (${res.status})`);
  }
  const data = await res.json();
  return String(data?.choices?.[0]?.message?.content ?? "").trim();
}

/** Traduit la fiche française en description visuelle anglaise, courte, pour le modèle d'image. */
export async function traduireFiche(f: Pick<Fiche, "type" | "nom" | "role" | "fiche_fr">): Promise<string> {
  const quoi = TYPES[f.type].anglais;
  const texte = await llm([
    {
      role: "system",
      content:
        "You write image-generation descriptions. Translate the French description into ONE English sentence " +
        `describing ${quoi} visually, in the same order, keeping every concrete detail (age, hair, eyes, skin, clothes, ` +
        "colors, materials, distinctive objects). If the text gives few visual details (for example it explains a game rule), " +
        "imagine a fitting appearance from the name instead. Translate faithfully: add nothing that is not in the French " +
        "text (no real-world places, no Earth, no map unless the text says map). Answer with the description only, never a comment. " +
        "No names, no story, no style words, no quotes. Max 70 words.",
    },
    // Seulement le nom et la fiche : le rôle (« Carte du monde », « héros »…) sert aux histoires, pas au dessin
    { role: "user", content: `${f.nom} : ${f.fiche_fr}` },
  ]);
  return texte.replace(/^["'«\s]+|["'»\s]+$/g, "");
}

/** Traduit le style d'image de l'univers (français) en mots-clés anglais pour le modèle d'image. */
export async function traduireStyle(styleFr: string): Promise<string> {
  const texte = await llm([
    {
      role: "system",
      content:
        "You write style prompts for an image model. Translate the French art-style description into ONE line of " +
        "comma-separated English style keywords (medium, rendering, lighting, color palette, textures, mood, audience). " +
        "Keep every detail, add nothing about characters or story. No quotes, no comment. Max 45 words.",
    },
    { role: "user", content: styleFr },
  ], 200);
  return texte.replace(/^["'«\s]+|["'»\s]+$/g, "");
}

/** Traduit la consigne d'image écrite en français, phrase par phrase, sans rien ajouter. */
export async function traduireConsigne(fr: string): Promise<string> {
  const texte = await llm([
    {
      role: "system",
      content:
        "Translate this French image-generation prompt into English for an image model. Keep the same order, every detail " +
        "and every instruction (framing, pose, background, light, style). Add nothing, remove nothing. " +
        "Answer with the English prompt only, never a comment, no quotes. Max 80 words.",
    },
    { role: "user", content: fr },
  ], 250);
  return texte.replace(/^["'«\s]+|["'»\s]+$/g, "");
}

// ── File d'images de l'Atelier (images/server.py, relayée sur /images/) ──────
export const PROMPT_MAX = 1200; // limite de la file d'images (images/server.py)

/** Court extrait du style de l'univers : jusqu'à `max` caractères, coupé à une virgule.
 *  fiche = portrait de personnage ou icône d'objet : « Style des fiches » de l'univers s'il est rempli. */
export function styleCourt(u: Univers, max: number, fiche = false): string {
  const s = ((fiche && u.style_fiches_en) || u.style_en || u.style_image || "").trim().replace(/\.$/, "");
  if (s.length <= max) return s;
  const cut = s.slice(0, max);
  return cut.slice(0, Math.max(cut.lastIndexOf(","), 0) || max).trim();
}

/** Consigne envoyée : la consigne de la fiche si elle est remplie, sinon celle par défaut ; + la phrase « image 1 » avec un modèle. */
export function consigneImage(u: Univers, f: Pick<Fiche, "type" | "prompt_en" | "consigne">, avecReference: boolean): string {
  const perso = (f.consigne ?? "").trim();
  if (!perso) return promptImage(u, f, avecReference);
  const ref = avecReference && !/image 1/i.test(perso)
    ? `Keep the same ${f.type === "objet" ? "object" : f.type === "lieu" ? "place" : "character"} as in image 1. ` : "";
  return `${ref}${perso}`.slice(0, PROMPT_MAX);
}

/** Point de départ en français (même cadrage que la consigne par défaut), à ajuster puis traduire. */
export function consigneFrDefaut(u: Univers, f: Pick<Fiche, "type" | "fiche_fr">): string {
  const desc = f.fiche_fr.trim().replace(/\.$/, "");
  const cadre =
    f.type === "lieu"
      ? `Vue d'ensemble de ${desc}. Sans personne, sans texte.`
      : f.type === "objet"
      ? `Icône d'inventaire de jeu, un seul objet centré et grand dans le cadre, fond sarcelle foncé qui remplit tout le carré, léger dégradé plus sombre dans les coins, sans cercle, sans disque, sans bordure, sans cadre, douce lumière chaude sur les bords, formes simples et nettes, silhouette lisible, sans texte, sans personne. L'objet : ${desc}.`
      : `Fiche de personnage : ${desc}, corps entier visible.`;
  const style = ((f.type !== "lieu" && u.style_fiches) || u.style_image || "").trim().replace(/\.$/, "");
  // Le fond vient APRÈS le style : sinon la lumière ou les matières du style remettent un décor
  const fond = f.type === "personnage" ? " Isolé sur un fond uni gris clair, éclairage de studio, sans sol, sans décor, sans texte." : "";
  return `${cadre}${style ? ` Style : ${style}.` : ""}${fond}`;
}

export function promptImage(u: Univers, f: Pick<Fiche, "type" | "prompt_en">, avecReference: boolean): string {
  const desc = f.prompt_en.trim().replace(/\.$/, "");
  const cadre =
    f.type === "lieu"
      ? `Wide establishing view of ${desc}. No people, no text.`
      : f.type === "objet"
      ? // Gabarit commun : toutes les icônes d'inventaire ont le même aspect
        // (gabarit d'abord : si la limite de 500 caractères coupe, c'est la fin de la description, pas le fond)
        `Game inventory icon, one single object centered and large in the frame, full-bleed dark teal background filling the whole square, soft radial vignette darker at the corners, no circle, no disc, no border, no frame, soft warm rim light, bold simple shapes, readable silhouette, no text, no people. The object: ${desc}.`
      : `Character design of ${desc}, whole body visible.`;
  // Personnage : le fond uni vient APRÈS le style, sinon la lumière ou les matières du style remettent un décor
  const fond = f.type === "personnage" ? " Isolated on a plain flat light gray background, studio lighting, no ground, no scenery, no text." : "";
  const ref = avecReference ? `Keep the same ${f.type === "objet" ? "object" : f.type === "lieu" ? "place" : "character"} as in image 1. ` : "";
  const place = PROMPT_MAX - cadre.length - fond.length - ref.length - 2;
  const style = place > 20 ? styleCourt(u, Math.min(place, 220), f.type !== "lieu") : "";
  return `${ref}${cadre}${style ? ` ${style}.` : ""}${fond}`.slice(0, PROMPT_MAX);
}

export type JobStatus = "waiting" | "running" | "done" | "error" | string;
export interface ImageJob { id: string; status: JobStatus; error: string | null }

async function imagesFetch(path: string, init: RequestInit = {}) {
  const res = await fetch(`/images/${path}`, {
    ...init,
    headers: { ...(init.headers || {}), Authorization: pb.authStore.token },
  });
  if (!res.ok) {
    let msg = `File d'images : erreur ${res.status}`;
    try { msg = (await res.json()).error || msg; } catch { /* pas du JSON */ }
    throw new Error(msg);
  }
  return res;
}

/** Relit un fichier de PocketBase, sans passer par le cache du navigateur. */
export async function lireFichier(url: string): Promise<Blob> {
  let res: Response;
  try {
    res = await fetch(INSTALLATION.urlLecture(url), { cache: "no-store" });
  } catch {
    throw new Error("Image de la fiche illisible (réseau) : recharge la page et réessaie.");
  }
  if (!res.ok) throw new Error(`Image de la fiche illisible (erreur ${res.status})`);
  return res.blob();
}

/** Image actuelle → JPEG (la file n'accepte que du JPEG). */
async function versJpeg(url: string): Promise<Blob> {
  const img = await createImageBitmap(await lireFichier(url)).catch(() => {
    throw new Error("Image de la fiche impossible à décoder : recharge-la avec « Charger une image ».");
  });
  const scale = Math.min(1, 1280 / Math.max(img.width, img.height));
  const c = document.createElement("canvas");
  c.width = Math.round(img.width * scale);
  c.height = Math.round(img.height * scale);
  c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
  return new Promise((ok, ko) => c.toBlob((b) => (b ? ok(b) : ko(new Error("Conversion JPEG impossible"))), "image/jpeg", 0.9));
}

/** Envoie une demande à la file (taille libre) ; retourne l'identifiant du travail. */
export async function demanderDessin(prompt: string, w: number, h: number, reference?: string | string[]): Promise<string> {
  const q = new URLSearchParams({ w: String(w), h: String(h), prompt: prompt.slice(0, PROMPT_MAX) });
  // Jusqu'à 4 références : JPEG mis bout à bout, tailles dans ?refs= (image 1, image 2… dans cet ordre)
  const urls = (Array.isArray(reference) ? reference : reference ? [reference] : []).slice(0, 4);
  const jpegs = await Promise.all(urls.map(versJpeg));
  if (jpegs.length) q.set("refs", jpegs.map((b) => b.size).join(","));
  const body = jpegs.length ? new Blob(jpegs, { type: "image/jpeg" }) : undefined;
  const res = await imagesFetch(`jobs?${q}`, { method: "POST", body, headers: body ? { "Content-Type": "image/jpeg" } : {} });
  return (await res.json()).id as string;
}

/** Envoie la demande d'image d'une fiche à la file ; retourne l'identifiant du travail. */
export async function demanderImage(prompt: string, type: Fiche["type"], referenceUrl?: string): Promise<string> {
  const [w, h] = TYPES[type].taille;
  return demanderDessin(prompt, w, h, referenceUrl);
}

/** Tous les travaux de la personne dans la file (un seul appel pour suivre plusieurs images). */
export async function listeTravaux(): Promise<{ jobs: ImageJob[]; message: string }> {
  const data = await (await imagesFetch("jobs")).json();
  return { jobs: data.jobs as ImageJob[], message: data.message || "" };
}

/** Image finie d'un travail (PNG) ; `supprimerTravail` la retire ensuite de la file. */
export async function imageTravail(id: string): Promise<Blob> {
  return (await imagesFetch(`jobs/${id}/image`)).blob();
}
export async function supprimerTravail(id: string): Promise<void> {
  await imagesFetch(`jobs/${id}`, { method: "DELETE" }).catch(() => undefined);
}

export async function etatImage(id: string): Promise<{ job: ImageJob | null; message: string }> {
  const data = await (await imagesFetch("jobs")).json();
  const job = (data.jobs as ImageJob[]).find((j) => j.id === id) ?? null;
  return { job, message: data.message || "" };
}

/** Récupère l'image finie, l'enregistre sur la fiche et retire le travail de la file. */
export async function recupererImage(f: Fiche): Promise<Fiche> {
  const blob = await (await imagesFetch(`jobs/${f.image_job}/image`)).blob();
  const file = new File([blob], `${f.slug || "image"}.png`, { type: blob.type || "image/png" });
  const maj = await saveFiche({ image_job: "" }, f.id, file);
  await imagesFetch(`jobs/${f.image_job}`, { method: "DELETE" }).catch(() => undefined);
  return maj;
}

export async function annulerImage(f: Fiche): Promise<Fiche> {
  await imagesFetch(`jobs/${f.image_job}`, { method: "DELETE" }).catch(() => undefined);
  return saveFiche({ image_job: "" }, f.id);
}

export const LIBELLES: Record<string, string> = {
  waiting: "En attente",
  running: "Dessin en cours",
  done: "Prête",
  error: "Échec",
};
