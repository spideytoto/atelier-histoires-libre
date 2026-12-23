import { FormEvent, useEffect, useState } from "react";
import { BookOpen, EyeOff, Gem, Languages, Loader2, MapPin, Pencil, Plus, Trash2, Users } from "lucide-react";
import { Button, Card, Input, Label } from "../components/ui";
import { Fiche, FicheType, TYPES, Univers, currentUser, retirerDeMesUnivers, deleteUnivers, fileUrl, saveCouvertureUnivers, getUnivers, listFiches, saveUnivers } from "../lib/pb";
import { go } from "../lib/route";
import { traduireStyle } from "../lib/images";
import { Histoire, creerHistoire, listHistoires } from "../lib/histoires";
import { Depot, lireDepots } from "../lib/store";
import { cn } from "../lib/utils";

const ONGLETS = [
  { key: "personnage", label: "Personnages", Icon: Users },
  { key: "lieu", label: "Lieux", Icon: MapPin },
  { key: "objet", label: "Objets", Icon: Gem },
  { key: "histoires", label: "Histoires", Icon: BookOpen },
] as const;

function FicheCard({ f }: { f: Fiche }) {
  return (
    <button type="button" onClick={() => go(`/u/${f.univers}/f/${f.id}`)} className="text-left">
      <Card className="relative overflow-hidden transition-colors active:bg-accent">
        {f.image_job && <span className="absolute right-1 top-1 rounded-full bg-card/90 px-2 py-0.5 text-xs" title="Image en cours de génération">⏳</span>}
        {f.image ? (
          <img src={fileUrl({ ...f, collectionName: "hist_fiches" }, "image", "300x300")} alt="" className="aspect-square w-full object-cover" />
        ) : (
          <div className="flex aspect-square w-full items-center justify-center bg-secondary text-4xl font-extrabold text-primary/70">
            {f.nom.slice(0, 1)}
          </div>
        )}
        <div className="p-2">
          <p className="truncate text-sm font-bold">{f.nom}</p>
          {f.role && <p className="truncate text-xs text-muted-foreground">{f.role}</p>}
        </div>
      </Card>
    </button>
  );
}

function Histoires({ u }: { u: Univers }) {
  const [liste, setListe] = useState<Histoire[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { listHistoires(u.id).then(setListe).catch((e) => setErr(e?.message || "Chargement impossible")); }, [u.id]);
  const nouvelle = async () => {
    try {
      const age = parseInt(u.public, 10);
      const h = await creerHistoire(u.id, Number.isFinite(age) ? age : 6);
      go(`/u/${u.id}/h/${h.id}`);
    } catch (e: any) { setErr(e?.message || "Création impossible"); }
  };
  return (
    <div className="space-y-3">
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
      {liste === null && !err && <p className="text-sm text-muted-foreground">Chargement…</p>}
      {liste?.map((h) => (
        <button key={h.id} type="button" onClick={() => go(`/u/${u.id}/h/${h.id}`)} className="block w-full text-left">
          <Card className="flex items-center gap-3 p-2 transition-colors active:bg-accent">
            {h.couverture
              ? <img src={fileUrl(h, "couverture", "160x160")} alt="" className="h-16 w-16 rounded-lg object-cover" />
              : <div className="flex h-16 w-16 items-center justify-center rounded-lg bg-secondary"><BookOpen className="h-6 w-6 text-primary/70" /></div>}
            <div className="min-w-0 flex-1">
              <p className="truncate font-bold">{h.titre || "Sans titre"}</p>
              <p className="truncate text-xs text-muted-foreground">{h.travail ? `⏳ ${h.travail}` : h.pack ? "📦 Pack prêt" : h.plan ? "Plan prêt" : h.idee || "À commencer"}</p>
            </div>
          </Card>
        </button>
      ))}
      {liste?.length === 0 && <p className="text-sm text-muted-foreground">Aucune histoire pour l'instant. Le conteur propose un plan à partir de ton idée et des fiches choisies, puis écrit les scènes.</p>}
      <Button className="w-full" onClick={nouvelle}><Plus className="h-4 w-4" />Nouvelle histoire</Button>
    </div>
  );
}

function EditUnivers({ u, onSaved, onCancel, onImage }: { u: Univers; onSaved: (u: Univers) => void; onCancel: () => void; onImage: (u: Univers) => void }) {
  const [couv, setCouv] = useState(u.couverture ? fileUrl({ ...u, collectionName: "hist_univers" }, "couverture", "160x160") : "");
  const [v, setV] = useState({ nom: u.nom, heros: u.heros, public: u.public, style_image: u.style_image, description: u.description, style_en: u.style_en, store: u.store ?? "", style_fiches: u.style_fiches ?? "", style_fiches_en: u.style_fiches_en ?? "" });
  const [tradFiches, setTradFiches] = useState(false);
  const [depots, setDepots] = useState<Depot[]>([]);
  useEffect(() => { lireDepots().then(setDepots).catch(() => undefined); }, []);
  const [busy, setBusy] = useState(false);
  const [traduction, setTraduction] = useState(false);
  const [errT, setErrT] = useState("");
  const set = (k: keyof typeof v) => (e: { target: { value: string } }) => setV({ ...v, [k]: e.target.value });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try { onSaved(await saveUnivers(v, u.id)); } finally { setBusy(false); }
  };
  return (
    <Card className="p-4">
      <form onSubmit={submit} className="space-y-3">
        <div className="flex items-center gap-3">
          {couv
            ? <img src={couv} alt="" className="h-16 w-16 rounded-lg object-cover" />
            : <div className="flex h-16 w-16 items-center justify-center rounded-lg bg-secondary text-2xl font-extrabold text-primary">{u.nom.slice(0, 1)}</div>}
          <div className="flex-1 space-y-1">
            <Label htmlFor="e-couv">Image de l'univers (vignette de la liste)</Label>
            <input id="e-couv" type="file" accept="image/*" className="block w-full text-sm" disabled={busy}
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                setBusy(true);
                try { const n = await saveCouvertureUnivers(u.id, file); setCouv(fileUrl(n, "couverture", "160x160")); onImage(n); }
                finally { setBusy(false); }
              }} />
          </div>
        </div>
        <div className="space-y-1"><Label htmlFor="e-nom">Nom</Label><Input id="e-nom" value={v.nom} onChange={set("nom")} required /></div>
        <div className="space-y-1"><Label htmlFor="e-heros">Héros ou héroïne</Label><Input id="e-heros" value={v.heros} onChange={set("heros")} /></div>
        <div className="space-y-1"><Label htmlFor="e-pub">Pour qui (âge)</Label><Input id="e-pub" value={v.public} onChange={set("public")} /></div>
        <div className="space-y-1"><Label htmlFor="e-style">Style d'image (en français)</Label>
          <textarea id="e-style" value={v.style_image} onChange={set("style_image")} rows={3} className="w-full rounded-lg border border-input bg-card p-2 text-sm"
            placeholder="film d'animation 3D, lumière dorée de fin de journée, textures détaillées (laine, cuir, bois), tons orange et bleu-vert…" /></div>
        <div className="space-y-1"><Label htmlFor="e-desc">Description, ton</Label>
          <textarea id="e-desc" value={v.description} onChange={set("description")} rows={3} className="w-full rounded-lg border border-input bg-card p-2 text-sm" /></div>
        <div className="space-y-1">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="e-sen">Style pour le modèle d'image (anglais)</Label>
            <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={busy || traduction || !v.style_image.trim()}
              onClick={async () => {
                setTraduction(true); setErrT("");
                try { setV((x) => ({ ...x, style_en: "" })); const en = await traduireStyle(v.style_image); setV((x) => ({ ...x, style_en: en })); }
                catch (e: any) { setErrT(e?.message || String(e)); } finally { setTraduction(false); }
              }}>
              {traduction ? <Loader2 className="h-4 w-4 animate-spin" /> : <Languages className="h-4 w-4" />}Traduire le style
            </Button>
          </div>
          {traduction && <p className="text-xs text-muted-foreground">Le modèle traduit (jusqu'à 3 min s'il se réveille)…</p>}
          {errT && <p role="alert" className="text-xs text-destructive">{errT}</p>}
          <textarea id="e-sen" value={v.style_en} onChange={set("style_en")} rows={3} className="w-full rounded-lg border border-input bg-card p-2 text-sm" /></div>
        <div className="space-y-1">
          <Label htmlFor="e-sfi">Style des fiches personnages et objets (français, facultatif)</Label>
          <textarea id="e-sfi" value={v.style_fiches} onChange={set("style_fiches")} rows={2} className="w-full rounded-lg border border-input bg-card p-2 text-sm"
            placeholder="Vide = le style d'image ci-dessus. Ex. : film d'animation 3D (le rendu seulement : pas de lumière, de décor ni de matières, pour garder le fond uni)" />
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="e-sfe">Style des fiches (anglais)</Label>
            <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={busy || tradFiches || !v.style_fiches.trim()}
              onClick={async () => {
                setTradFiches(true); setErrT("");
                try { const en = await traduireStyle(v.style_fiches); setV((x) => ({ ...x, style_fiches_en: en })); }
                catch (e: any) { setErrT(e?.message || String(e)); } finally { setTradFiches(false); }
              }}>
              {tradFiches ? <Loader2 className="h-4 w-4 animate-spin" /> : <Languages className="h-4 w-4" />}Traduire
            </Button>
          </div>
          <textarea id="e-sfe" value={v.style_fiches_en} onChange={set("style_fiches_en")} rows={2} className="w-full rounded-lg border border-input bg-card p-2 text-sm" />
          <p className="text-xs text-muted-foreground">Utilisé à la place du style d'image pour les portraits de personnages et les icônes d'objets. Les lieux et les scènes gardent le style complet.</p>
        </div>
        {depots.length > 1 && (
          <div className="space-y-1"><Label htmlFor="e-store">Store Telmi où publier ses histoires</Label>
            <select id="e-store" value={v.store || depots[0].repo} onChange={set("store")} className="h-10 w-full rounded-lg border border-input bg-card px-2 text-sm">
              {depots.map((d) => <option key={d.repo} value={d.repo}>{d.nom}</option>)}
            </select>
          </div>
        )}
        <div className="grid grid-cols-2 gap-2">
          <Button type="button" variant="outline" onClick={onCancel}>Annuler</Button>
          <Button type="submit" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer"}</Button>
        </div>
      </form>
    </Card>
  );
}

export default function UniversPage({ id, onglet }: { id: string; onglet?: string }) {
  const [u, setU] = useState<Univers | null>(null);
  const [fiches, setFiches] = useState<Fiche[] | null>(null);
  const [err, setErr] = useState("");
  const [edit, setEdit] = useState(false);
  const tab = (ONGLETS.find((o) => o.key === onglet)?.key ?? "personnage") as FicheType | "histoires";
  // Onglet retenu : la flèche retour d'une fiche y revient (au lieu du premier onglet)
  useEffect(() => { sessionStorage.setItem(`onglet-${id}`, tab); }, [id, tab]);

  useEffect(() => {
    getUnivers(id).then(setU).catch((e) => setErr(e?.message || "Univers introuvable"));
    listFiches(id).then(setFiches).catch((e) => setErr(e?.message || "Chargement impossible"));
  }, [id]);

  if (err) return <p role="alert" className="text-sm text-destructive">{err}</p>;
  if (!u) return <p className="text-sm text-muted-foreground">Chargement…</p>;

  const retirer = async () => {
    await retirerDeMesUnivers(u.id);
    go("/");
  };

  const createur = u.proprietaire === currentUser()?.id;
  const supprimer = async () => {
    if (!window.confirm(`Supprimer « ${u.nom} » et toutes ses fiches POUR TOUS LES COMPTES ?\n\nPour seulement le cacher chez toi, utilise plutôt « Retirer de mes univers ».`)) return;
    await deleteUnivers(u.id);
    go("/");
  };

  const liste = (fiches ?? []).filter((f) => f.type === tab);
  return (
    <div className="space-y-4">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-extrabold">{u.nom}</h1>
          <p className="line-clamp-2 text-sm text-muted-foreground">{[u.heros, u.public, u.style_image].filter(Boolean).join(" · ")}</p>
          {u.description && <p className="mt-1 text-sm">{u.description}</p>}
        </div>
        <Button size="icon" variant="ghost" onClick={() => setEdit((v) => !v)} aria-label="Modifier l'univers"><Pencil className="h-4 w-4" /></Button>
        <Button size="icon" variant="ghost" onClick={retirer} aria-label="Retirer de mes univers" title="Retirer de mes univers (reste disponible pour les autres)"><EyeOff className="h-4 w-4" /></Button>
        {createur && <Button size="icon" variant="ghost" onClick={supprimer} aria-label="Supprimer l'univers pour tout le monde" title="Supprimer pour tout le monde"><Trash2 className="h-4 w-4" /></Button>}
      </div>
      {edit && <EditUnivers u={u} onSaved={(n) => { setU(n); setEdit(false); }} onCancel={() => setEdit(false)} onImage={setU} />}

      <div role="tablist" className="grid grid-cols-4 gap-1 rounded-xl bg-muted p-1">
        {ONGLETS.map(({ key, label, Icon }) => (
          <button key={key} role="tab" aria-selected={tab === key} onClick={() => go(`/u/${id}/${key}`)}
            className={cn("flex min-w-0 flex-col items-center justify-center gap-0.5 rounded-lg px-1 py-1.5 text-[11px] font-semibold sm:flex-row sm:gap-1 sm:text-sm", tab === key ? "bg-card shadow-sm text-primary" : "text-muted-foreground")}>
            <Icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{label}{key !== "histoires" && fiches && <span className="ml-1 opacity-70">{fiches.filter((f) => f.type === key).length}</span>}</span>
          </button>
        ))}
      </div>

      {tab === "histoires" ? (
        <Histoires u={u} />
      ) : (
        <>
          {fiches === null && <p className="text-sm text-muted-foreground">Chargement…</p>}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {liste.map((f) => <FicheCard key={f.id} f={f} />)}
          </div>
          {fiches && liste.length === 0 && <p className="text-sm text-muted-foreground">{TYPES[tab].aucun} pour l'instant.</p>}
          <Button variant="outline" className="w-full" onClick={() => go(`/u/${id}/nouveau/${tab}`)}>
            <Plus className="h-4 w-4" />{TYPES[tab].nouveau}
          </Button>
        </>
      )}
    </div>
  );
}
