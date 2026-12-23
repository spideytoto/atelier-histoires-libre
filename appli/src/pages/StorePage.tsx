import { FormEvent, useEffect, useRef, useState } from "react";
import { Download, Loader2, Pencil, RotateCcw, Trash2, Undo2, Upload } from "lucide-react";
import { Button, Card, Input, Label } from "../components/ui";
import { Depot, EtatStore, PackStore, envoyerZip, lireDepots, lireStore, modifierPack, remettre, retirer, supprimer } from "../lib/store";
import { cn } from "../lib/utils";

const date = (s: string) => (s ? new Date(s).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" }) : "");

function Modifier({ depot, p, onFini }: { depot: string; p: PackStore; onFini: (ok: boolean) => void }) {
  const [v, setV] = useState({ title: p.title, description: p.description, category: p.category, age: p.age });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const envoyer = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr("");
    try { await modifierPack(depot, p.uuid, v); onFini(true); } catch (x: any) { setErr(x?.message || String(x)); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={envoyer} className="space-y-2 border-t p-3">
      <div className="space-y-1"><Label htmlFor={`t-${p.uuid}`}>Titre</Label><Input id={`t-${p.uuid}`} value={v.title} onChange={(e) => setV({ ...v, title: e.target.value })} /></div>
      <div className="space-y-1"><Label htmlFor={`d-${p.uuid}`}>Description</Label>
        <textarea id={`d-${p.uuid}`} rows={3} value={v.description} onChange={(e) => setV({ ...v, description: e.target.value })} className="w-full rounded-lg border border-input bg-card p-2 text-sm" /></div>
      <div className="grid grid-cols-2 gap-2">
        <div className="space-y-1"><Label htmlFor={`c-${p.uuid}`}>Catégorie</Label><Input id={`c-${p.uuid}`} value={v.category} onChange={(e) => setV({ ...v, category: e.target.value })} /></div>
        <div className="space-y-1"><Label htmlFor={`a-${p.uuid}`}>Âge</Label><Input id={`a-${p.uuid}`} type="number" min={2} max={18} value={v.age} onChange={(e) => setV({ ...v, age: Number(e.target.value) || p.age })} /></div>
      </div>
      <p className="text-xs text-muted-foreground">Change la fiche du store, pas le contenu du zip.</p>
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
      <div className="grid grid-cols-2 gap-2">
        <Button type="button" variant="outline" onClick={() => onFini(false)}>Annuler</Button>
        <Button type="submit" disabled={busy}>{busy ? "Envoi…" : "Enregistrer"}</Button>
      </div>
    </form>
  );
}

function Carte({ depot, p, admin, choisi, onChoix, onModifie }: { depot: string; p: PackStore; admin: boolean; choisi: boolean; onChoix: () => void; onModifie: () => void }) {
  const [edit, setEdit] = useState(false);
  return (
    <Card className={cn("overflow-hidden", choisi && "ring-2 ring-primary")}>
      <div className="flex items-center gap-3 p-2">
        {admin && <input type="checkbox" checked={choisi} onChange={onChoix} aria-label={`Choisir ${p.title}`} className="h-5 w-5 shrink-0 accent-[hsl(var(--primary))]" />}
        {p.thumbs?.small
          ? <img src={p.thumbs.small} alt="" className="h-16 w-16 shrink-0 rounded-lg bg-secondary object-cover" loading="lazy"
              onError={(e) => { (e.target as HTMLImageElement).style.visibility = "hidden"; }} />
          : <div className="h-16 w-16 shrink-0 rounded-lg bg-secondary" />}
        <button type="button" className="min-w-0 flex-1 text-left" onClick={admin ? onChoix : undefined}>
          <p className="font-bold leading-tight">{p.title}</p>
          <p className="text-xs text-muted-foreground">{p.age}+ · {p.category} · version {p.version} · {date(p.updated_at)}</p>
        </button>
        {p.download && (
          <a href={p.download} download rel="noopener" title="Télécharger le pack (zip, à glisser dans Telmi Sync)" aria-label={`Télécharger ${p.title}`}
            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-md text-foreground hover:bg-secondary">
            <Download className="h-4 w-4" />
          </a>
        )}
        {admin && <Button size="icon" variant="ghost" onClick={() => setEdit((x) => !x)} aria-label={`Modifier ${p.title}`}><Pencil className="h-4 w-4" /></Button>}
      </div>
      {edit && <Modifier depot={depot} p={p} onFini={(ok) => { setEdit(false); if (ok) onModifie(); }} />}
    </Card>
  );
}

export default function StorePage() {
  const [etat, setEtat] = useState<EtatStore | null>(null);
  const [depots, setDepots] = useState<Depot[]>([]);
  const [depot, setDepotState] = useState(() => sessionStorage.getItem("store-depot") || "");
  const setDepot = (d: string) => { sessionStorage.setItem("store-depot", d); setDepotState(d); setEtat(null); setChoix([]); setMsg(""); setErr(""); };
  const [onglet, setOnglet] = useState<"store" | "corbeille">("store");
  const [choix, setChoix] = useState<string[]>([]);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const fichier = useRef<HTMLInputElement>(null);

  const charger = async () => {
    try { setEtat(await lireStore(depot)); } catch (e: any) { setErr(e?.message || String(e)); }
  };
  useEffect(() => { lireDepots().then(setDepots).catch(() => undefined); }, []);
  useEffect(() => { charger(); }, [depot]); // eslint-disable-line react-hooks/exhaustive-deps

  const agir = async (libelle: string, fn: () => Promise<unknown>, fini: string) => {
    setBusy(libelle); setErr(""); setMsg("");
    try { await fn(); setChoix([]); await charger(); setMsg(fini); } catch (e: any) { setErr(e?.message || String(e)); } finally { setBusy(""); }
  };

  const choixStore = depots.length > 1 && (
    <div role="tablist" aria-label="Store" className="flex flex-wrap gap-1">
      {depots.map((d) => {
        const actif = d.repo === (etat?.depot || depot || depots[0]?.repo);
        return (
          <button key={d.repo} role="tab" aria-selected={actif} onClick={() => setDepot(d.repo)}
            className={cn("rounded-full border px-3 py-1 text-sm font-semibold", actif ? "border-primary bg-primary text-primary-foreground" : "border-input text-muted-foreground")}>
            {d.nom}
          </button>
        );
      })}
    </div>
  );

  if (!etat) return <div className="space-y-3">{choixStore}{err ? <p role="alert" className="text-sm text-destructive">{err}</p> : <p className="text-sm text-muted-foreground">Lecture du store…</p>}</div>;
  const liste = onglet === "store" ? etat.store : etat.corbeille;
  const tri = [...liste].sort((a, b) => a.title.localeCompare(b.title, "fr", { numeric: true }));
  const basculer = (u: string) => setChoix((c) => (c.includes(u) ? c.filter((x) => x !== u) : [...c, u]));
  const nb = choix.length;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-extrabold">Store Telmi{depots.length > 1 ? ` : ${etat.nom}` : ""}</h1>
        <p className="text-sm text-muted-foreground">
          Les histoires que Telmi Sync propose (dépôt <a className="underline" href={`https://github.com/${etat.depot}`} target="_blank" rel="noreferrer">{etat.depot}</a>).
          {!etat.admin && " Lecture seule : tu ne gères pas ce store."}
        </p>
      </div>

      {choixStore}

      <div role="tablist" className="grid grid-cols-2 gap-1 rounded-xl bg-muted p-1">
        {(["store", "corbeille"] as const).map((o) => (
          <button key={o} role="tab" aria-selected={onglet === o} onClick={() => { setOnglet(o); setChoix([]); }}
            className={cn("rounded-lg py-1.5 text-sm font-semibold", onglet === o ? "bg-card text-primary shadow-sm" : "text-muted-foreground")}>
            {o === "store" ? `Sur le store (${etat.store.length})` : `Corbeille (${etat.corbeille.length})`}
          </button>
        ))}
      </div>

      {busy && <p role="status" className="flex items-center gap-2 text-sm"><Loader2 className="h-4 w-4 animate-spin text-primary" />{busy}</p>}
      {err && <p role="alert" className="rounded-lg bg-destructive/10 p-2 text-sm text-destructive">{err}</p>}
      {msg && <p className="text-sm text-success">{msg}</p>}

      {etat.admin && nb > 0 && (
        <div className="sticky top-14 z-[5] grid grid-cols-1 gap-2 rounded-xl bg-background/95 py-1">
          {onglet === "store" ? (
            <Button variant="outline" disabled={!!busy} onClick={() => agir("Retrait…", () => retirer(etat.depot, choix), `${nb} histoire(s) mise(s) à la corbeille.`)}>
              <Trash2 className="h-4 w-4" />Mettre à la corbeille ({nb})
            </Button>
          ) : (
            <div className="grid grid-cols-2 gap-2">
              <Button disabled={!!busy} onClick={() => agir("Retour sur le store…", () => remettre(etat.depot, choix), `${nb} histoire(s) remise(s) sur le store.`)}>
                <Undo2 className="h-4 w-4" />Remettre ({nb})
              </Button>
              <Button variant="destructive" disabled={!!busy} onClick={() => {
                if (!window.confirm(`Supprimer définitivement ${nb} histoire(s) ? Le zip (release GitHub) et la miniature seront effacés.`)) return;
                agir("Suppression…", () => supprimer(etat.depot, choix), `${nb} histoire(s) supprimée(s).`);
              }}>
                <Trash2 className="h-4 w-4" />Supprimer ({nb})
              </Button>
            </div>
          )}
        </div>
      )}

      <div className="space-y-2">
        {tri.map((p) => (
          <Carte key={p.uuid} depot={etat.depot} p={p} admin={etat.admin} choisi={choix.includes(p.uuid)} onChoix={() => basculer(p.uuid)}
            onModifie={() => { setMsg("Fiche du store modifiée."); charger(); }} />
        ))}
        {!tri.length && <p className="text-sm text-muted-foreground">{onglet === "store" ? "Aucune histoire sur le store." : "La corbeille est vide."}</p>}
      </div>

      {etat.admin && onglet === "store" && (
        <Card className="space-y-2 p-3 text-sm">
          <p className="font-semibold">Ajouter ou remplacer un zip venu du PC</p>
          <p className="text-muted-foreground">Un pack déjà publié (même identifiant) est remplacé et passe à la version suivante : Telmi Sync propose la mise à jour.</p>
          <input ref={fichier} type="file" accept=".zip,application/zip" className="hidden" onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) agir(`Envoi de ${f.name} (${Math.round(f.size / 1e6)} Mo)…`, () => envoyerZip(etat.depot, f), `${f.name} publié.`);
          }} />
          <Button variant="outline" className="w-full" disabled={!!busy} onClick={() => fichier.current?.click()}><Upload className="h-4 w-4" />Choisir un zip</Button>
        </Card>
      )}
      <Button variant="ghost" className="w-full" onClick={() => charger()} disabled={!!busy}><RotateCcw className="h-4 w-4" />Actualiser</Button>
      <p className="text-xs text-muted-foreground">Telmi Sync peut mettre jusqu'à 5 minutes à voir un changement (cache de GitHub).</p>
    </div>
  );
}
