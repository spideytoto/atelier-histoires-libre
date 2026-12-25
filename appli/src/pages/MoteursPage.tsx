import { useEffect, useRef, useState } from "react";
import { Check, Download, Trash2 } from "lucide-react";
import { Button, Card } from "../components/ui";
import { messageErreur, pb } from "../lib/pb";
import {
  ESSAI_IMAGE, ESSAI_TEXTE, EtatMoteurs, Modele, TypeMoteur, arreterTelechargement, choisirModele, essayerTexte, lireMoteurs, supprimerModele, telechargerModele,
} from "../lib/moteurs";

const TITRES: Record<TypeMoteur, string> = { texte: "Le texte", images: "Les images" };
const go = (octets: number) => (octets / 1e9).toFixed(1).replace(".", ",");
const virgule = (n: number) => String(n).replace(".", ",");

function duree(s: number) {
  if (s < 60) return "moins d'une minute";
  const m = Math.round(s / 60);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}

/** Dessine une image d'essai par la file normale, puis l'en retire. */
async function essayerImage(): Promise<{ url: string; secondes: number }> {
  const debut = performance.now();
  const entetes = { Authorization: pb.authStore.token };
  const res = await fetch(`/images/jobs?w=1024&h=768&prompt=${encodeURIComponent(ESSAI_IMAGE)}`, { method: "POST", headers: entetes });
  const { id, error } = await res.json();
  if (!res.ok) throw new Error(error);
  try {
    for (;;) {
      await new Promise((r) => setTimeout(r, 2000));
      const { jobs } = await (await fetch("/images/jobs", { headers: entetes })).json();
      const job = jobs.find((j: { id: string }) => j.id === id);
      if (!job) throw new Error("L'essai a été retiré de la file.");
      if (job.status === "error") throw new Error(job.error);
      if (job.status === "done") break;
    }
    const image = await (await fetch(`/images/jobs/${id}/image`, { headers: entetes })).blob();
    return { url: URL.createObjectURL(image), secondes: Math.round((performance.now() - debut) / 1000) };
  } finally {
    fetch(`/images/jobs/${id}`, { method: "DELETE", headers: entetes }).catch(() => undefined);
  }
}

function Essai({ type }: { type: TypeMoteur }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [r, setR] = useState<{ texte?: string; url?: string; secondes: number } | null>(null);
  const lancer = async () => {
    setBusy(true); setErr(""); setR(null);
    try { setR(type === "texte" ? await essayerTexte() : await essayerImage()); } catch (e) { setErr(messageErreur(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-2 p-3">
      <Button variant="outline" className="w-full" disabled={busy} onClick={lancer}>{busy ? "Essai en cours…" : "Faire un essai"}</Button>
      <p className="text-xs text-muted-foreground">Demande envoyée : « {type === "texte" ? ESSAI_TEXTE : ESSAI_IMAGE} » Le premier essai est plus long : le modèle doit d'abord se charger.</p>
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
      {r && (
        <div role="status" className="space-y-2 rounded-lg bg-muted p-3 text-sm">
          <p className="font-semibold">Réponse en {r.secondes} s</p>
          {r.texte && <p className="whitespace-pre-line">{r.texte}</p>}
          {r.url && <img src={r.url} alt="Image d'essai" className="w-full rounded-lg" />}
        </div>
      )}
    </div>
  );
}

/** Choix, téléchargement et essai des modèles (administrateur seulement). */
export default function MoteursPage() {
  const [e, setE] = useState<EtatMoteurs | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [accepte, setAccepte] = useState(false);
  const enCours = e?.travail?.etat === "cours";
  const depart = useRef<{ debut: number; fait: number; t: number } | null>(null);

  const recevoir = (n: EtatMoteurs) => {
    const t = n.travail;
    if (t?.etat === "cours" && t.fait && depart.current?.debut !== t.debut) depart.current = { debut: t.debut, fait: t.fait, t: Date.now() };
    setE(n);
  };
  useEffect(() => {
    let vivant = true;
    const lire = () => lireMoteurs().then((n) => { if (vivant) { recevoir(n); } }).catch((x) => { if (vivant) setErr(messageErreur(x)); });
    lire();
    const h = setInterval(lire, enCours ? 1500 : 15000);
    return () => { vivant = false; clearInterval(h); };
  }, [enCours]);

  const agir = async (fn: () => Promise<EtatMoteurs>) => {
    setBusy(true); setErr("");
    try { recevoir(await fn()); } catch (x) { setErr(messageErreur(x)); } finally { setBusy(false); }
  };

  if (!e) return err ? <p role="alert" className="text-sm text-destructive">{err}</p> : <p role="status" className="text-sm text-muted-foreground">Examen de l'ordinateur… (un peu plus long la première fois : le moteur de texte se télécharge)</p>;

  const t = e.travail;
  const d = depart.current;
  const vitesse = t && d && d.debut === t.debut && Date.now() - d.t > 4000 ? (t.fait - d.fait) / ((Date.now() - d.t) / 1000) : 0;

  const ligne = (m: Modele) => {
    const choisi = e.choix[m.type] === m.id;
    const conseille = e.machine.conseil[m.type] === m.id;
    return (
      <div key={m.id} className="space-y-2 p-3">
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <p className="font-semibold">
              {m.nom}
              {conseille && <span className="ml-2 rounded-full bg-primary px-2 py-0.5 text-xs text-primary-foreground">Conseillé ici</span>}
            </p>
            <p className="text-sm">{m.avis}</p>
            <p className="text-xs text-muted-foreground">{virgule(m.taille)} Go{m.licence && ` · licence : ${m.licence}`}</p>
          </div>
          {m.present && !choisi && !m.id.startsWith("perso:") && (
            <Button size="icon" variant="ghost" disabled={busy || enCours} aria-label={`Effacer ${m.nom} du disque`} title="Effacer du disque"
              onClick={() => window.confirm(`Effacer ${m.nom} du disque ? Tu pourras le retélécharger.`) && agir(() => supprimerModele(m.id))}><Trash2 className="h-4 w-4" /></Button>
          )}
        </div>
        {choisi ? <p className="flex items-center gap-1 text-sm font-semibold text-success"><Check className="h-4 w-4" />Utilisé</p>
          : m.present ? <Button variant="outline" disabled={busy} onClick={() => agir(() => choisirModele(m.id))}>Utiliser celui-ci</Button>
          : (
            <>
              {m.accepter && (
                <label className="flex items-start gap-2 text-sm">
                  <input type="checkbox" checked={accepte} onChange={(x) => setAccepte(x.target.checked)} className="mt-0.5 h-4 w-4 accent-[hsl(var(--primary))]" />
                  <span>J'ai lu et j'accepte <a href={m.accepter} target="_blank" rel="noreferrer" className="underline">la licence de l'éditeur</a> (usage non commercial).</span>
                </label>
              )}
              <Button variant={conseille ? "default" : "outline"} disabled={busy || enCours || (!!m.accepter && !accepte)} onClick={() => agir(() => telechargerModele(m.id, accepte))}>
                <Download className="h-4 w-4" />Télécharger
              </Button>
            </>
          )}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-extrabold">Moteurs</h1>
      <p className="text-sm">Choisis un modèle pour écrire et un pour dessiner. Ils travaillent sur cet ordinateur, chacun leur tour.</p>
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}

      <Card className="space-y-1 p-4 text-sm">
        <h2 className="font-bold">Cet ordinateur</h2>
        <p>Mémoire : {virgule(e.machine.ram)} Go</p>
        {e.machine.cartes.map((c, i) => <p key={i}>{c.nom} : {c.integree ? "puce intégrée, trop lente pour les images" : c.partagee ? `jusqu'à ${virgule(c.vram)} Go, pris sur la mémoire de l'ordinateur` : `${virgule(c.vram)} Go`}</p>)}
        {!e.machine.cartes.length && <p>{e.machine.erreur || "Aucune carte graphique utilisable trouvée."}</p>}
        <p>Place libre : {virgule(e.libre)} Go</p>
        <p className="break-all text-xs text-muted-foreground">Modèles rangés dans {e.dossier}</p>
      </Card>

      {t && t.etat !== "fini" && (
        <Card className="space-y-2 p-4">
          {t.etat === "cours" ? (
            <>
              <p className="font-semibold">Téléchargement de {t.nom}</p>
              <progress className="h-2 w-full accent-[hsl(var(--primary))]" max={t.total || 1} value={t.fait} aria-label="Téléchargement" />
              <p className="text-sm text-muted-foreground">
                {t.total ? `${go(t.fait)} sur ${go(t.total)} Go` : "Préparation…"}{vitesse > 0 && `, encore ${duree((t.total - t.fait) / vitesse)}`}{t.total > 0 && t.fait >= t.total && ", vérification…"}
              </p>
              <p className="text-xs text-muted-foreground">Tu peux quitter cette page, mais laisse l'Atelier ouvert et l'ordinateur allumé.</p>
              <Button variant="outline" onClick={() => agir(arreterTelechargement)}>Arrêter</Button>
            </>
          ) : (
            <p role="alert" className="text-sm">{t.nom} : {t.etat === "arrete" ? "téléchargement arrêté. Relance-le quand tu veux, il reprendra où il en était." : t.erreur}</p>
          )}
        </Card>
      )}

      <Card className="border-warning p-4 text-sm">
        <strong>« Conseillé ici » est un point de départ, pas une promesse.</strong> Fais un essai. Trop lent, ou il s'arrête ? Prends le modèle en dessous. Tout va bien ? Tente celui au-dessus.
      </Card>

      {(["texte", "images"] as const).map((type) => {
        const modeles = e.modeles.filter((m) => m.type === type);
        return (
          <section key={type} className="space-y-2">
            <h2 className="text-lg font-bold">{TITRES[type]}</h2>
            {e.externes[type] ? (
              <Card><p className="p-3 text-sm">Un autre programme s'en charge, à l'adresse <span className="break-all">{e.externes[type]}</span> (reglages.json).</p><Essai type={type} /></Card>
            ) : (
              <Card className="divide-y">
                {type === "images" && !e.machine.conseil.images && (
                  <p className="p-3 text-sm">Cette machine n'a pas de carte graphique adaptée : un dessin pourrait prendre très longtemps. Tu peux importer tes propres images dans les fiches et les scènes.</p>
                )}
                {modeles.map(ligne)}
                {e.choix[type] && <Essai key={e.choix[type]} type={type} />}
              </Card>
            )}
          </section>
        );
      })}
      <p className="text-xs text-muted-foreground">Un autre modèle de texte au format .gguf ? Dépose-le dans le sous-dossier « texte » du dossier des modèles : il apparaîtra ici.</p>
    </div>
  );
}
