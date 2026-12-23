import { avecRetry, pb } from "./pb";
import { Histoire, Scene } from "./histoires";

/** Voix Piper françaises ; « Autre » = nom de modèle libre. « # » choisit une voix dans un modèle qui en contient plusieurs. */
export const VOIX_PIPER: { v: string; t: string }[] = [
  { v: "fr_FR-siwis-medium", t: "Siwis (féminine, par défaut)" },
  { v: "fr_FR-siwis-low", t: "Siwis légère (féminine, plus rapide)" },
  { v: "fr_FR-upmc-medium#jessica", t: "Jessica (féminine)" },
  { v: "fr_FR-upmc-medium#pierre", t: "Pierre (masculine)" },
  { v: "fr_FR-tom-medium", t: "Tom (masculine)" },
  { v: "fr_FR-gilles-low", t: "Gilles (masculine, légère)" },
  { v: "fr_FR-upmc-medium", t: "UPMC (première voix du modèle)" },
  { v: "fr_FR-mls-medium", t: "MLS (première voix du modèle)" },
  { v: "fr_FR-mls_1840-low", t: "MLS 1840 (légère)" },
];

export interface Essai { scene?: string; texte?: string; voix?: string; hauteur?: number; vitesse?: number }

/** La scène entière telle qu'elle sera dans le pack, ou un essai de voix. */
export async function ecouter(e: Essai): Promise<Blob> {
  const res = await fetch("/conteur/ecouter", {
    method: "POST", headers: { "Content-Type": "application/json", Authorization: pb.authStore.token }, body: JSON.stringify(e),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.error || `Le conteur ne répond pas (${res.status})`);
  return res.blob();
}

// ── Voix enregistrées ─────────────────────────────────────────────────────────
/** Une voix enregistrée, avec le texte qui était affiché ce jour-là (pour signaler un changement). */
export interface Enregistrement { fichier: string; texte: string }

const EXT: Record<string, string> = { "audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3", "audio/wav": "wav" };
const fichierSon = (son: Blob) => (son instanceof File ? son : new File([son], `voix.${EXT[son.type.split(";")[0]] ?? "webm"}`, { type: son.type }));

export const urlSon = (rec: { id: string; collectionId: string }, fichier: string) => pb.files.getURL(rec as any, fichier);

/** cle : clé de réplique, ou « scene » pour la scène entière. son = null : retirer. */
export async function enregistrerSon(s: Scene, cle: string, son: Blob | null, texte: string): Promise<Scene> {
  const ancien = s.enregistrements?.[cle]?.fichier;
  const reste = { ...(s.enregistrements ?? {}) };
  delete reste[cle];
  let r = s;
  if (son) {
    const form = new FormData();
    form.append("sons+", fichierSon(son));
    r = (await avecRetry(() => pb.collection("hist_scenes").update(s.id, form))) as unknown as Scene;
    const fichier = (r.sons ?? []).find((x) => !(s.sons ?? []).includes(x));
    if (!fichier) throw new Error("Le son n'a pas été gardé. Redémarre l'Atelier (base de données plus ancienne que l'appli).");
    reste[cle] = { fichier, texte };
  }
  return (await avecRetry(() => pb.collection("hist_scenes").update(s.id, { enregistrements: reste, ...(ancien ? { "sons-": [ancien] } : {}) }))) as unknown as Scene;
}

export async function enregistrerAnnonce(h: Histoire, son: Blob | null, texte: string): Promise<Histoire> {
  const form = new FormData();
  form.append("annonce_son", son ? fichierSon(son) : "");
  form.append("annonce_lue", son ? texte : "");
  return (await avecRetry(() => pb.collection("hist_histoires").update(h.id, form))) as unknown as Histoire;
}
