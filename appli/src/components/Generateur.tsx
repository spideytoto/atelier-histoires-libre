import { useEffect, useRef, useState } from "react";
import { Loader2, Sparkles, X } from "lucide-react";
import { Button, Card } from "./ui";
import { Fiche, TYPES, Univers, fileUrl, messageErreur, saveFiche } from "../lib/pb";
import { LIBELLES, annulerImage, consigneImage, demanderImage, etatImage, recupererImage, traduireFiche } from "../lib/images";

/** Bouton « Générer le portrait / la vue du lieu » et suivi du travail dans la file d'images. */
export default function Generateur({ f, u, onChange, preparer }: { f: Fiche; u: Univers | null; onChange: (f: Fiche) => void; preparer?: () => Promise<Fiche> }) {
  const [etape, setEtape] = useState("");
  const [suivi, setSuivi] = useState("");
  const [err, setErr] = useState("");
  // Choix retenu par type de fiche (sur cet appareil) ; coché par défaut : l'image de la fiche sert de modèle
  const cle = `ressemblance-${f.type}`;
  const [reference, setRef] = useState(() => {
    const v = localStorage.getItem(cle);
    return v !== "0";
  });
  const setReference = (v: boolean) => { setRef(v); localStorage.setItem(cle, v ? "1" : "0"); };
  const fRef = useRef(f);
  fRef.current = f;
  const quoi = TYPES[f.type].generer;

  // Suivi du travail en cours (repris à l'ouverture de la fiche si la demande date d'avant).
  useEffect(() => {
    if (!f.image_job) return;
    let stop = false;
    let timer = 0;
    const tour = async () => {
      try {
        const { job, message } = await etatImage(fRef.current.image_job);
        if (stop) return;
        if (!job) {
          onChange(await saveFiche({ image_job: "" }, fRef.current.id));
          setErr("La demande n'est plus dans la file (supprimée ou trop ancienne). Relance-la.");
          return;
        }
        if (job.status === "done") {
          setSuivi("Récupération de l'image…");
          try {
            onChange(await recupererImage(fRef.current));
            setSuivi("");
            return;
          } catch (e) {
            // L'image est prête mais la fiche refuse l'enregistrement : le dire (pas « file injoignable »)
            if (!stop) setSuivi(`Image prête, mais la fiche ne l'enregistre pas : ${messageErreur(e, String(e))}. Nouvel essai dans 5 s (✕ pour abandonner).`);
            if (!stop) timer = window.setTimeout(tour, 5000);
            return;
          }
        }
        if (job.status === "error") {
          // Libère la fiche (sinon elle reste « en cours » partout) et garde le message visible
          setSuivi("");
          setErr(`L'image n'a pas pu être dessinée : ${job.error || "erreur inconnue"}`);
          onChange(await annulerImage(fRef.current));
          return;
        }
        setSuivi(message || LIBELLES[job.status] || job.status);
      } catch (e: any) {
        if (!stop) setSuivi(`File d'images injoignable, nouvel essai… (${e?.message || e})`);
      }
      if (!stop) timer = window.setTimeout(tour, 5000);
    };
    tour();
    return () => { stop = true; window.clearTimeout(timer); };
  }, [f.image_job]); // eslint-disable-line react-hooks/exhaustive-deps

  const lancer = async () => {
    if (!u) return;
    setErr("");
    try {
      let fiche = f;
      if (preparer) { setEtape("Enregistrement de la fiche…"); fiche = await preparer(); }
      if (!fiche.prompt_en.trim()) {
        if (!fiche.fiche_fr.trim()) throw new Error("Écris d'abord la fiche (description en français).");
        setEtape("Le modèle de texte traduit la fiche (jusqu'à 3 min s'il se réveille)…");
        fiche = await saveFiche({ prompt_en: await traduireFiche(fiche) }, fiche.id);
        onChange(fiche);
      }
      setEtape("Envoi de la demande…");
      const avecRef = reference && !!fiche.image;
      const url = avecRef ? fileUrl({ ...fiche, collectionName: "hist_fiches" }, "image") : undefined;
      const id = await demanderImage(consigneImage(u, fiche, avecRef), fiche.type, url);
      onChange(await saveFiche({ image_job: id }, fiche.id));
    } catch (e: any) {
      setErr(messageErreur(e, String(e)));
    } finally {
      setEtape("");
    }
  };

  const annuler = async () => {
    setErr("");
    onChange(await annulerImage(f));
    setSuivi("");
  };

  if (f.image_job) {
    return (
      <Card className="flex items-center gap-3 p-3 text-sm">
        <Loader2 className="h-5 w-5 shrink-0 animate-spin text-primary" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold">{TYPES[f.type].generation}</p>
          <p className="text-muted-foreground">{suivi || "Demande envoyée…"}</p>
          <p className="text-xs text-muted-foreground">Tu peux fermer l'appli : l'image sera récupérée à la prochaine ouverture de la fiche.</p>
        </div>
        <Button size="icon" variant="ghost" onClick={annuler} aria-label="Annuler la génération"><X className="h-4 w-4" /></Button>
      </Card>
    );
  }

  return (
    <div className="space-y-2">
      {f.image && (
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          <input type="checkbox" checked={reference} onChange={(e) => setReference(e.target.checked)} className="h-4 w-4 accent-[hsl(var(--primary))]" />
          Garder la ressemblance (l'image actuelle sert de modèle)
        </label>
      )}
      {u && f.prompt_en.trim() && (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted-foreground">Consigne envoyée au dessin{f.consigne?.trim() ? " (personnalisée)" : ""}</summary>
          <p className="mt-1 rounded-lg bg-muted p-2 text-xs">{consigneImage(u, f, reference && !!f.image)}</p>
          <p className="text-xs text-muted-foreground">Se change dans « Consigne pour l'image » (français, puis traduite), plus haut. Les changements non enregistrés sont enregistrés au lancement.</p>
        </details>
      )}
      <Button variant="outline" className="w-full" onClick={lancer} disabled={!!etape || !u}>
        {etape ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
        {etape || `Générer ${quoi}`}
      </Button>
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
    </div>
  );
}
