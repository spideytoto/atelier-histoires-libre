import React, { FormEvent, useEffect, useState } from "react";
import { ChevronRight, Download, Plus } from "lucide-react";
import { Button, Card, Input, Label } from "../components/ui";
import { UNIVERS_EXEMPLES, Univers, ajouterAMesUnivers, fileUrl, importerExemple, listMesUnivers, listUnivers, messageErreur, saveUnivers, estAdmin } from "../lib/pb";
import { lireMoteurs } from "../lib/moteurs";
import { go } from "../lib/route";

function NouvelUnivers({ onDone }: { onDone: (u: Univers) => void }) {
  const [nom, setNom] = useState("");
  const [heros, setHeros] = useState("");
  const [age, setAge] = useState("");
  const [style, setStyle] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      onDone(await saveUnivers({ nom: nom.trim(), heros: heros.trim(), public: age.trim(), style_image: style.trim() }));
    } catch (e: any) {
      setErr(e?.message || "Création impossible");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card className="p-4">
      <form onSubmit={submit} className="space-y-3">
        <h2 className="font-bold">Nouvel univers</h2>
        <div className="space-y-1"><Label htmlFor="u-nom">Nom</Label><Input id="u-nom" value={nom} onChange={(e) => setNom(e.target.value)} required placeholder="La forêt des lucioles" /></div>
        <div className="space-y-1"><Label htmlFor="u-heros">Héros ou héroïne</Label><Input id="u-heros" value={heros} onChange={(e) => setHeros(e.target.value)} placeholder="Ardoise" /></div>
        <div className="space-y-1"><Label htmlFor="u-age">Pour qui (âge)</Label><Input id="u-age" value={age} onChange={(e) => setAge(e.target.value)} placeholder="8 ans" /></div>
        <div className="space-y-1"><Label htmlFor="u-style">Style d'image</Label><Input id="u-style" value={style} onChange={(e) => setStyle(e.target.value)} placeholder="aquarelle, manga coloré, film 3D…" /></div>
        {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
        <Button type="submit" disabled={busy || !nom.trim()} className="w-full">{busy ? "Création…" : "Créer l'univers"}</Button>
      </form>
    </Card>
  );
}

function CarteUnivers({ u, action }: { u: Univers; action?: React.ReactNode }) {
  const corps = (
    <Card className="flex items-center gap-3 p-3 transition-colors active:bg-accent">
      {u.couverture ? (
        <img src={fileUrl(u, "couverture", "160x160")} alt="" className="h-16 w-16 rounded-lg object-cover" />
      ) : (
        <div className="flex h-16 w-16 items-center justify-center rounded-lg bg-secondary text-2xl font-extrabold text-primary">{u.nom.slice(0, 1)}</div>
      )}
      <div className="min-w-0 flex-1">
        <h2 className="text-lg font-bold">{u.nom}</h2>
        <p className="line-clamp-2 text-sm text-muted-foreground">{[u.heros, u.public, u.style_image].filter(Boolean).join(" · ")}</p>
      </div>
      {action ?? <ChevronRight className="h-5 w-5 shrink-0 text-muted-foreground" />}
    </Card>
  );
  return action ? corps : (
    <button type="button" onClick={() => go(`/u/${u.id}`)} className="w-full text-left">{corps}</button>
  );
}

function Ajouter({ autres, tous, onChange }: { autres: Univers[]; tous: Univers[]; onChange: () => void }) {
  const aImporter = UNIVERS_EXEMPLES.filter((t) => !tous.some((u) => u.slug === t.slug));
  const [coches, setCoches] = useState<string[]>([]);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [creer, setCreer] = useState(false);

  const ajouter = async (u: Univers) => {
    setBusy(u.id);
    try { await ajouterAMesUnivers(u.id); onChange(); } catch (e: any) { setMsg(messageErreur(e)); } finally { setBusy(""); }
  };
  const importer = async () => {
    setBusy("import");
    setMsg("");
    try {
      const lignes: string[] = [];
      for (const t of aImporter.filter((x) => coches.includes(x.slug))) {
        const { ajoutees } = await importerExemple(t, await listUnivers());
        lignes.push(`${t.nom} : ${ajoutees} fiche${ajoutees > 1 ? "s" : ""}`);
      }
      setMsg("Importé · " + lignes.join(" · "));
      setCoches([]);
      onChange();
    } catch (e: any) {
      setMsg("Import interrompu : " + messageErreur(e) + ". Relance-le : il reprend là où il s'est arrêté.");
      onChange();
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="space-y-4 rounded-xl border border-dashed p-3">
      <section className="space-y-2">
        <h3 className="text-sm font-bold">Univers créés par les autres comptes</h3>
        {autres.length === 0 && <p className="text-sm text-muted-foreground">Aucun autre univers pour l'instant.</p>}
        {autres.map((u) => (
          <CarteUnivers key={u.id} u={u} action={
            <Button size="md" variant="outline" disabled={busy === u.id} onClick={() => ajouter(u)}><Plus className="h-4 w-4" />Ajouter</Button>
          } />
        ))}
      </section>
      {aImporter.length > 0 && (
        <section className="space-y-2">
          <h3 className="text-sm font-bold">Univers d'exemple</h3>
          {aImporter.map((t) => (
            <label key={t.slug} className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 accent-[hsl(var(--primary))]" checked={coches.includes(t.slug)}
                onChange={(e) => setCoches((c) => (e.target.checked ? [...c, t.slug] : c.filter((x) => x !== t.slug)))} />
              <span><b>{t.nom}</b> · {t.fiches.length} fiches</span>
            </label>
          ))}
          <Button variant="outline" className="w-full" disabled={!coches.length || busy === "import"} onClick={importer}>
            <Download className="h-4 w-4" />{busy === "import" ? "Import…" : "Importer la sélection"}
          </Button>
        </section>
      )}
      {msg && <p className="text-sm text-muted-foreground">{msg}</p>}
      <Button variant="outline" className="w-full" onClick={() => setCreer((v) => !v)}><Plus className="h-4 w-4" />Créer un nouvel univers</Button>
      {creer && <NouvelUnivers onDone={(u) => go(`/u/${u.id}`)} />}
    </div>
  );
}

/** Rappel pour l'administrateur tant qu'un moteur n'a pas de modèle. */
function RappelMoteurs() {
  const [texte, setTexte] = useState("");
  useEffect(() => {
    if (!estAdmin()) return;
    lireMoteurs().then((e) => {
      const manque = (["texte", "images"] as const).filter((t) => !e.choix[t] && !e.externes[t]);
      if (e.travail?.etat === "cours") setTexte(`Téléchargement de ${e.travail.nom} en cours.`);
      else if (manque.length === 2) setTexte("Il reste à installer les modèles qui écrivent et dessinent.");
      else if (manque[0] === "texte") setTexte("Il reste à installer le modèle qui écrit les histoires.");
      else if (manque[0] === "images" && e.machine.conseil.images) setTexte("Il reste à installer le modèle qui dessine.");
    }).catch(() => undefined);
  }, []);
  if (!texte) return null;
  return (
    <Card className="flex items-center gap-3 border-primary p-3">
      <p className="flex-1 text-sm">{texte}</p>
      <Button onClick={() => go("/moteurs")}>Ouvrir Moteurs</Button>
    </Card>
  );
}

export default function UniversListPage() {
  const [data, setData] = useState<{ mes: Univers[]; autres: Univers[] } | null>(null);
  const [err, setErr] = useState("");
  const [ajout, setAjout] = useState(false);

  const load = () => listMesUnivers().then(setData).catch((e) => setErr(messageErreur(e, "Chargement impossible")));
  useEffect(() => { load(); }, []);

  return (
    <div className="space-y-3">
      <RappelMoteurs />
      <p className="text-sm text-muted-foreground">Mes univers. Ils sont partagés entre tous les comptes : une modification se voit chez tout le monde.</p>
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
      {data === null && !err && <p className="text-sm text-muted-foreground">Chargement…</p>}
      {data?.mes.map((u) => <CarteUnivers key={u.id} u={u} />)}
      {data?.mes.length === 0 && <p className="text-sm text-muted-foreground">Ta liste est vide. Ajoute l'univers d'exemple pour découvrir l'Atelier, ou crée le tien.</p>}
      <Button variant="outline" className="w-full" onClick={() => setAjout((v) => !v)} disabled={data === null}>
        <Plus className="h-4 w-4" />Ajouter un univers
      </Button>
      {ajout && data && <Ajouter autres={data.autres} tous={[...data.mes, ...data.autres]} onChange={load} />}
    </div>
  );
}
