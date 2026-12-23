import { Fiche, Univers, avecRetry, pb, reduireImage, uid } from "./pb";
import { PROMPT_MAX, styleCourt } from "./images";
import { usageObjet } from "./pb";
import type { Enregistrement } from "./voix";

// ── Histoires (hist_histoires) et scènes (hist_scenes), partagées comme les univers ──
type Regle = [string, string, number];
/** Nœud du plan. Histoire simple : titre, resume, fiches. Interactive : en plus la structure (format *.histoire.json). */
export interface PlanScene {
  /** Repère stable de l'étape : la scène écrite porte le même (elle suit l'étape quand on la déplace) */
  cle?: string;
  /** Étape gardée telle quelle quand on refait les autres */
  verrou?: boolean;
  titre: string;
  resume: string;
  fiches: string[];
  id?: string;
  kind?: "intro" | "recit" | "situation" | "entree" | "resultat" | "aiguillage" | "fin" | "rencontre" | "preparation" | "tour" | "tirage";
  role?: string;
  suite?: string;
  choix?: { scene: string; si?: Regle[] }[];
  /** Tirage au sort pondéré (défi final) */
  hasard?: { scene: string; poids?: number }[];
  objets?: Regle[];
  aiguillage?: boolean;
  arc?: string[];
  inventaire?: { id: string; nom: string; initial: number; max: number; affichage: number; fiche?: string }[];
}

export const ETAPES_MAX = 6;
export const cleNeuve = () => Array.from(crypto.getRandomValues(new Uint8Array(5)), (x) => x.toString(16).padStart(2, "0")).join("");
/** Un plan d'avant les clés prend n1, n2… (même règle que le conteur) */
export const avecCles = (plan: PlanScene[] | null): PlanScene[] => (plan ?? []).map((p, i) => ({ ...p, cle: p.cle || `n${i + 1}` }));
export const cleScene = (s: Pick<Scene, "cle" | "ordre">) => s.cle || `n${s.ordre}`;

/** Joue l'histoire interactive au hasard : part de chaque fin en %. */
export function simuler(plan: PlanScene[], parties = 2000): Record<string, number> {
  const inv0 = plan[0]?.inventaire ?? [];
  const idx: Record<string, number> = Object.fromEntries(inv0.map((o, i) => [o.id, i]));
  const par: Record<string, PlanScene> = Object.fromEntries(plan.map((p) => [p.id ?? "", p]));
  const test = (a: number, op: string, b: number) =>
    ({ "<": a < b, "<=": a <= b, "==": a === b, ">": a > b, ">=": a >= b, "!=": a !== b } as Record<string, boolean>)[op];
  const fins: Record<string, number> = {};
  for (let k = 0; k < parties; k++) {
    const inv = inv0.map((o) => o.initial ?? 0);
    let n = plan[0]?.id ?? "";
    for (let pas = 0; pas < 500; pas++) {
      const s = par[n];
      if (!s) break;
      for (const [o, op, v] of s.objets ?? []) {
        const i = idx[o];
        const nv = op === "=" ? v : op === "+=" ? inv[i] + v : inv[i] - v;
        inv[i] = Math.max(0, Math.min(nv, inv0[i].max ?? 1));
      }
      const options = (s.choix ?? []).filter((c) => (c.si ?? []).every(([o, op, v]) => test(inv[idx[o]], op, v)));
      if (s.suite) n = s.suite;
      else if (s.hasard?.length) {
        const total = s.hasard.reduce((t, c) => t + (c.poids ?? 1), 0);
        let r = Math.random() * total;
        n = (s.hasard.find((c) => (r -= c.poids ?? 1) < 0) ?? s.hasard[s.hasard.length - 1]).scene;
      }
      else if (options.length) n = (s.aiguillage ? options[0] : options[Math.floor(Math.random() * options.length)]).scene;
      else { fins[n] = (fins[n] ?? 0) + 1; break; }
    }
  }
  return Object.fromEntries(Object.entries(fins).map(([f, c]) => [f, Math.round((100 * c) / parties)]));
}

export type TypeDefi = "" | "combat" | "apprivoiser" | "epreuve";
export interface Defi {
  /** Étape (1 à N) où se trouve le défi : l'enfant peut l'affronter ou l'éviter, puis la quête reprend */
  etape: number;
  type: TypeDefi;
  /** Fiche personnage de l'adversaire (ou de la créature à apprivoiser) ; vide pour une épreuve sans personnage */
  adversaire: string;
  /** Cœurs (ou patience, énergie) du héros au départ */
  coeurs: number;
  /** Cœurs de l'adversaire, ou crans de confiance / de réussite à gagner */
  objectif: number;
  difficulte: "facile" | "normal" | "difficile";
}
export const DEFI_VIDE: Defi = { etape: 1, type: "", adversaire: "", coeurs: 4, objectif: 4, difficulte: "normal" };

/** Champ « defi » : liste de défis ; l'ancien format (un seul défi final) devient un défi à la dernière étape. */
export function lireDefis(brut: unknown, etapes: number): Defi[] {
  const liste = Array.isArray(brut) ? brut : brut && typeof brut === "object" ? [{ ...(brut as Defi), etape: (brut as Defi).etape || etapes }] : [];
  return (liste as Defi[]).filter((d) => d && d.type).map((d) => ({ ...DEFI_VIDE, ...d }));
}

export interface Histoire {
  id: string;
  collectionId: string;
  collectionName: string;
  proprietaire: string;
  univers: string;
  titre: string;
  mode: "simple" | "interactive";
  idee: string;
  age: number;
  nb_scenes: number;
  recits?: number;
  /** Défis en chemin (étapes avec un défi à affronter ou éviter) ; vide = quête à choix simple */
  defi?: Defi[] | Defi | null;
  fiches: string[];
  plan: PlanScene[] | null;
  annonce: string;
  description: string;
  couverture_en: string;
  couverture: string;
  couverture_job: string;
  /** Écran titre 4:3 du pack (title.png) ; vide = couverture sur fond flou */
  ecran_titre?: string;
  ecran_titre_job?: string;
  /** Consignes d'image écrites à la main (anglais, envoyées telles quelles) ; vide = consigne automatique */
  consigne_couverture?: string;
  consigne_titre?: string;
  /** Voix Piper du pack (nom du modèle) ; vide = voix par défaut du conteur (PIPER_VOICE) */
  voix?: string;
  /** Les scènes sont écrites en répliques (conteur et personnages) */
  dialogues?: boolean;
  /** Annonce enregistrée, et le texte lu ce jour-là */
  annonce_son?: string;
  annonce_lue?: string;
  /** Vitesse de lecture Piper, 0,7 à 1,4 (1 = normale) */
  vitesse?: number;
  /** Fiches envoyées en image pour la couverture, dans l'ordre ; vide = choix automatique */
  references_couverture?: string[];
  uuid: string;
  version: number;
  travail: string;
  erreur: string;
  pack: string;
  updated: string;
}

export interface Scene {
  id: string;
  collectionId: string;
  collectionName: string;
  histoire: string;
  ordre: number;
  cle?: string;
  titre: string;
  texte: string;
  prompt_en: string;
  fiches: string[];
  /** Fiches envoyées en image, dans l'ordre (image 1, 2…) ; vide = choix automatique */
  references?: string[];
  image: string;
  image_job: string;
  /** Consigne d'image écrite à la main (anglais, envoyée telle quelle) ; vide = consigne automatique */
  consigne?: string;
  /** Scène en dialogues ; vide = un seul texte lu par le conteur */
  repliques?: Replique[] | null;
  /** Voix enregistrées : clé de réplique, ou « scene » pour la scène entière */
  enregistrements?: Record<string, Enregistrement> | null;
  sons?: string[];
}

/** qui : id d'une fiche personnage ; vide = le conteur */
export interface Replique { cle: string; qui: string; texte: string }

/** Le texte entier d'une scène en dialogues (même forme que dans le conteur) */
export const assembler = (repliques: Replique[], fiches: Fiche[]) => repliques.filter((r) => r.texte.trim()).map((r) => {
  const nom = fiches.find((f) => f.id === r.qui)?.nom;
  return nom ? `${nom} : « ${r.texte.trim()} »` : r.texte.trim();
}).join("\n");

const H = "hist_histoires";
const S = "hist_scenes";

export async function listHistoires(univers: string): Promise<Histoire[]> {
  return (await pb.collection(H).getFullList({ filter: pb.filter("univers = {:u}", { u: univers }), sort: "-updated" })) as unknown as Histoire[];
}

export async function getHistoire(id: string): Promise<Histoire> {
  return (await pb.collection(H).getOne(id)) as unknown as Histoire;
}

export async function creerHistoire(univers: string, age: number): Promise<Histoire> {
  return (await avecRetry(() => pb.collection(H).create({
    proprietaire: uid(), univers, mode: "simple", age, nb_scenes: 8, version: 1, titre: "", idee: "",
  }))) as unknown as Histoire;
}

/** Enregistre ; `couverture` : nouveau fichier, `null` pour l'effacer, absent pour la garder. */
export async function saveHistoire(id: string, data: Partial<Histoire>, couverture?: File | Blob | null, champ: "couverture" | "ecran_titre" = "couverture"): Promise<Histoire> {
  const { proprietaire: _p, id: _i, ...reste } = data as any;
  if (couverture === undefined) return (await avecRetry(() => pb.collection(H).update(id, reste))) as unknown as Histoire;
  const form = new FormData();
  // Envoi d'un fichier : seulement les champs simples (les tableaux passent par l'envoi JSON ci-dessus)
  for (const [k, v] of Object.entries(reste)) if (v === null || typeof v !== "object") form.append(k, String(v ?? ""));
  if (couverture) form.append(champ, couverture instanceof File ? await reduireImage(couverture) : new File([couverture], `${champ}.png`, { type: couverture.type || "image/png" }));
  else form.append(champ, "");
  return (await avecRetry(() => pb.collection(H).update(id, form))) as unknown as Histoire;
}

export async function deleteHistoire(id: string) {
  await pb.collection(H).delete(id);
}

export async function listScenes(histoire: string): Promise<Scene[]> {
  return (await pb.collection(S).getFullList({ filter: pb.filter("histoire = {:h}", { h: histoire }), sort: "ordre" })) as unknown as Scene[];
}

export async function saveScene(id: string, data: Partial<Scene>, image?: Blob | null): Promise<Scene> {
  if (image === undefined) return (await avecRetry(() => pb.collection(S).update(id, data))) as unknown as Scene;
  const form = new FormData();
  for (const [k, v] of Object.entries(data)) form.append(k, String(v ?? ""));
  form.append("image", image ? new File([image], `scene${data.ordre ?? ""}.png`, { type: image.type || "image/png" }) : "");
  return (await avecRetry(() => pb.collection(S).update(id, form))) as unknown as Scene;
}

// ── Conteur (service d'écriture et de pack, relayé sur /conteur/) ─────────────
export type Travail = "plan" | "ranger" | "ecrire" | "pack";

/** Zip « Stories/<dossier>/… » à extraire à la racine de la carte SD de Telmi (même nom de dossier que Telmi Sync). */
async function zipSd(histoire: string): Promise<{ nom: string; blob: Blob }> {
  const res = await fetch(`/conteur/sd?histoire=${encodeURIComponent(histoire)}`, { headers: { Authorization: pb.authStore.token } });
  if (!res.ok) {
    let msg = `Le conteur ne répond pas (${res.status})`;
    try { msg = (await res.json()).error || msg; } catch { /* pas du JSON */ }
    throw new Error(msg);
  }
  const nom = decodeURIComponent((res.headers.get("Content-Disposition") || "").split("''")[1] || "carte-sd.zip");
  return { nom, blob: await res.blob() };
}

export async function telechargerSd(histoire: string) {
  const { nom, blob } = await zipSd(histoire);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = nom; document.body.appendChild(a); a.click(); a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** Copie directe sur la carte (Chrome, Edge, Chromium : choisir la racine de la carte). Remplace l'ancienne version. */
export const copieDirectePossible = () => typeof (window as any).showDirectoryPicker === "function";

export async function copierSurCarte(histoire: string, avance: (t: string) => void) {
  const racine = await (window as any).showDirectoryPicker({ id: "telmi-sd", mode: "readwrite" });
  avance("Préparation…");
  const { blob } = await zipSd(histoire);
  const buf = new Uint8Array(await blob.arrayBuffer());
  const dv = new DataView(buf.buffer);
  // Zip sans compression (fait par le conteur) : lecture des en-têtes locaux
  const fichiers: { chemin: string; data: Uint8Array }[] = [];
  let pos = 0;
  while (pos + 30 <= buf.length && dv.getUint32(pos, true) === 0x04034b50) {
    const taille = dv.getUint32(pos + 18, true), lnom = dv.getUint16(pos + 26, true), lext = dv.getUint16(pos + 28, true);
    const chemin = new TextDecoder().decode(buf.subarray(pos + 30, pos + 30 + lnom));
    const debut = pos + 30 + lnom + lext;
    fichiers.push({ chemin, data: buf.subarray(debut, debut + taille) });
    pos = debut + taille;
  }
  if (!fichiers.length) throw new Error("Zip illisible.");
  const dossier = fichiers[0].chemin.split("/")[1];
  const stories = await racine.getDirectoryHandle("Stories", { create: true });
  // Ancienne version de la même histoire (même uuid en fin de nom) : supprimée
  const uuid = dossier.split("_").pop();
  for await (const [nom, h] of stories.entries()) {
    if (h.kind === "directory" && uuid && nom.endsWith(`_${uuid}`)) await stories.removeEntry(nom, { recursive: true });
  }
  let n = 0;
  for (const f of fichiers) {
    const parts = f.chemin.split("/").slice(1);
    let d = stories;
    for (const p of parts.slice(0, -1)) d = await d.getDirectoryHandle(p, { create: true });
    const w = await (await d.getFileHandle(parts[parts.length - 1], { create: true })).createWritable();
    await w.write(f.data);
    await w.close();
    avance(`Copie sur la carte : ${++n}/${fichiers.length}`);
  }
  return dossier;
}

export async function conteur(travail: Travail, histoire: string, extra: Record<string, unknown> = {}) {
  const res = await fetch(`/conteur/${travail}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: pb.authStore.token },
    body: JSON.stringify({ histoire, ...extra }),
  });
  if (res.status === 401 || res.status === 403) throw new Error("Accès au conteur refusé : reconnecte-toi.");
  if (!res.ok) {
    let msg = `Le conteur ne répond pas (${res.status})`;
    try { msg = (await res.json()).error || msg; } catch { /* pas du JSON */ }
    throw new Error(msg);
  }
}

/** Travail affiché mais plus mis à jour depuis 20 min : conteur redémarré pendant le travail. */
export function travailBloque(h: Histoire): boolean {
  return !!h.travail && Date.now() - new Date(h.updated.replace(" ", "T")).getTime() > 20 * 60_000;
}

// ── Images des scènes et de la couverture ─────────────────────────────────────
export const TAILLE_SCENE: [number, number] = [1024, 768]; // 4:3, réduite à 640×480 dans le pack
export const TAILLE_COUVERTURE: [number, number] = [1024, 1024];
export const TAILLE_TITRE: [number, number] = [1024, 768]; // écran titre 4:3, réduit à 640×480 dans le pack

export const MAX_REFERENCES = 4;
const ORDRE_TYPES: Record<string, number> = { personnage: 0, objet: 1, lieu: 2 };

/** Fiches envoyées en image pour une scène (4 au plus) : le choix de la scène, sinon les personnages, puis objets, puis lieu. */
export function referencesScene(s: Pick<Scene, "fiches" | "references">, fiches: Fiche[]): Fiche[] {
  // Une jauge (symbole d'inventaire) n'est jamais dessinée dans une scène
  const avecImage = (id: string) => fiches.find((f) => f.id === id && !!f.image && !(f.type === "objet" && usageObjet(f) === "jauge"));
  if (s.references?.length) return s.references.map(avecImage).filter((f): f is Fiche => !!f).slice(0, MAX_REFERENCES);
  return s.fiches.map(avecImage).filter((f): f is Fiche => !!f)
    .sort((a, b) => (ORDRE_TYPES[a.type] ?? 3) - (ORDRE_TYPES[b.type] ?? 3)).slice(0, MAX_REFERENCES);
}

/** Courte étiquette anglaise d'une fiche (début de sa description anglaise) pour nommer « image N ». */
export function etiquette(f: Fiche): string {
  const d = (f.prompt_en || f.nom).trim().replace(/\.$/, "");
  // Jusqu'à la première virgule ou « with / featuring… » ; si c'est trop court, la phrase suivante ; jamais coupé au milieu
  const morceaux = d.split(/,| with | featuring | wearing | who | that /i).map((x) => x.trim()).filter(Boolean);
  let e = morceaux[0] ?? d;
  if (e.split(/\s+/).length < 3 && morceaux[1]) e = `${e}, ${morceaux[1]}`;
  if (e.split(/\s+/).length > 14) e = e.split(/\s+/).slice(0, 14).join(" ").replace(/\s+(of|the|a|an|and|with|to|in|on|at|size|like)$/i, "");
  return e.replace(/^(A|An|The) /, "the ");
}

function avecStyle(debut: string, u: Univers): string {
  const place = PROMPT_MAX - debut.length - 2;
  const style = place > 20 ? styleCourt(u, Math.min(place, 220)) : "";
  return `${debut}${style ? ` ${style}.` : ""}`.slice(0, PROMPT_MAX);
}

const TYPE_EN: Record<string, string> = { personnage: "character", lieu: "place", objet: "object" };

/** « Reference images: image 1 = Ardoise (character); … » : le nom et le type, l'apparence vient de l'image. */
export function phraseReferences(refs: Fiche[]): string {
  if (!refs.length) return "";
  const liste = refs.map((f, i) => `image ${i + 1} = ${f.nom} (${TYPE_EN[f.type] ?? "character"})`).join("; ");
  return `Reference images: ${liste}. Keep ${refs.length > 1 ? "each of them" : "it"} exactly as in ${refs.length > 1 ? "its" : "the"} reference image. `;
}

/** Le conteur écrit les descriptions avec les noms des fiches : une fiche envoyée en image devient « Nom (image N) »,
 *  une autre fiche devient sa description courte en anglais (elle n'a pas d'image pour la montrer). */
export function nommer(desc: string, refs: Fiche[], toutes: Fiche[]): string {
  const echapper = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const par = [...toutes].filter((f) => f.nom.trim().length > 1).sort((a, b) => b.nom.length - a.nom.length);
  let sortie = desc;
  for (const f of par) {
    const i = refs.findIndex((r) => r.id === f.id);
    const motif = new RegExp(`(^|[^\\p{L}\\p{N}])(${echapper(f.nom.trim())})(?![\\p{L}\\p{N}])(?! \\(image)`, "giu");
    let premier = true; // « (image N) » à la première mention seulement
    sortie = sortie.replace(motif, (_m, avant: string) => {
      const r = i < 0 ? etiquette(f) : premier ? `${f.nom} (image ${i + 1})` : f.nom;
      premier = false;
      return avant + r;
    });
  }
  return sortie;
}

export function promptScene(u: Univers, s: Scene, refs: Fiche[] = [], toutes: Fiche[] = []): string {
  if (s.consigne?.trim()) return s.consigne.trim();
  const desc = nommer(s.prompt_en.trim().replace(/\.$/, ""), refs, toutes);
  return avecStyle(`${phraseReferences(refs)}Children's book illustration: ${desc}. No text.`, u);
}

export function promptCouverture(u: Univers, h: Histoire, refs: Fiche[] = [], toutes: Fiche[] = []): string {
  if (h.consigne_couverture?.trim()) return h.consigne_couverture.trim();
  const desc = nommer((h.couverture_en || h.titre).trim().replace(/\.$/, ""), refs, toutes);
  return avecStyle(`${phraseReferences(refs)}Book cover illustration: ${desc}, centered composition, characters large in the frame, no text.`, u);
}

/** Écran titre (première case du pack, 4:3) : même description que la couverture, cadrage large. */
export function promptEcranTitre(u: Univers, h: Histoire, refs: Fiche[] = [], toutes: Fiche[] = []): string {
  if (h.consigne_titre?.trim()) return h.consigne_titre.trim();
  const desc = nommer((h.couverture_en || h.titre).trim().replace(/\.$/, ""), refs, toutes);
  return avecStyle(`${phraseReferences(refs)}Title screen illustration, wide landscape composition: ${desc}, characters clearly visible, open sky or space at the top, no text.`, u);
}
