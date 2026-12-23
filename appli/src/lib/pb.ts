import PocketBase, { RecordModel } from "pocketbase";
import { INSTALLATION } from "../installation";
import EXEMPLES from "../data/exemples.json";

export const pb = new PocketBase(INSTALLATION.pb);
pb.autoCancellation(false);
// PocketBase refuse toute requête portant un jeton périmé : on l'oublie dès le chargement.
if (pb.authStore.token && !pb.authStore.isValid) pb.authStore.clear();

// ── Comptes (routes de base/pb_hooks/atelier.pb.js) ───────────────────────────
export async function loginWithPin(pin: string) {
  const r = await pb.send("/api/pin-login", { method: "POST", headers: { Authorization: "" }, body: { ...INSTALLATION.connexion, pin: pin.trim().toUpperCase() } });
  pb.authStore.save(r.token, r.record);
}

/** Vrai tant qu'aucun compte n'existe : l'écran d'accueil propose alors de créer le premier. */
export const premierDemarrage = async (): Promise<boolean> => INSTALLATION.autonome && (await pb.send("/api/atelier/etat", {})).premier;

/** Crée un compte. Le tout premier est administrateur et se connecte aussitôt ; ensuite, seul un administrateur en crée. */
export async function creerCompte(nom: string, pin: string, admin = false) {
  const r = await pb.send("/api/atelier/compte", { method: "POST", body: { nom, pin, admin } });
  if (r.token) pb.authStore.save(r.token, r.record);
}
export interface Compte { id: string; name: string; admin: boolean }
export const listComptes = async () => (await pb.collection("users").getFullList({ sort: "name" })) as unknown as Compte[];
export const supprimerCompte = (id: string) => pb.send(`/api/atelier/compte/${id}`, { method: "DELETE" });
export const estAdmin = () => !!pb.authStore.record?.admin;

export function logout() {
  pb.authStore.clear();
}

export function currentUser(): RecordModel | null {
  return pb.authStore.record;
}

// ── Univers ───────────────────────────────────────────────────────────────────
export interface Univers {
  id: string;
  proprietaire: string;
  slug: string;
  nom: string;
  heros: string;
  public: string;
  style_image: string;
  description: string;
  style_en: string;
  source: string;
  couverture: string;
  store?: string;
  style_fiches?: string;
  style_fiches_en?: string;
}

export type FicheType = "personnage" | "lieu" | "objet";

/** Libellés et réglages par type de fiche. */
export const TYPES: Record<FicheType, {
  pluriel: string; nouveau: string; aucun: string; generer: string; generation: string;
  placeholder: string; anglais: string; taille: [number, number];
}> = {
  personnage: {
    pluriel: "Personnages", nouveau: "Nouveau personnage", aucun: "Aucun personnage", generer: "le portrait",
    generation: "Génération du portrait", placeholder: "âge, cheveux, yeux, peau, tenue, détail distinctif…",
    anglais: "a character", taille: [768, 1024],
  },
  lieu: {
    pluriel: "Lieux", nouveau: "Nouveau lieu", aucun: "Aucun lieu", generer: "la vue du lieu",
    generation: "Génération de la vue du lieu", placeholder: "matières, lumière, saison, objets marquants…",
    anglais: "a place", taille: [1024, 768],
  },
  objet: {
    pluriel: "Objets", nouveau: "Nouvel objet", aucun: "Aucun objet", generer: "l'image de l'objet",
    generation: "Génération de l'image de l'objet", placeholder: "matière, couleurs, taille, usage, détail magique…",
    anglais: "an object or item", taille: [1024, 1024],
  },
};
export const estType = (t?: string): t is FicheType => !!t && t in TYPES;
export interface Fiche {
  id: string;
  univers: string;
  type: FicheType;
  slug: string;
  nom: string;
  role: string;
  fiche_fr: string;
  prompt_en: string;
  image: string;
  image_job: string;
  /** Consigne complète pour l'image, modifiable ; vide = consigne par défaut (cadrage du type + prompt_en + style). */
  consigne?: string;
  consigne_fr?: string;
  /** Objets : « objet » (trouvé, visible) ou « jauge » (symbole d'inventaire) ; vide = proposé d'après le rôle */
  usage?: string;
  /** Personnages : voix dans les dialogues (vide = celle du conteur), hauteur en demi-tons, vitesse (0 = normale) */
  voix?: string;
  voix_hauteur?: number | string;
  voix_vitesse?: number | string;
}

export const uid = () => pb.authStore.record?.id ?? "";

export const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** PocketBase limite les créations (« Too Many Requests », 429) : on attend et on réessaie. */
export async function avecRetry<T>(fn: () => Promise<T>, essais = 6): Promise<T> {
  for (let i = 0; ; i++) {
    try {
      return await fn();
    } catch (e: any) {
      if (e?.status !== 429 || i >= essais) throw e;
      await pause(1500 * (i + 1));
    }
  }
}

export function slugify(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "sans-nom";
}

export function fileUrl(rec: { id: string; collectionName?: string; [k: string]: any }, field: string, thumb = "") {
  const name = (rec as any)[field];
  if (!name) return "";
  return pb.files.getURL(rec as RecordModel, name, thumb ? { thumb } : undefined);
}

/** Tous les univers visibles : ils sont communs à tous les comptes. */
export async function listUnivers(): Promise<Univers[]> {
  return (await pb.collection("hist_univers").getFullList({ sort: "nom" })) as unknown as Univers[];
}

// ── « Mes univers » : la liste propre à chaque compte (les univers eux-mêmes sont partagés) ──
interface Abonnement { id: string; univers: string }

async function mesAbonnements(): Promise<Abonnement[]> {
  return (await pb.collection("hist_mes_univers").getFullList({ filter: pb.filter("user = {:u}", { u: uid() }) })) as unknown as Abonnement[];
}

export async function ajouterAMesUnivers(univers: string) {
  if ((await mesAbonnements()).some((a) => a.univers === univers)) return;
  await avecRetry(() => pb.collection("hist_mes_univers").create({ user: uid(), univers }));
}

export async function retirerDeMesUnivers(univers: string) {
  for (const a of await mesAbonnements()) if (a.univers === univers) await pb.collection("hist_mes_univers").delete(a.id);
}

/** Univers de ma liste. Premier passage : ma liste reçoit les univers que j'ai créés. */
export async function listMesUnivers(): Promise<{ mes: Univers[]; autres: Univers[] }> {
  const [tous, abos] = await Promise.all([listUnivers(), mesAbonnements()]);
  let ids = new Set(abos.map((a) => a.univers));
  if (abos.length === 0) {
    const crees = tous.filter((u) => u.proprietaire === uid());
    for (const u of crees) await ajouterAMesUnivers(u.id);
    ids = new Set(crees.map((u) => u.id));
  }
  return { mes: tous.filter((u) => ids.has(u.id)), autres: tous.filter((u) => !ids.has(u.id)) };
}

export async function getUnivers(id: string): Promise<Univers> {
  return (await pb.collection("hist_univers").getOne(id)) as unknown as Univers;
}

/** Image de couverture d'un univers (vignette de la liste « Mes univers ») ; `null` pour l'effacer. */
export async function saveCouvertureUnivers(id: string, image: File | null): Promise<Univers> {
  const form = new FormData();
  form.append("couverture", image ? await reduireImage(image, 1024) : "");
  return (await avecRetry(() => pb.collection("hist_univers").update(id, form))) as unknown as Univers;
}

export async function saveUnivers(data: Partial<Univers>, id?: string): Promise<Univers> {
  // proprietaire = qui l'a créé ; il ne change pas quand quelqu'un d'autre modifie l'univers
  const body: Record<string, unknown> = { ...data };
  delete body.proprietaire;
  delete body.couverture;
  if (!id) {
    body.proprietaire = uid();
    if (!body.slug) body.slug = slugify(String(body.nom ?? ""));
  }
  const r = await avecRetry(() => (id ? pb.collection("hist_univers").update(id, body) : pb.collection("hist_univers").create({ source: "app", ...body, ...INSTALLATION.universDuCompte(pb.authStore.record) })));
  if (!id) await ajouterAMesUnivers(r.id);
  return r as unknown as Univers;
}

export async function deleteUnivers(id: string) {
  const fiches = await listFiches(id);
  for (const f of fiches) await pb.collection("hist_fiches").delete(f.id);
  await pb.collection("hist_univers").delete(id);
}

export async function listFiches(univers: string): Promise<Fiche[]> {
  return (await pb.collection("hist_fiches").getFullList({ filter: pb.filter("univers = {:u}", { u: univers }), sort: "nom" })) as unknown as Fiche[];
}

export async function getFiche(id: string): Promise<Fiche> {
  return (await pb.collection("hist_fiches").getOne(id)) as unknown as Fiche;
}

/** Message d'erreur PocketBase lisible : ajoute le détail par champ (« image : ... »). */
export function messageErreur(e: any, defaut = "Erreur"): string {
  const champs = e?.response?.data && typeof e.response.data === "object" ? e.response.data : {};
  const details = Object.entries(champs)
    .map(([k, v]: [string, any]) => `${k} : ${v?.message ?? v}`)
    .join(" · ");
  const base = e?.message || defaut;
  return details ? `${base} (${details})` : base;
}

/** Réduit une image (côté téléphone) : JPEG, 1600 px au plus. Garde l'original si le navigateur ne sait pas la lire. */
export async function reduireImage(file: File, max = 1600): Promise<File> {
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, max / Math.max(bmp.width, bmp.height));
    if (scale === 1 && file.size < 2_000_000 && /jpe?g|png|webp/.test(file.type)) return file;
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * scale);
    c.height = Math.round(bmp.height * scale);
    c.getContext("2d")!.drawImage(bmp, 0, 0, c.width, c.height);
    const blob: Blob | null = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.88));
    if (!blob) return file;
    return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", { type: "image/jpeg" });
  } catch {
    return file;
  }
}

/** Enregistre une fiche ; `image` : nouveau fichier, `null` pour l'effacer, absent pour la garder. */
export async function saveFiche(data: Partial<Fiche>, id?: string, image?: File | null): Promise<Fiche> {
  const form = new FormData();
  const body: Record<string, string> = id ? {} : { proprietaire: uid() };
  for (const [k, v] of Object.entries(data)) if (!["id", "image", "proprietaire"].includes(k) && v != null) body[k] = String(v);
  if (!id && !body.slug) body.slug = slugify(body.nom ?? "");
  for (const [k, v] of Object.entries(body)) form.append(k, v);
  if (image) form.append("image", await reduireImage(image));
  if (image === null) form.append("image", "");
  const r = await avecRetry(() => (id ? pb.collection("hist_fiches").update(id, form) : pb.collection("hist_fiches").create(form)));
  return r as unknown as Fiche;
}

export async function deleteFiche(id: string) {
  await pb.collection("hist_fiches").delete(id);
}

// ── Univers d'exemple (src/data/exemples.json) ─────────────────────────────────
type Exemple = (typeof EXEMPLES)[number];
export const UNIVERS_EXEMPLES: Exemple[] = EXEMPLES;

/** Ajoute un univers d'exemple. S'il existe déjà (même slug, créé par n'importe quel compte),
 *  il est seulement ajouté à ma liste : on ne recrée rien et on ne touche pas aux fiches modifiées. */
export async function importerExemple(t: Exemple, existants: Univers[]): Promise<{ univers: Univers; ajoutees: number }> {
  const deja_la = existants.find((x) => x.slug === t.slug);
  if (deja_la) {
    await ajouterAMesUnivers(deja_la.id);
    return { univers: deja_la, ajoutees: 0 };
  }
  const u = await saveUnivers({
    slug: t.slug, nom: t.nom, heros: t.heros, public: t.public, style_image: t.style_image,
    description: t.description, style_en: t.style_en, source: INSTALLATION.sourceExemples,
  });
  const deja = new Set((await listFiches(u.id)).map((f) => `${f.type}/${f.slug}`));
  let ajoutees = 0;
  for (const f of t.fiches) {
    if (deja.has(`${f.type}/${f.slug}`)) continue;
    await saveFiche({ ...f, type: f.type as FicheType, univers: u.id });
    ajoutees++;
    await pause(300); // rester sous la limite de PocketBase (environ 20 créations toutes les 5 s)
  }
  return { univers: u, ajoutees };
}

/** Usage d'un objet dans les histoires : champ « usage », sinon proposé d'après le rôle (mêmes mots que le conteur). */
export function usageObjet(f: { usage?: string; role?: string }): "objet" | "jauge" {
  if (f.usage === "objet" || f.usage === "jauge") return f.usage;
  return /jauge|compteur|barre|points? de|niveau de/i.test(f.role || "") ? "jauge" : "objet";
}
