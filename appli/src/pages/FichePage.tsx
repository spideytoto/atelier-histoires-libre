import { FormEvent, useEffect, useRef, useState } from "react";
import { Copy, ImagePlus, Languages, Loader2, RotateCcw, Save, Trash2, X } from "lucide-react";
import { Button, Card, Input, Label } from "../components/ui";
import { Fiche, FicheType, TYPES, usageObjet, Univers, messageErreur, deleteFiche, fileUrl, getFiche, getUnivers, saveFiche } from "../lib/pb";
import { consigneFrDefaut, lireFichier, promptImage, traduireConsigne, traduireFiche } from "../lib/images";
import { VoixPersonnage } from "../components/Voix";
import Generateur from "../components/Generateur";
import { go, poserGarde } from "../lib/route";

/** Texte comparé comme PocketBase le garde : fins de ligne \n, sans espaces au début ni à la fin (texte collé). */
const net = (t: unknown) => String(t ?? "").replace(/\r\n?/g, "\n").replace(/\u00a0/g, " ").trim();
const VIDE = { nom: "", role: "", fiche_fr: "", prompt_en: "", consigne_fr: "", consigne: "", usage: "", voix: "", voix_hauteur: "0", voix_vitesse: "0" };
const champs = (r: Fiche) => Object.fromEntries((Object.keys(VIDE) as (keyof typeof VIDE)[]).map((k) => [k, String(r[k] ?? VIDE[k])])) as typeof VIDE;

export default function FichePage({ univers, id, nouveauType }: { univers: string; id?: string; nouveauType?: FicheType }) {
  const [f, setF] = useState<Fiche | null>(null);
  const [v, setV] = useState(VIDE);
  const [image, setImage] = useState<File | null | undefined>(undefined);
  const [apercu, setApercu] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [grand, setGrand] = useState(false);
  const [u, setU] = useState<Univers | null>(null);
  const [traduction, setTraduction] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const type: FicheType = f?.type ?? nouveauType ?? "personnage";

  useEffect(() => {
    if (!id) return;
    getFiche(id).then((r) => { setF(r); setV(champs(r)); })
      .catch((e) => setErr(e?.message || "Fiche introuvable"));
  }, [id]);
  useEffect(() => { getUnivers(univers).then(setU).catch(() => setU(null)); }, [univers]);
  useEffect(() => () => { if (apercu) URL.revokeObjectURL(apercu); }, [apercu]);

  const imgUrl = apercu || (image === null ? "" : f?.image ? fileUrl({ ...f, collectionName: "hist_fiches" }, "image") : "");

  const choisir = (file?: File) => {
    if (!file) return;
    setImage(file);
    setApercu(URL.createObjectURL(file));
  };

  // Changements pas encore enregistrés (fiche existante)
  const modifie = !!f && (image !== undefined || (Object.keys(VIDE) as (keyof typeof VIDE)[]).some((k) => net(v[k]) !== net(champs(f)[k])));
  useEffect(() => {
    if (!modifie) { poserGarde(null); return; }
    poserGarde(() => window.confirm("Des changements ne sont pas enregistrés. Quitter quand même ?"));
    const avant = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", avant);
    return () => { window.removeEventListener("beforeunload", avant); poserGarde(null); };
  }, [modifie]);

  const enregistrer = async (): Promise<Fiche> => {
    const propre = Object.fromEntries(Object.entries(v).map(([k, x]) => [k, net(x)])) as typeof v;
    const r = await saveFiche({ ...propre, type, univers }, f?.id, image);
    // PocketBase ignore sans rien dire un champ qui n'existe pas dans la collection : la fiche resterait « modifiée »
    const absents = (Object.keys(VIDE) as (keyof typeof VIDE)[]).filter((k) => v[k] !== VIDE[k] && !(k in r));
    if (absents.length) {
      setF(r);
      throw new Error(`Champ${absents.length > 1 ? "s" : ""} absent${absents.length > 1 ? "s" : ""} dans PocketBase (collection hist_fiches) : ${absents.join(", ")}. `
        + "La base de données est plus ancienne que l'appli : redémarre l'Atelier.");
    }
    setF(r);
    // Le formulaire reprend le texte tel que PocketBase l'a gardé (sinon une différence invisible laisse « non enregistré »)
    setV((o) => Object.fromEntries((Object.keys(VIDE) as (keyof typeof VIDE)[]).map((k) => [k, k in r ? String(r[k] ?? "") : o[k]])) as typeof o);
    setImage(undefined);
    setApercu("");
    return r;
  };

  const submit = async (e?: FormEvent) => {
    e?.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const r = await enregistrer();
      if (!id) go(`/u/${univers}/f/${r.id}`);
    } catch (e: any) {
      setErr(messageErreur(e, "Enregistrement impossible"));
    } finally {
      setBusy(false);
    }
  };

  // Avant de générer : la fiche telle qu'elle est à l'écran est enregistrée
  const preparer = async () => (modifie ? enregistrer() : (f as Fiche));
  const majGeneree = (r: Fiche) => { setF(r); setV((o) => ({ ...o, prompt_en: o.prompt_en || r.prompt_en })); };

  const [tradConsigne, setTradConsigne] = useState(false);
  const traduireLaConsigne = async () => {
    setTradConsigne(true);
    setErr("");
    try {
      const en = await traduireConsigne(v.consigne_fr);
      setV((old) => ({ ...old, consigne: en }));
    } catch (e: any) {
      setErr(e?.message || "Traduction impossible");
    } finally {
      setTradConsigne(false);
    }
  };

  const traduire = async () => {
    setTraduction(true);
    setErr("");
    try {
      const en = await traduireFiche({ type, nom: v.nom, role: v.role, fiche_fr: v.fiche_fr });
      setV((old) => ({ ...old, prompt_en: en }));
    } catch (e: any) {
      setErr(e?.message || "Traduction impossible");
    } finally {
      setTraduction(false);
    }
  };

  const dupliquer = async () => {
    if (!f) return;
    setBusy(true); setErr("");
    try {
      let copie: File | undefined;
      if (f.image) {
        const blob = await lireFichier(fileUrl({ ...f, collectionName: "hist_fiches" }, "image"));
        copie = new File([blob], f.image.replace(/_[a-z0-9]{10}(\.[a-z]+)$/i, "$1"), { type: blob.type || "image/png" });
      }
      const n = await saveFiche({ univers: f.univers, type: f.type, nom: `${f.nom} (copie)`, role: f.role, fiche_fr: f.fiche_fr, prompt_en: "", consigne_fr: f.consigne_fr ?? "", consigne: "", usage: f.usage ?? "", voix: f.voix, voix_hauteur: f.voix_hauteur, voix_vitesse: f.voix_vitesse }, undefined, copie); // description anglaise refaite d'après la fiche modifiée
      go(`/u/${univers}/f/${n.id}`);
    } catch (e) { setErr(messageErreur(e, "Copie impossible")); } finally { setBusy(false); }
  };
  const supprimer = async () => {
    if (!f || !window.confirm(`Supprimer « ${f.nom} » ?`)) return;
    await deleteFiche(f.id);
    go(`/u/${univers}/${type}`);
  };

  if (err && !f && id) return <p role="alert" className="text-sm text-destructive">{err}</p>;
  if (id && !f) return <p className="text-sm text-muted-foreground">Chargement…</p>;

  const set = (k: keyof typeof VIDE) => (e: { target: { value: string } }) => setV({ ...v, [k]: e.target.value });

  return (
    <div className="space-y-4">
      <div className="relative">
        {imgUrl ? (
          <button type="button" onClick={() => setGrand(true)} className="block w-full" aria-label="Voir l'image en grand">
            <img src={imgUrl} alt={v.nom} className="max-h-[60vh] w-full rounded-xl object-contain bg-muted" />
          </button>
        ) : (
          <div className="flex aspect-[4/3] w-full flex-col items-center justify-center gap-2 rounded-xl bg-secondary text-muted-foreground">
            <span className="text-6xl font-extrabold text-primary/60">{(v.nom || "?").slice(0, 1)}</span>
            <span className="text-xs">Pas encore d'image</span>
          </div>
        )}
      </div>

      {f && (
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-extrabold">{v.nom || f.nom}</h1>
            {modifie && <p className="text-xs font-semibold text-primary">Changements non enregistrés</p>}
          </div>
          <Button size="icon" variant="ghost" onClick={dupliquer} disabled={busy} aria-label="Dupliquer" title="Dupliquer (nouvelle fiche à partir de celle-ci, image comprise)"><Copy className="h-4 w-4" /></Button>
          <Button size="icon" variant="ghost" onClick={supprimer} aria-label="Supprimer"><Trash2 className="h-4 w-4" /></Button>
        </div>
      )}

      <Card className="p-4">
          <form onSubmit={submit} className="space-y-3">
            {!f && <h2 className="font-bold">{TYPES[type].nouveau}</h2>}
            <div className="space-y-1"><Label htmlFor="f-nom">Nom</Label><Input id="f-nom" value={v.nom} onChange={set("nom")} required /></div>
            <div className="space-y-1"><Label htmlFor="f-role">Rôle</Label><Input id="f-role" value={v.role} onChange={set("role")}
              placeholder={type === "personnage" ? "meilleure amie, dragon gardien…" : type === "lieu" ? "village de départ, repaire du dragon…" : "jauge de confiance, clé du coffre…"} /></div>
            {type === "objet" && (
              <div className="space-y-1">
                <Label>Dans les histoires</Label>
                <div className="grid grid-cols-2 gap-2 text-sm" role="radiogroup">
                  {([["objet", "Objet trouvé", "visible, se trouve et s'utilise"], ["jauge", "Jauge / symbole", "barre d'inventaire, jamais dessinée"]] as const).map(([k, titre, aide]) => (
                    <button key={k} type="button" role="radio" aria-checked={usageObjet(v) === k} onClick={() => setV({ ...v, usage: k })}
                      className={"rounded-lg border p-2 text-left " + (usageObjet(v) === k ? "border-primary bg-primary/15" : "border-input text-muted-foreground")}>
                      <span className="block font-semibold">{titre}</span><span className="block text-xs">{aide}</span>
                    </button>
                  ))}
                </div>
                {!v.usage && <p className="text-xs text-muted-foreground">Proposé d'après le rôle : touche pour confirmer ou changer.</p>}
                {usageObjet(v) === "jauge" && <p className="text-xs text-muted-foreground">Une jauge monte à chaque bonne idée. Le conteur montre ce qu'elle mesure (ex. Ardoise protège mieux) sans en faire une chose ni une créature de la scène. Son image sert seulement d'icône dans l'inventaire.</p>}
              </div>
            )}
            <div className="space-y-1">
              <Label htmlFor="f-fr">Fiche (français)</Label>
              <textarea id="f-fr" value={v.fiche_fr} onChange={set("fiche_fr")} rows={5} className="w-full rounded-lg border border-input bg-card p-2 text-sm"
                placeholder={TYPES[type].placeholder} />
              <p className="text-xs text-muted-foreground">Peut contenir du lore : histoire, caractère, âge, pouvoirs… Le conteur la lit pour écrire les histoires, elle ne part jamais au dessin.</p>
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Label htmlFor="f-en" className="flex-1">Description pour l'image (anglais, facultatif)</Label>
                <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={traduction || !v.fiche_fr.trim()} onClick={traduire}>
                  {traduction ? <Loader2 className="h-3 w-3 animate-spin" /> : <Languages className="h-3 w-3" />}Traduire la fiche
                </Button>
              </div>
              <textarea id="f-en" value={v.prompt_en} onChange={set("prompt_en")} rows={3} className="w-full rounded-lg border border-input bg-card p-2 text-sm" />
              <p className="text-xs text-muted-foreground">Courte et visuelle, sans lore. Elle sert de base à la consigne par défaut du portrait, et son début (jusqu'à la première virgule) décrit la fiche dans une scène où elle n'est pas envoyée en image : commence donc par l'essentiel (« a young elf woman with long blonde braids… »). « Traduire la fiche » n'envoie au modèle de texte que le nom et la fiche en français (pas le rôle) : relis le résultat.</p>
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Label htmlFor="f-consigne-fr" className="flex-1">Consigne pour l'image (français, facultatif)</Label>
                {u && (
                  <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={!v.fiche_fr.trim()}
                    onClick={() => setV({ ...v, consigne_fr: consigneFrDefaut(u, { type, fiche_fr: v.fiche_fr }) })}>
                    <RotateCcw className="h-3 w-3" />Partir du défaut
                  </Button>
                )}
              </div>
              <textarea id="f-consigne-fr" value={v.consigne_fr} onChange={set("consigne_fr")} rows={4} className="w-full rounded-lg border border-input bg-card p-2 text-sm"
                placeholder="Pose, angle, décor, lumière… écris-la ici, puis « Traduire la consigne »." />
              <p className="text-xs text-muted-foreground">Seulement ce qui se voit, de la tête aux pieds (chaussures comprises, sinon le modèle les invente) : pas d'âge en chiffres ni d'histoire. Relis la traduction : « peau tannée » (cuir) doit devenir « tanned leather », pas « tanned skin » (peau bronzée).</p>
              <Button type="button" variant="outline" className="w-full" disabled={tradConsigne || !v.consigne_fr.trim()} onClick={traduireLaConsigne}>
                {tradConsigne ? <Loader2 className="h-4 w-4 animate-spin" /> : <Languages className="h-4 w-4" />}Traduire la consigne ↓
              </Button>
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Label htmlFor="f-consigne" className="flex-1">Consigne envoyée (anglais)</Label>
                {u && (
                  <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={!v.prompt_en.trim()}
                    onClick={() => setV({ ...v, consigne: promptImage(u, { type, prompt_en: v.prompt_en }, false) })}>
                    <RotateCcw className="h-3 w-3" />Défaut
                  </Button>
                )}
              </div>
              <textarea id="f-consigne" value={v.consigne} onChange={set("consigne")} rows={5} className="w-full rounded-lg border border-input bg-card p-2 text-xs"
                placeholder={u && v.prompt_en.trim() ? `Vide = consigne par défaut :\n${promptImage(u, { type, prompt_en: v.prompt_en }, false)}` : "Vide = consigne par défaut (cadrage du type + description anglaise + style de l'univers)"} />
              <p className="text-xs text-muted-foreground">Seulement ce qui se voit. Pose, angle, décor… : tout ce qui part vers le modèle d'image est ici (1200 caractères au plus). Avec « Garder la ressemblance », la phrase « Keep the same … as in image 1. » est ajoutée devant.</p>
            </div>
            {type === "personnage" && (
              <VoixPersonnage nom={v.nom} v={{ voix: v.voix, hauteur: Number(v.voix_hauteur) || 0, vitesse: Number(v.voix_vitesse) || 1 }}
                onChange={(d) => setV((o) => ({ ...o, ...(d.voix !== undefined ? { voix: d.voix } : {}), ...(d.hauteur !== undefined ? { voix_hauteur: String(d.hauteur) } : {}),
                  ...(d.vitesse !== undefined ? { voix_vitesse: String(d.vitesse) } : {}) }))} />
            )}
            <div className="flex gap-2">
              <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => choisir(e.target.files?.[0])} />
              <Button type="button" variant="outline" className="flex-1" onClick={() => fileRef.current?.click()}><ImagePlus className="h-4 w-4" />Charger une image</Button>
              {imgUrl && <Button type="button" variant="outline" onClick={() => { setImage(null); setApercu(""); }} aria-label="Retirer l'image"><X className="h-4 w-4" /></Button>}
            </div>
            {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
            {f ? (
              modifie && (
                <div className="sticky bottom-2 z-10 grid grid-cols-2 gap-2 rounded-xl bg-background/90 p-1 backdrop-blur">
                  <Button type="button" variant="outline" onClick={() => { setV(champs(f)); setImage(undefined); setApercu(""); }}>Annuler</Button>
                  <Button type="submit" disabled={busy || !v.nom.trim()}><Save className="h-4 w-4" />{busy ? "Enregistrement…" : "Enregistrer"}</Button>
                </div>
              )
            ) : (
              <div className="grid grid-cols-2 gap-2">
                <Button type="button" variant="outline" onClick={() => go(`/u/${univers}/${type}`)}>Annuler</Button>
                <Button type="submit" disabled={busy || !v.nom.trim()}>{busy ? "Enregistrement…" : "Enregistrer"}</Button>
              </div>
            )}
          </form>
      </Card>

      {f && <Generateur f={{ ...f, ...v }} u={u} onChange={majGeneree} preparer={preparer} />}

      {grand && imgUrl && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-2" onClick={() => setGrand(false)} role="dialog" aria-label={v.nom}>
          <img src={imgUrl} alt={v.nom} className="max-h-full max-w-full object-contain" />
        </div>
      )}
    </div>
  );
}
