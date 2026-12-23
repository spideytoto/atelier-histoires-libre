import { pb } from "./pb";

// ── Store Telmi sur GitHub (relayé par le conteur sur /conteur/store) ─────────
export interface PackStore {
  uuid: string;
  title: string;
  description: string;
  age: number;
  version: string;
  category: string;
  thumbs: { small: string; medium: string };
  download: string;
  created_at: string;
  updated_at: string;
}
export interface EtatStore { store: PackStore[]; corbeille: PackStore[]; admin: boolean; depot: string; nom: string }
export interface Depot { repo: string; nom: string; admin: boolean }

async function appel<T>(chemin: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/conteur/store${chemin}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init.headers || {}), Authorization: pb.authStore.token },
  });
  let data: any = {};
  try { data = await res.json(); } catch { /* pas du JSON */ }
  if (!res.ok) throw new Error(data.error || `Le store ne répond pas (${res.status})`);
  return data as T;
}

const q = (depot: string) => (depot ? `?depot=${encodeURIComponent(depot)}` : "");

/** Stores possibles (variable STORES du conteur) et ceux que ce compte gère. */
let cacheDepots: Promise<Depot[]> | null = null;
export const lireDepots = () => (cacheDepots ??= appel<{ depots: Depot[] }>("/depots").then((r) => r.depots).catch((e) => { cacheDepots = null; throw e; }));
/** Le store d'un univers (vide = le premier de la liste). */
export const depotDe = (depots: Depot[], store?: string) => depots.find((d) => d.repo === store) ?? depots[0];

export const lireStore = (depot = "") => appel<EtatStore>(q(depot));
/** Publie sur le store choisi dans l'univers de l'histoire. */
export const publierHistoire = (histoire: string) =>
  appel<{ pack: PackStore; depot: string; nom: string }>("/publier", { method: "POST", body: JSON.stringify({ histoire }) });
export const envoyerZip = (depot: string, zip: File) =>
  appel<{ pack: PackStore }>(`/envoyer${q(depot)}`, { method: "POST", body: zip, headers: { "Content-Type": "application/zip" } });
export const modifierPack = (depot: string, uuid: string, champs: Partial<Pick<PackStore, "title" | "description" | "category" | "age">>) =>
  appel<{ pack: PackStore }>(`/modifier${q(depot)}`, { method: "POST", body: JSON.stringify({ uuid, ...champs }) });
export const retirer = (depot: string, uuids: string[]) => appel<{ n: number }>(`/retirer${q(depot)}`, { method: "POST", body: JSON.stringify({ uuids }) });
export const remettre = (depot: string, uuids: string[]) => appel<{ n: number }>(`/remettre${q(depot)}`, { method: "POST", body: JSON.stringify({ uuids }) });
export const supprimer = (depot: string, uuids: string[]) => appel<{ n: number }>(`/supprimer${q(depot)}`, { method: "POST", body: JSON.stringify({ uuids }) });
