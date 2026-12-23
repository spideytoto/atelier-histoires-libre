import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Send, ImageIcon, Loader2, Package, PenLine, RefreshCw, Sparkles, Trash2, Wand2, X, HardDrive } from "lucide-react";
import { Button, Card, Input, Label } from "../components/ui";
import { Fiche, FicheType, TYPES, Univers, usageObjet, currentUser, fileUrl, getUnivers, listFiches, messageErreur } from "../lib/pb";
import { LIBELLES, demanderDessin, imageTravail, listeTravaux, supprimerTravail } from "../lib/images";
import {
  DEFI_VIDE, Defi, Histoire, Replique, Travail, assembler, avecCles, cleNeuve, cleScene, lireDefis, PlanScene, Scene, TAILLE_COUVERTURE, TAILLE_SCENE, conteur, deleteHistoire, getHistoire, listScenes,
  promptCouverture, promptEcranTitre, telechargerSd, copierSurCarte, copieDirectePossible, TAILLE_TITRE, promptScene, referencesScene, MAX_REFERENCES, saveHistoire, saveScene, simuler, travailBloque,
} from "../lib/histoires";
import PlanEditeur, { LIBELLE_NOEUD } from "../components/PlanEditeur";
import Repliques from "../components/Repliques";
import { Ecouter, Enregistreur, SelectVoix } from "../components/Voix";
import { VOIX_PIPER, enregistrerAnnonce, enregistrerSon, urlSon } from "../lib/voix";
import { go } from "../lib/route";
import { Depot, depotDe, lireDepots, publierHistoire } from "../lib/store";
import { cn } from "../lib/utils";

const zone = "w-full rounded-lg border border-input bg-card p-2 text-sm";
const TYPES_DEFI: { v: Defi["type"]; t: string; jauges: string }[] = [
  { v: "", t: "Aucun", jauges: "" },
  { v: "combat", t: "Combat", jauges: "cœurs du héros contre cœurs de l'adversaire" },
  { v: "apprivoiser", t: "Apprivoiser", jauges: "patience du héros contre confiance à gagner" },
  { v: "epreuve", t: "Épreuve", jauges: "énergie du héros contre réussite de l'épreuve" },
];

/** Consigne d'image : la version automatique, ou celle écrite à la main (enregistrée, envoyée telle quelle). */
function ConsigneModifiable({ titre, auto, valeur, disabled, onSave }: { titre: string; auto: string; valeur: string; disabled: boolean; onSave: (v: string) => void | Promise<void> }) {
  const [texte, setTexte] = useState(valeur || auto);
  const [vu, setVu] = useState({ valeur, auto });
  if (vu.valeur !== valeur || (!valeur && vu.auto !== auto)) { setVu({ valeur, auto }); setTexte(valeur || auto); }
  const modifie = texte.trim() !== (valeur || auto).trim();
  return (
    <details>
      <summary className="cursor-pointer text-xs text-muted-foreground">{titre}{valeur ? " — écrite à la main" : ""}</summary>
      <textarea value={texte} onChange={(e) => setTexte(e.target.value)} rows={6} disabled={disabled} aria-label={titre}
        className="mt-1 w-full rounded-lg border border-input bg-muted p-2 text-xs" />
      <p className="text-xs text-muted-foreground">
        {valeur ? "Ta version part telle quelle au dessin (rien n'est ajouté)." : "Consigne automatique. Modifie-la et enregistre pour envoyer ta version."}
      </p>
      <div className="mt-1 flex flex-wrap gap-2">
        {modifie && <Button className="h-8 px-3 text-xs" disabled={disabled || !texte.trim()} onClick={() => onSave(texte.trim())}>Enregistrer ma consigne</Button>}
        {modifie && <Button className="h-8 px-3 text-xs" variant="outline" disabled={disabled} onClick={() => setTexte(valeur || auto)}>Annuler</Button>}
        {valeur && !modifie && <Button className="h-8 px-3 text-xs" variant="outline" disabled={disabled} onClick={() => onSave("")}>Revenir à la consigne automatique</Button>}
      </div>
    </details>
  );
}

function ChoixVoix({ h, personnages, univers, disabled, onSave }: { h: Histoire; personnages: Fiche[]; univers: string; disabled: boolean; onSave: (d: Partial<Histoire>) => void }) {
  const voix = h.voix || VOIX_PIPER[0].v;
  const [vitesse, setVitesse] = useState(h.vitesse || 1);
  const nomVoix = (v?: string) => (v ? VOIX_PIPER.find((x) => x.v === v)?.t ?? v : "comme le conteur");
  return (
    <div className="space-y-2 rounded-lg border border-input p-2">
      <div className="grid gap-2 sm:grid-cols-2">
        <div className="space-y-1">
          <Label htmlFor="h-voix">Voix du conteur</Label>
          <SelectVoix id="h-voix" valeur={voix} disabled={disabled} onChange={(v) => onSave({ voix: v })} />
        </div>
        <div className="space-y-1">
          <Label htmlFor="h-vitesse">Vitesse de lecture : {vitesse.toFixed(2)}×</Label>
          <input id="h-vitesse" type="range" min={0.7} max={1.4} step={0.05} value={vitesse} disabled={disabled} className="h-9 w-full accent-primary"
            onChange={(e) => setVitesse(Number(e.target.value))} onPointerUp={() => onSave({ vitesse })} onKeyUp={() => onSave({ vitesse })} />
        </div>
      </div>
      <Ecouter titre="Essayer la voix du conteur" disabled={disabled} essai={() => ({ voix, vitesse, texte: "Il était une fois un petit dragon qui voulait voir la mer. Et toi, tu viens avec lui ?" })} />
      {personnages.length > 0 && (
        <div className="space-y-1 text-xs">
          <p className="font-semibold">Voix des personnages, dans les scènes en dialogues</p>
          <ul className="flex flex-wrap gap-1">
            {personnages.map((f) => {
              const ton = Number(f.voix_hauteur) || 0;
              return (
                <li key={f.id}>
                  <button type="button" onClick={() => go(`/u/${univers}/f/${f.id}`)} className="rounded-full border border-input px-2 py-1">
                    <b>{f.nom}</b> : {nomVoix(f.voix)}{ton ? `, ${ton > 0 ? "+" : ""}${ton}` : ""}
                  </button>
                </li>
              );
            })}
          </ul>
          <p className="text-muted-foreground">Touche un personnage pour changer sa voix, sa hauteur ou sa vitesse.</p>
        </div>
      )}
      <p className="text-xs text-muted-foreground">
        D'autres voix à écouter :{" "}
        <a href="https://rhasspy.github.io/piper-samples/" target="_blank" rel="noopener noreferrer" className="text-primary underline underline-offset-2">rhasspy.github.io/piper-samples</a>{" "}
        (section française), puis « Autre » et le nom exact. Certains modèles contiennent plusieurs voix : ajoute # et un numéro, par
        exemple fr_FR-mls-medium#12. Une voix nouvelle est téléchargée la première fois. Refais le pack après un changement.
      </p>
    </div>
  );
}

function DefisEnChemin({ defis, etapes, fiches, disabled, onChange }: { defis: Defi[]; etapes: number; fiches: Fiche[]; disabled: boolean; onChange: (d: Defi[]) => void }) {
  const de = (k: number) => defis.find((d) => d.etape === k) ?? { ...DEFI_VIDE, etape: k };
  const maj = (k: number, d: Partial<Defi>) => {
    const nouveau = { ...de(k), ...d, etape: k };
    onChange([...defis.filter((x) => x.etape !== k), ...(nouveau.type ? [nouveau] : [])].sort((a, b) => a.etape - b.etape));
  };
  return (
    <div className="space-y-2 rounded-lg border border-input p-2">
      <Label>Défis en chemin (facultatif)</Label>
      <p className="text-xs text-muted-foreground">
        À une étape avec un défi, l'enfant choisit de l'affronter ou de l'éviter (sans récompense). Le défi se joue en tours tirés au
        sort : agir, boire une potion ou utiliser l'objet trouvé avant. Puis l'histoire reprend toujours sa route : une victoire
        rapporte une bonne idée, l'objet de l'étape et une potion ; un repli en douceur laisse un contretemps (un cœur de moins au
        défi suivant). Les étapes sans défi les préparent : une bonne idée sur deux donne une potion, une moins bonne laisse un
        contretemps. Les fins restent celles de la quête.
      </p>
      {Array.from({ length: etapes }, (_, i) => i + 1).map((k) => {
        const d = de(k);
        const type = TYPES_DEFI.find((t) => t.v === d.type) ?? TYPES_DEFI[0];
        const nombre = (c: "coeurs" | "objectif") => (e: React.ChangeEvent<HTMLInputElement>) => maj(k, { [c]: Math.max(2, Math.min(6, Number(e.target.value) || 4)) });
        return (
          <div key={k} className={cn("space-y-2 rounded-lg p-2", d.type ? "bg-primary/10" : "bg-muted/50")}>
            <div className="space-y-1">
              <span className="block text-xs font-semibold">Étape {k}</span>
              <div className="grid grid-cols-2 gap-1 text-xs sm:grid-cols-4" role="radiogroup" aria-label={`Défi de l'étape ${k}`}>
                {TYPES_DEFI.map((t) => (
                  <button key={t.v} type="button" role="radio" aria-checked={d.type === t.v} disabled={disabled} onClick={() => maj(k, { type: t.v })}
                    className={cn("rounded-lg border p-1 text-center", d.type === t.v ? "border-primary bg-primary/15 font-semibold" : "border-input text-muted-foreground")}>
                    {t.t}
                  </button>
                ))}
              </div>
            </div>
            {d.type && (
              <>
                <p className="text-xs text-muted-foreground">Jauges : {type.jauges}.</p>
                <div className="space-y-1">
                  <Label htmlFor={`d${k}-adv`}>{d.type === "apprivoiser" ? "Qui apprivoiser ?" : d.type === "combat" ? "Adversaire" : "Personnage de l'épreuve (facultatif)"}</Label>
                  <select id={`d${k}-adv`} value={d.adversaire} disabled={disabled} onChange={(e) => maj(k, { adversaire: e.target.value })}
                    className="h-9 w-full rounded-md border border-input bg-background px-2 text-sm">
                    <option value="">{fiches.length ? "Aucun (le conteur l'invente)" : "Coche d'abord ses fiches plus bas"}</option>
                    {fiches.map((f) => <option key={f.id} value={f.id}>{f.nom}</option>)}
                  </select>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="space-y-1"><Label htmlFor={`d${k}-coeurs`}>Cœurs du héros</Label>
                    <Input id={`d${k}-coeurs`} type="number" min={2} max={6} value={d.coeurs} disabled={disabled} onChange={nombre("coeurs")} /></div>
                  <div className="space-y-1"><Label htmlFor={`d${k}-obj`}>{d.type === "combat" ? "Cœurs adverses" : "Crans à gagner"}</Label>
                    <Input id={`d${k}-obj`} type="number" min={2} max={6} value={d.objectif} disabled={disabled} onChange={nombre("objectif")} /></div>
                  <div className="space-y-1"><Label htmlFor={`d${k}-dif`}>Difficulté</Label>
                    <select id={`d${k}-dif`} value={d.difficulte} disabled={disabled} onChange={(e) => maj(k, { difficulte: e.target.value as Defi["difficulte"] })}
                      className="h-9 w-full rounded-md border border-input bg-background px-2 text-sm">
                      <option value="facile">Facile</option><option value="normal">Normale</option><option value="difficile">Difficile</option>
                    </select></div>
                </div>
              </>
            )}
          </div>
        );
      })}
      {defis.length > 0 && <p className="text-xs text-muted-foreground">Le premier personnage coché qui n'est pas un adversaire est le héros.</p>}
    </div>
  );
}

function Section({ n, titre, children, className }: { n: number; titre: string; children: React.ReactNode; className?: string }) {
  return (
    <Card className={cn("space-y-3 p-4", className)}>
      <h2 className="text-lg font-extrabold"><span className="mr-2 text-primary">{n}.</span>{titre}</h2>
      {children}
    </Card>
  );
}

/** Choix des fiches (personnages, lieux, objets) qui jouent dans l'histoire. */
function ChoixFiches({ fiches, choisies, onChange, disabled }: { fiches: Fiche[]; choisies: string[]; onChange: (ids: string[]) => void; disabled?: boolean }) {
  const basculer = (id: string) => onChange(choisies.includes(id) ? choisies.filter((x) => x !== id) : [...choisies, id]);
  return (
    <div className="space-y-2">
      {(Object.keys(TYPES) as FicheType[]).map((t) => {
        const liste = fiches.filter((f) => f.type === t);
        if (!liste.length) return null;
        return (
          <div key={t}>
            <p className="mb-1 text-xs font-semibold text-muted-foreground">{TYPES[t].pluriel}</p>
            <div className="flex flex-wrap gap-1.5">
              {liste.map((f) => {
                const on = choisies.includes(f.id);
                return (
                  <button key={f.id} type="button" disabled={disabled} onClick={() => basculer(f.id)} aria-pressed={on}
                    className={cn("flex items-center gap-1.5 rounded-full border py-0.5 pl-0.5 pr-2.5 text-sm", on ? "border-primary bg-primary/15 font-semibold" : "border-input bg-card text-muted-foreground")}>
                    {f.image
                      ? <img src={fileUrl({ ...f, collectionName: "hist_fiches" }, "image", "300x300")} alt="" className="h-7 w-7 rounded-full object-cover" />
                      : <span className="flex h-7 w-7 items-center justify-center rounded-full bg-secondary text-xs font-bold">{f.nom.slice(0, 1)}</span>}
                    {f.nom}
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
      {!fiches.length && <p className="text-sm text-muted-foreground">Aucune fiche dans cet univers : le conteur inventera les personnages.</p>}
    </div>
  );
}

/** Fiches envoyées en image (image 1, 2… dans l'ordre des touches) ; les autres ne passent que par la description. */
function References({ s, fiches, candidats, disabled, onChange }: {
  s: Pick<Scene, "fiches" | "references">; fiches: Fiche[]; candidats: Fiche[]; disabled: boolean; onChange: (ids: string[]) => void;
}) {
  const choisies = referencesScene(s, fiches).map((f) => f.id);
  const auto = !s.references?.length;
  const basculer = (id: string) => {
    const n = choisies.includes(id) ? choisies.filter((x) => x !== id) : [...choisies, id].slice(0, MAX_REFERENCES);
    onChange(n);
  };
  if (!candidats.length) return <p className="text-xs text-muted-foreground">Aucune fiche illustrée : l'image ne part que de la description.</p>;
  return (
    <div className="space-y-1">
      <p className="text-xs text-muted-foreground">
        En image ({choisies.length}/{MAX_REFERENCES}{auto ? ", choix automatique" : ""}) : touche pour ajouter ou retirer ; l'ordre des touches donne image 1, 2…
      </p>
      <div className="flex flex-wrap gap-1">
        {candidats.map((f) => {
          const rang = choisies.indexOf(f.id);
          return (
            <button key={f.id} type="button" disabled={disabled} onClick={() => basculer(f.id)} aria-pressed={rang >= 0}
              className={cn("flex items-center gap-1 rounded-full border py-0.5 pl-0.5 pr-2 text-xs", rang >= 0 ? "border-primary bg-primary/15 font-semibold" : "border-input text-muted-foreground")}>
              <img src={fileUrl({ ...f, collectionName: "hist_fiches" }, "image", "100x100")} alt="" className="h-6 w-6 rounded-full object-cover" />
              {rang >= 0 && <span className="text-primary">{rang + 1}.</span>}{f.nom}
            </button>
          );
        })}
      </div>
      {!auto && <button type="button" disabled={disabled} className="text-xs underline text-muted-foreground" onClick={() => onChange([])}>Revenir au choix automatique</button>}
    </div>
  );
}

function SceneCard({ s, n, total, kind, fiches, candidats, personnages, u, occupe, suivi, onSave, onSon, onIllustrer, onAnnuler, onReecrire }: {
  s: Scene; n: number; total: number; kind?: string; fiches: Fiche[]; candidats: Fiche[]; personnages: Fiche[]; u: Univers; occupe: boolean; suivi: string;
  onSon: (s: Scene, cle: string, son: Blob | null, texte: string) => Promise<void>;
  onSave: (s: Scene, data: Partial<Scene>) => Promise<void>; onIllustrer: (s: Scene) => void; onAnnuler: (s: Scene) => void;
  onReecrire: (s: Scene, consigne: string) => void;
}) {
  const [texte, setTexte] = useState(s.texte);
  const [prompt, setPrompt] = useState(s.prompt_en);
  const [consigne, setConsigne] = useState("");
  const [ouvert, setOuvert] = useState(false);
  const [busy, setBusy] = useState(false);
  const [repliques, setRepliques] = useState<Replique[]>(s.repliques ?? []);
  useEffect(() => { setTexte(s.texte); setPrompt(s.prompt_en); }, [s.texte, s.prompt_en]);
  const gardees = JSON.stringify(s.repliques ?? []);
  useEffect(() => setRepliques(JSON.parse(gardees)), [gardees]);
  const dialogue = repliques.length > 0;
  const complet = dialogue ? assembler(repliques, personnages) : texte;
  const nbSons = Object.keys(s.enregistrements ?? {}).length;
  const maVoix = (quoi: string) => (
    <Enregistreur quoi={quoi} texte={complet} actuel={s.enregistrements?.scene} disabled={busy || occupe || modifie}
      url={s.enregistrements?.scene ? urlSon(s, s.enregistrements.scene.fichier) : ""} onSon={(son) => onSon(s, "scene", son, complet)} />
  );
  const net = (t: string) => (t ?? "").replace(/\r\n?/g, "\n").trim();
  const modifie = (dialogue || gardees !== "[]" ? JSON.stringify(repliques) !== gardees || (!dialogue && net(texte) !== net(s.texte)) : net(texte) !== net(s.texte)) || net(prompt) !== net(s.prompt_en);
  const avec = s.fiches.map((id) => fiches.find((f) => f.id === id)?.nom).filter(Boolean).join(", ");
  const mots = complet.trim() ? complet.trim().split(/\s+/).length : 0;
  if (kind === "entree") {
    // Entrée de menu : seulement le libellé lu par la console ; elle montre l'image de la scène où elle mène
    return (
      <Card className="ml-6 space-y-1 border-primary/40 p-2">
        <div className="flex items-center gap-2">
        <span className="shrink-0 rounded-full bg-muted px-2 py-0.5 text-[10px] font-bold uppercase text-primary">Choix</span>
        <Input value={texte} onChange={(e) => setTexte(e.target.value)} aria-label={`Choix ${n}`} className="h-8 flex-1" />
        {modifie && <Button disabled={busy} onClick={async () => { setBusy(true); try { await onSave(s, { texte }); } finally { setBusy(false); } }}>OK</Button>}
        </div>
        {maVoix(`choix ${n}`)}
      </Card>
    );
  }
  return (
    <Card className="overflow-hidden">
      <div className="relative bg-secondary">
        {s.image
          ? <img src={fileUrl(s, "image")} alt="" className="aspect-[4/3] w-full object-cover" />
          : <div className="flex aspect-[4/3] w-full items-center justify-center text-muted-foreground"><ImageIcon className="h-10 w-10 opacity-40" /></div>}
        <span className="absolute left-2 top-2 rounded-full bg-card/90 px-2 py-0.5 text-xs font-bold">{kind ? `${LIBELLE_NOEUD[kind] ?? kind} · ` : ""}{n} / {total}</span>
        {s.image_job && (
          <div className="absolute inset-x-0 bottom-0 flex items-center gap-2 bg-card/90 p-2 text-xs">
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-primary" />
            <span className="flex-1">{suivi || "Demande envoyée…"}</span>
            <button type="button" onClick={() => onAnnuler(s)} aria-label="Annuler l'image"><X className="h-4 w-4" /></button>
          </div>
        )}
      </div>
      <div className="space-y-2 p-3">
        <p className="font-bold">{s.titre}</p>
        {avec && <p className="text-xs text-muted-foreground">Avec : {avec}</p>}
        {dialogue
          ? <Repliques s={s} repliques={repliques} personnages={personnages} modifie={modifie} disabled={busy || occupe} onChange={setRepliques} onSon={(cle, son, t) => onSon(s, cle, son, t)} />
          : <textarea value={texte} onChange={(e) => setTexte(e.target.value)} rows={8} className={zone} aria-label={`Texte de la scène ${n}`} />}
        <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>{mots} mots · environ {Math.max(1, Math.round(mots / 150))} min de lecture</span>
          <button type="button" className="underline disabled:opacity-50" disabled={busy || occupe} onClick={() => {
            if (dialogue) { setTexte(complet); setRepliques([]); }
            else setRepliques([{ cle: cleNeuve(), qui: "", texte }]);
          }}>{dialogue ? "Revenir à un seul texte" : "Découper en répliques"}</button>
        </div>
        <div className="rounded-lg bg-muted p-2">
          <p className="text-xs font-semibold">Voix de la scène{s.enregistrements?.scene && dialogue ? " (ton enregistrement remplace toutes les répliques)" : ""}</p>
          {maVoix(`scène ${n} entière`)}
          {modifie && <p className="text-xs text-muted-foreground">Enregistre d'abord la scène pour t'enregistrer ou l'écouter.</p>}
          <Ecouter key={s.texte + JSON.stringify(s.enregistrements)} titre="Écouter la scène" disabled={busy || occupe || modifie || !complet.trim()} essai={() => ({ scene: s.id })} />
        </div>
        <details>
          <summary className="cursor-pointer text-xs text-muted-foreground">Description de l'image (anglais)</summary>
          <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={3} className={cn(zone, "mt-1")} aria-label="Description de l'image" />
        </details>
        <References s={s} fiches={fiches} candidats={candidats} disabled={!!s.image_job || busy}
          onChange={async (ids) => { setBusy(true); try { await onSave(s, { references: ids }); } finally { setBusy(false); } }} />
        <ConsigneModifiable titre="Consigne envoyée au dessin" valeur={s.consigne ?? ""} disabled={!!s.image_job || busy}
          auto={promptScene(u, { ...s, prompt_en: prompt, consigne: "" }, referencesScene(s, fiches), fiches)}
          onSave={async (consigne) => { setBusy(true); try { await onSave(s, { consigne }); } finally { setBusy(false); } }} />
        {modifie && (
          <Button className="w-full" disabled={busy} onClick={async () => { setBusy(true); try { await onSave(s, { texte: complet, repliques: repliques.filter((r) => r.texte.trim()), prompt_en: prompt }); } finally { setBusy(false); } }}>
            {busy ? "Enregistrement…" : "Enregistrer la scène"}
          </Button>
        )}
        <div className="grid grid-cols-2 gap-2">
          <Button variant="outline" disabled={!!s.image_job || !prompt.trim() || modifie} onClick={() => onIllustrer(s)}>
            <Sparkles className="h-4 w-4" />{s.image ? "Redessiner" : "Illustrer"}
          </Button>
          <Button variant="outline" disabled={occupe} onClick={() => setOuvert((v) => !v)}><PenLine className="h-4 w-4" />Réécrire</Button>
        </div>
        {ouvert && (
          <div className="space-y-2 rounded-lg bg-muted p-2">
            <Input value={consigne} onChange={(e) => setConsigne(e.target.value)} placeholder="Consigne (facultatif) : plus drôle, plus court…" />
            <Button className="w-full" disabled={occupe} onClick={() => {
              if (nbSons && !window.confirm(`Réécrire la scène efface ${nbSons > 1 ? `ses ${nbSons} voix enregistrées` : "sa voix enregistrée"}. Continuer ?`)) return;
              onReecrire(s, consigne); setOuvert(false); setConsigne(""); }}>
              <Wand2 className="h-4 w-4" />Réécrire cette scène
            </Button>
          </div>
        )}
      </div>
    </Card>
  );
}

/** Les voix enregistrées d'une réplique retirée partent avec elle. */
function sonsRestants(s: Scene, repliques?: Replique[] | null): Partial<Scene> {
  if (!repliques || !s.enregistrements) return {};
  const garde = Object.fromEntries(Object.entries(s.enregistrements).filter(([c]) => c === "scene" || repliques.some((r) => r.cle === c)));
  const fichiers = Object.values(garde).map((e) => e.fichier);
  return { enregistrements: garde, sons: (s.sons ?? []).filter((f) => fichiers.includes(f)) };
}

export default function HistoirePage({ univers, id }: { univers: string; id: string }) {
  const [u, setU] = useState<Univers | null>(null);
  const [depots, setDepots] = useState<Depot[]>([]);
  useEffect(() => { lireDepots().then(setDepots).catch(() => undefined); }, []);
  const [fiches, setFiches] = useState<Fiche[]>([]);
  const [h, setH] = useState<Histoire | null>(null);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [publication, setPublication] = useState("");
  const [sd, setSd] = useState("");
  const [suivis, setSuivis] = useState<Record<string, string>>({});
  // Brouillon de l'idée et du plan (enregistré avant chaque travail du conteur)
  const [idee, setIdee] = useState({ titre: "", idee: "", age: 6, nb_scenes: 8, fiches: [] as string[], mode: "simple" as Histoire["mode"], recits: 2, defi: [] as Defi[], dialogues: false });
  const [plan, setPlan] = useState<PlanScene[]>([]);
  const [annonce, setAnnonce] = useState("");
  const [description, setDescription] = useState("");
  const hRef = useRef<Histoire | null>(null);
  hRef.current = h;

  const appliquer = useCallback((n: Histoire) => {
    setH(n);
    setIdee({ titre: n.titre, idee: n.idee, age: n.age || 6, nb_scenes: n.nb_scenes || 8, fiches: n.fiches || [], mode: n.mode || "simple", recits: n.recits ?? 2, defi: lireDefis(n.defi, n.nb_scenes || 3), dialogues: !!n.dialogues });
    setPlan(avecCles(n.plan));
    setAnnonce(n.annonce);
    setDescription(n.description);
  }, []);

  const recharger = useCallback(async () => {
    const [n, sc] = await Promise.all([getHistoire(id), listScenes(id)]);
    appliquer(n);
    setScenes(sc);
  }, [id, appliquer]);

  useEffect(() => {
    getUnivers(univers).then(setU).catch((e) => setErr(messageErreur(e)));
    listFiches(univers).then(setFiches).catch(() => undefined);
    recharger().catch((e) => setErr(messageErreur(e, "Histoire introuvable")));
  }, [univers, recharger]);

  // Brouillon de l'idée enregistré tout seul (idée, titre, âge, mode, fiches choisies) : on peut partir créer
  // une fiche et revenir sans rien retaper.
  useEffect(() => {
    if (!h || h.travail) return;
    const avant = { titre: h.titre, idee: h.idee, age: h.age || 6, nb_scenes: h.nb_scenes || 8, fiches: h.fiches || [], mode: h.mode || "simple", recits: h.recits ?? 2, defi: lireDefis(h.defi, h.nb_scenes || 3), dialogues: !!h.dialogues };
    if (JSON.stringify(avant) === JSON.stringify(idee)) return;
    const t = window.setTimeout(() => {
      saveHistoire(h.id, idee).then((n) => setH((x) => (x && x.id === n.id ? { ...x, ...idee, updated: n.updated } : x))).catch(() => undefined);
    }, 800);
    return () => window.clearTimeout(t);
  }, [idee, h]);

  // Suivi du conteur : tant qu'un travail est affiché, relire l'histoire (et les scènes à la fin).
  useEffect(() => {
    if (!h?.travail) return;
    const t = window.setInterval(async () => {
      try {
        const n = await getHistoire(id);
        if (!n.travail) await recharger(); // fini : plan et scènes à jour (le brouillon est remplacé)
        else { setH(n); setScenes(await listScenes(id)); }
      } catch { /* réseau : on réessaie */ }
    }, 4000);
    return () => window.clearInterval(t);
  }, [h?.travail, id, recharger]);

  // Suivi des images en cours (scènes + couverture) : un seul appel à la file toutes les 5 s.
  const jobs = [...scenes.filter((s) => s.image_job).map((s) => s.image_job), h?.couverture_job, h?.ecran_titre_job].filter(Boolean).join(",");
  useEffect(() => {
    if (!jobs) return;
    let stop = false;
    let timer = 0;
    const tour = async () => {
      try {
        const { jobs: liste, message } = await listeTravaux();
        if (stop) return;
        const etat: Record<string, string> = {};
        for (const s of scenes.filter((x) => x.image_job)) {
          const j = liste.find((x) => x.id === s.image_job);
          if (!j) { const m = await saveScene(s.id, { image_job: "" }); setScenes((l) => l.map((x) => (x.id === m.id ? m : x))); continue; }
          if (j.status === "done") {
            const blob = await imageTravail(j.id);
            const m = await saveScene(s.id, { image_job: "", ordre: s.ordre }, blob);
            await supprimerTravail(j.id);
            setScenes((l) => l.map((x) => (x.id === m.id ? m : x)));
          } else if (j.status === "error") {
            const m = await saveScene(s.id, { image_job: "" });
            setScenes((l) => l.map((x) => (x.id === m.id ? m : x)));
            setErr(`Scène ${s.ordre} : ${j.error || "l'image n'a pas pu être dessinée."}`);
          } else etat[s.id] = message || LIBELLES[j.status] || j.status;
        }
        const cur = hRef.current;
        for (const [champ, cle, nom] of [["couverture", "couverture_job", "Couverture"], ["ecran_titre", "ecran_titre_job", "Écran titre"]] as const) {
          const jid = cur?.[cle];
          if (!cur || !jid) continue;
          const j = liste.find((x) => x.id === jid);
          if (!j || j.status === "error") {
            appliquer(await saveHistoire(cur.id, { [cle]: "" }));
            if (j) setErr(`${nom} : ${j.error || "échec du dessin."}`);
          } else if (j.status === "done") {
            const blob = await imageTravail(j.id);
            appliquer(await saveHistoire(cur.id, { [cle]: "" }, blob, champ));
            await supprimerTravail(j.id);
          } else etat[champ] = message || LIBELLES[j.status] || j.status;
        }
        setSuivis(etat);
      } catch (e: any) {
        if (!stop) setSuivis({ erreur: `File d'images injoignable, nouvel essai… (${e?.message || e})` });
      }
      if (!stop) timer = window.setTimeout(tour, 5000);
    };
    tour();
    return () => { stop = true; window.clearTimeout(timer); };
  }, [jobs]); // eslint-disable-line react-hooks/exhaustive-deps

  if (err && !h) return <p role="alert" className="text-sm text-destructive">{err}</p>;
  if (!h || !u) return <p className="text-sm text-muted-foreground">Chargement…</p>;

  const occupe = !!h.travail && !travailBloque(h);
  const inter = plan.some((p) => p.kind);
  const lancer = async (travail: Travail, donnees: Partial<Histoire>, extra: Record<string, unknown> = {}) => {
    setErr(""); setMsg("");
    try {
      appliquer(await saveHistoire(h.id, { ...donnees, travail: "Envoi au conteur…", erreur: "" }));
      await conteur(travail, h.id, extra);
      appliquer(await getHistoire(h.id));
    } catch (e: any) {
      setErr(messageErreur(e, String(e)));
      appliquer(await saveHistoire(h.id, { travail: "" }).catch(() => h));
    }
  };
  const brouillonPlan = { plan, annonce, description, titre: idee.titre };
  const enregistrer = async (data: Partial<Histoire>) => {
    setErr("");
    try { appliquer(await saveHistoire(h.id, data)); setMsg("Enregistré."); window.setTimeout(() => setMsg(""), 2000); }
    catch (e) { setErr(messageErreur(e)); }
  };

  const illustrer = async (s: Scene) => {
    setErr("");
    try {
      const refs = referencesScene(s, fiches);
      const urls = refs.map((f) => fileUrl({ ...f, collectionName: "hist_fiches" }, "image"));
      const job = await demanderDessin(promptScene(u, s, refs, fiches), ...TAILLE_SCENE, urls);
      const m = await saveScene(s.id, { image_job: job });
      setScenes((l) => l.map((x) => (x.id === m.id ? m : x)));
    } catch (e) { setErr(messageErreur(e, `Scène ${s.ordre} : image impossible`)); }
  };
  const illustrerTout = async () => { for (const s of scenes.filter((x) => !x.image && !x.image_job && x.prompt_en)) await illustrer(s); };
  const annulerScene = async (s: Scene) => {
    await supprimerTravail(s.image_job);
    const m = await saveScene(s.id, { image_job: "" });
    setScenes((l) => l.map((x) => (x.id === m.id ? m : x)));
  };
  const couverture = async () => {
    setErr("");
    try {
      const refs = referencesScene({ fiches: h.fiches, references: h.references_couverture }, fiches);
      const urls = refs.map((f) => fileUrl({ ...f, collectionName: "hist_fiches" }, "image"));
      const job = await demanderDessin(promptCouverture(u, h, refs, fiches), ...TAILLE_COUVERTURE, urls);
      appliquer(await saveHistoire(h.id, { couverture_job: job }));
    } catch (e) { setErr(messageErreur(e, "Couverture impossible")); }
  };
  const ecranTitre = async () => {
    setErr("");
    try {
      const refs = referencesScene({ fiches: h.fiches, references: h.references_couverture }, fiches);
      const urls = refs.map((f) => fileUrl({ ...f, collectionName: "hist_fiches" }, "image"));
      const job = await demanderDessin(promptEcranTitre(u, h, refs, fiches), ...TAILLE_TITRE, urls);
      appliquer(await saveHistoire(h.id, { ecran_titre_job: job }));
    } catch (e) { setErr(messageErreur(e, "Écran titre impossible")); }
  };
  const supprimer = async () => {
    if (!window.confirm(`Supprimer l'histoire « ${h.titre || "sans titre"} » et ses scènes POUR TOUS LES COMPTES ?`)) return;
    await deleteHistoire(h.id);
    go(`/u/${univers}/histoires`);
  };

  const personnages = h.fiches.map((x) => fiches.find((f) => f.id === x)).filter((f): f is Fiche => f?.type === "personnage");
  const sansImage = scenes.filter((s) => !s.image && !s.image_job && s.prompt_en).length;
  const ecrites = scenes.filter((s) => s.texte.trim()).length;
  const aEcrire = inter ? plan.filter((p) => p.kind !== "aiguillage").length : plan.length;
  const sim = inter ? simuler(plan, 500) : null;
  const suite = (p: PlanScene[]) => p.map((x) => x.cle).join();
  const rangement = scenes.length > 0 && suite(plan) !== suite(avecCles(h.plan)); // étapes déplacées ou retirées : les scènes suivent
  const planModifie = JSON.stringify(plan) !== JSON.stringify(avecCles(h.plan)) || annonce !== h.annonce || description !== h.description || idee.titre !== h.titre;

  return (
    <div className="space-y-4">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted-foreground">{u.nom} · histoire {inter ? "interactive" : "simple"}</p>
          <h1 className="text-2xl font-extrabold">{h.titre || "Nouvelle histoire"}</h1>
        </div>
        {h.proprietaire === currentUser()?.id && (
          <Button size="icon" variant="ghost" onClick={supprimer} aria-label="Supprimer l'histoire"><Trash2 className="h-4 w-4" /></Button>
        )}
      </div>

      {h.travail && (
        <Card className="flex items-center gap-3 border-primary/50 p-3 text-sm" role="status">
          <Loader2 className={cn("h-5 w-5 shrink-0 text-primary", occupe && "animate-spin")} />
          <div className="min-w-0 flex-1">
            <p className="font-semibold">{h.travail}</p>
            {occupe
              ? <p className="text-xs text-muted-foreground">Le conteur travaille sur le serveur : tu peux fermer l'appli. Le réveil du modèle peut prendre 3 min.</p>
              : <p className="text-xs text-muted-foreground">Plus de nouvelles depuis 20 min (serveur redémarré ?).</p>}
          </div>
          {!occupe && <Button variant="outline" onClick={() => enregistrer({ travail: "" })}>Débloquer</Button>}
        </Card>
      )}
      {(err || h.erreur) && <p role="alert" className="rounded-lg bg-destructive/10 p-2 text-sm text-destructive">{err || h.erreur}</p>}
      {msg && <p className="text-sm text-success">{msg}</p>}

      <Section n={1} titre="L'idée">
        <div className="space-y-1">
          <Label htmlFor="h-idee">De quoi parle l'histoire ?</Label>
          <textarea id="h-idee" rows={4} value={idee.idee} onChange={(e) => setIdee({ ...idee, idee: e.target.value })} className={zone}
            placeholder="Ex. : Ardoise trouve un œuf qui chante la nuit et cherche à qui il appartient…" />
        </div>
        <div className="space-y-1">
          <Label htmlFor="h-titre">Titre (facultatif, sinon le conteur en propose un)</Label>
          <Input id="h-titre" value={idee.titre} onChange={(e) => setIdee({ ...idee, titre: e.target.value })} />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div className="space-y-1"><Label htmlFor="h-age">Âge</Label>
            <Input id="h-age" type="number" min={3} max={14} value={idee.age} onChange={(e) => setIdee({ ...idee, age: Number(e.target.value) || 6 })} /></div>
          <div className="space-y-1"><Label htmlFor="h-nb">{idee.mode === "interactive" ? "Étapes à choix" : "Scènes"}</Label>
            {idee.mode === "interactive"
              ? <Input id="h-nb" type="number" min={2} max={6} value={idee.nb_scenes} onChange={(e) => setIdee({ ...idee, nb_scenes: Math.max(2, Math.min(6, Number(e.target.value) || 3)) })} />
              : <Input id="h-nb" type="number" min={3} max={20} value={idee.nb_scenes} onChange={(e) => setIdee({ ...idee, nb_scenes: Number(e.target.value) || 8 })} />}</div>
        </div>
        <div className="space-y-1">
          <Label>Type d'histoire</Label>
          <div className="grid grid-cols-2 gap-2 text-sm" role="radiogroup">
            {(["simple", "interactive"] as const).map((m) => (
              <button key={m} type="button" role="radio" aria-checked={idee.mode === m} disabled={occupe}
                onClick={() => setIdee({ ...idee, mode: m, nb_scenes: m === "interactive" ? Math.min(idee.nb_scenes, 3) : Math.max(idee.nb_scenes, 6) })}
                className={cn("rounded-lg border p-2 text-center", idee.mode === m ? "border-primary bg-primary/15 font-semibold" : "border-input text-muted-foreground")}>
                {m === "simple" ? "Simple" : "Interactive"}
              </button>
            ))}
          </div>
          {idee.mode === "interactive" && (
            <p className="text-xs text-muted-foreground">
              Quête à choix : à chaque étape, 2 choix (une bonne idée, une moins bonne). Les objets cochés plus bas se trouvent en chemin
              et ouvrent un 3e choix plus loin. Deux fins selon les bonnes idées. Entre deux choix, des scènes de récit (communes à
              tous les chemins) font avancer l'histoire. Une étape fait environ 5 scènes, plus les scènes de récit.
            </p>
          )}
          {idee.mode === "interactive" && (
            <DefisEnChemin defis={idee.defi.filter((d) => d.etape <= idee.nb_scenes)} etapes={idee.nb_scenes} disabled={occupe}
              fiches={fiches.filter((f) => idee.fiches.includes(f.id) && f.type === "personnage")} onChange={(defi) => setIdee({ ...idee, defi })} />
          )}
          {idee.mode === "interactive" && (
            <div className="space-y-1 pt-1">
              <Label htmlFor="h-recits">Scènes de récit entre les choix</Label>
              <Input id="h-recits" type="number" min={0} max={3} value={idee.recits} disabled={occupe}
                onChange={(e) => setIdee({ ...idee, recits: Math.max(0, Math.min(3, Number(e.target.value) || 0)) })} />
            </div>
          )}
        </div>
        <label className="flex items-start gap-2 rounded-lg border border-input p-2 text-sm">
          <input type="checkbox" checked={idee.dialogues} disabled={occupe} onChange={(e) => setIdee({ ...idee, dialogues: e.target.checked })} className="mt-0.5 h-4 w-4 accent-primary" />
          <span><b>Avec des dialogues</b><span className="block text-xs text-muted-foreground">
            Les personnages choisis plus bas parlent, chacun avec sa voix (réglée dans sa fiche), et le conteur raconte le reste. Vaut pour les
            scènes écrites ensuite : une scène déjà écrite change avec « Réécrire ».</span></span>
        </label>
        <div className="space-y-1">
          <Label>Qui et où ? (touche pour choisir)</Label>
          <ChoixFiches fiches={fiches} choisies={idee.fiches} onChange={(ids) => setIdee({ ...idee, fiches: ids })} disabled={occupe} />
        </div>
        <Button className="w-full" disabled={occupe || !idee.idee.trim()}
          onClick={() => {
            if (plan.length && !window.confirm("Remplacer TOUT le plan, même les étapes verrouillées ? Les scènes déjà écrites, leurs images et leurs enregistrements seront effacés. Pour garder des étapes, verrouille-les et utilise « Refaire » dans le plan.")) return;
            lancer("plan", idee);
          }}>
          <Sparkles className="h-4 w-4" />{plan.length ? "Proposer un autre plan" : "Proposer un plan"}
        </Button>
      </Section>

      {(plan.length > 0 || h.plan) && (
        <Section n={2} titre="Le plan">
          <div className="space-y-1"><Label htmlFor="h-t2">Titre</Label><Input id="h-t2" value={idee.titre} onChange={(e) => setIdee({ ...idee, titre: e.target.value })} /></div>
          <div className="space-y-1"><Label htmlFor="h-ann">Annonce (lue au début)</Label><Input id="h-ann" value={annonce} onChange={(e) => setAnnonce(e.target.value)} />
            <Enregistreur quoi="annonce" texte={annonce} disabled={occupe || annonce !== h.annonce} url={h.annonce_son ? urlSon(h, h.annonce_son) : ""}
              actuel={h.annonce_son ? { fichier: h.annonce_son, texte: h.annonce_lue ?? "" } : undefined}
              onSon={async (son) => { const n = await enregistrerAnnonce(h, son, annonce); setH((x) => (x ? { ...x, annonce_son: n.annonce_son, annonce_lue: n.annonce_lue } : x)); }} /></div>
          <div className="space-y-1"><Label htmlFor="h-desc">Présentation (pour le store)</Label>
            <textarea id="h-desc" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} className={zone} /></div>
          {inter && !!plan[0]?.arc?.length && (
            <div className="space-y-1 rounded-lg bg-muted p-2 text-sm">
              <p className="font-semibold">Arc de l'histoire</p>
              <ol className="list-decimal space-y-0.5 pl-5 text-muted-foreground">{plan[0].arc.map((a, i) => <li key={i}>{a}</li>)}</ol>
            </div>
          )}
          <PlanEditeur plan={plan} disabled={occupe} onChange={setPlan} ecrites={new Set(scenes.filter((s) => s.texte.trim()).map(cleScene))}
            onAction={(a) => lancer("plan", { ...idee, ...brouillonPlan }, { ...a })} />
          {sim && (
            <p className="rounded-lg bg-muted p-2 text-xs">
              Vérifié : pas d'impasse, les deux fins sont atteignables. En jouant au hasard : belle fin {sim.fin_belle ?? 0} %, fin douce {sim.fin_douce ?? 0} %.
            </p>
          )}
          <div className="grid grid-cols-2 gap-2">
            <Button variant="outline" className="h-auto min-h-10 whitespace-normal py-2 leading-tight" disabled={!planModifie || occupe} onClick={() => (rangement ? lancer("ranger", brouillonPlan) : enregistrer(brouillonPlan))}>Enregistrer le plan</Button>
            <Button className="h-auto min-h-10 whitespace-normal py-2 leading-tight" disabled={occupe || !plan.length} onClick={() => lancer("ecrire", brouillonPlan)}>
              <PenLine className="h-4 w-4" />{ecrites ? "Écrire les manquantes" : "Écrire les scènes"}
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">Environ 20 s par scène. Une scène déjà écrite n'est pas réécrite : utilise « Réécrire » sur la scène.</p>
        </Section>
      )}

      {scenes.length > 0 && (
        <Section n={3} titre={`Les scènes (${ecrites}/${aEcrire || scenes.length})`} className="bg-transparent p-0 shadow-none border-0">
          {sansImage > 0 && (
            <Button variant="outline" className="w-full" onClick={illustrerTout}><Sparkles className="h-4 w-4" />Illustrer les {sansImage} scènes sans image</Button>
          )}
          {suivis.erreur && <p className="text-xs text-muted-foreground">{suivis.erreur}</p>}
          <div className="space-y-3">
            {scenes.map((s, i) => (
              <SceneCard key={s.id} s={s} n={i + 1} total={scenes.length} kind={inter ? plan[s.ordre - 1]?.kind : undefined} fiches={fiches} u={u} occupe={occupe} suivi={suivis[s.id] || ""}
                candidats={[...s.fiches, ...h.fiches.filter((x) => !s.fiches.includes(x))].map((id) => fiches.find((f) => f.id === id)).filter((f): f is Fiche => !!f && !!f.image && !(f.type === "objet" && usageObjet(f) === "jauge"))}
                personnages={[...personnages, ...fiches.filter((f) => f.type === "personnage" && !personnages.includes(f) && s.repliques?.some((x) => x.qui === f.id))]}
                onSon={async (sc, cle, son, texte) => { const m = await enregistrerSon(sc, cle, son, texte); setScenes((l) => l.map((x) => (x.id === m.id ? m : x))); }}
                onSave={async (sc, data) => { const m = await saveScene(sc.id, { ...data, ...sonsRestants(sc, data.repliques) }); setScenes((l) => l.map((x) => (x.id === m.id ? m : x))); }}
                onIllustrer={illustrer} onAnnuler={annulerScene}
                onReecrire={(sc, consigne) => lancer("ecrire", {}, { cle: cleScene(sc), consigne })} />
            ))}
          </div>
        </Section>
      )}

      {scenes.length > 0 && (
        <Section n={4} titre="Couverture et pack Telmi">
          <div className="flex gap-3">
            <div className="relative h-28 w-28 shrink-0 overflow-hidden rounded-lg bg-secondary">
              {h.couverture
                ? <img src={fileUrl(h, "couverture", "160x160")} alt="Couverture" className="h-full w-full object-cover" />
                : <div className="flex h-full items-center justify-center text-muted-foreground"><ImageIcon className="h-8 w-8 opacity-40" /></div>}
              {h.couverture_job && <div className="absolute inset-0 flex items-center justify-center bg-card/70"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>}
            </div>
            <div className="min-w-0 flex-1 space-y-2 text-sm">
              <p className="text-muted-foreground">{h.couverture_job ? (suivis.couverture || "Demande envoyée…") : h.couverture ? "Couverture de l'histoire (512×512 dans le pack)." : "Sans couverture, la première image sert de couverture."}</p>
              <Button variant="outline" disabled={!!h.couverture_job} onClick={couverture}><Sparkles className="h-4 w-4" />{h.couverture ? "Redessiner" : "Dessiner la couverture"}</Button>
            </div>
          </div>
          <div className="flex gap-3">
            <div className="relative aspect-[4/3] w-28 shrink-0 overflow-hidden rounded-lg bg-secondary">
              {h.ecran_titre
                ? <img src={fileUrl(h, "ecran_titre", "320x240")} alt="Écran titre" className="h-full w-full object-cover" />
                : <div className="flex h-full items-center justify-center text-muted-foreground"><ImageIcon className="h-8 w-8 opacity-40" /></div>}
              {h.ecran_titre_job && <div className="absolute inset-0 flex items-center justify-center bg-card/70"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>}
            </div>
            <div className="min-w-0 flex-1 space-y-2 text-sm">
              <p className="text-muted-foreground">{h.ecran_titre_job ? (suivis.ecran_titre || "Demande envoyée…") : h.ecran_titre ? "Écran titre, la première case affichée dans Telmi (640×480)." : "Sans écran titre, la couverture est posée sur un fond flou."}</p>
              <Button variant="outline" disabled={!!h.ecran_titre_job} onClick={ecranTitre}><Sparkles className="h-4 w-4" />{h.ecran_titre ? "Redessiner" : "Dessiner l'écran titre"}</Button>
            </div>
          </div>
          {u && (
            <>
              <References s={{ fiches: h.fiches, references: h.references_couverture }} fiches={fiches} disabled={!!h.couverture_job}
                candidats={h.fiches.map((id) => fiches.find((f) => f.id === id)).filter((f): f is Fiche => !!f && !!f.image && !(f.type === "objet" && usageObjet(f) === "jauge"))}
                onChange={(ids) => enregistrer({ references_couverture: ids })} />
              <ConsigneModifiable titre="Consigne envoyée au dessin (couverture)" valeur={h.consigne_couverture ?? ""} disabled={!!h.couverture_job}
                auto={promptCouverture(u, { ...h, consigne_couverture: "" }, referencesScene({ fiches: h.fiches, references: h.references_couverture }, fiches), fiches)}
                onSave={(v) => enregistrer({ consigne_couverture: v })} />
              <ConsigneModifiable titre="Consigne envoyée au dessin (écran titre)" valeur={h.consigne_titre ?? ""} disabled={!!h.ecran_titre_job}
                auto={promptEcranTitre(u, { ...h, consigne_titre: "" }, referencesScene({ fiches: h.fiches, references: h.references_couverture }, fiches), fiches)}
                onSave={(v) => enregistrer({ consigne_titre: v })} />
            </>
          )}
          <ChoixVoix h={h} personnages={personnages} univers={univers} disabled={occupe} onSave={(d) => saveHistoire(h.id, d).then((n) => setH((x) => (x && x.id === n.id ? { ...x, ...d, updated: n.updated } : x))).catch((e) => setErr(messageErreur(e)))} />
          <Button className="w-full" size="lg" disabled={occupe || ecrites < scenes.length} onClick={() => lancer("pack", {})}>
            <Package className="h-5 w-5" />{h.pack ? "Refaire le pack" : "Fabriquer le pack Telmi"}
          </Button>
          <p className="text-xs text-muted-foreground">Voix lues par Piper (sauf celles que tu as enregistrées), images réduites en 640×480. Compte environ 5 s par scène.</p>
          {h.pack && (
            <a href={fileUrl(h, "pack")} download className="flex h-10 items-center justify-center gap-2 rounded-lg border border-input bg-card text-sm font-semibold">
              <Download className="h-4 w-4" />Télécharger le pack (à glisser dans Telmi Sync)
            </a>
          )}
          {h.pack && (
            <Button variant="outline" className="w-full" disabled={!!sd} onClick={async () => {
              setErr(""); setSd("Préparation du zip pour la carte SD…");
              try { await telechargerSd(h.id); } catch (e) { setErr(messageErreur(e)); } finally { setSd(""); }
            }}>
              {sd ? <Loader2 className="h-4 w-4 animate-spin" /> : <HardDrive className="h-4 w-4" />}{sd || "Zip pour la carte SD (sans Telmi Sync)"}
            </Button>
          )}
          {h.pack && copieDirectePossible() && (
            <Button variant="outline" className="w-full" disabled={!!sd} onClick={async () => {
              setErr(""); setMsg(""); setSd("Choisis la racine de la carte SD…");
              try { const d = await copierSurCarte(h.id, setSd); setMsg(`Copié sur la carte : Stories/${d}`); }
              catch (e: any) { if (e?.name !== "AbortError") setErr(messageErreur(e)); } finally { setSd(""); }
            }}>
              <HardDrive className="h-4 w-4" />Copier sur la carte SD
            </Button>
          )}
          {h.pack && <p className="text-xs text-muted-foreground">Carte SD : extraire ce zip à la racine de la carte (il contient déjà le dossier Stories et le bon nom ; remplace l'ancienne version si on te le demande).</p>}
          {h.pack && u && depotDe(depots, u.store)?.admin && (
            <Button variant="outline" className="w-full" disabled={occupe || !!publication} onClick={async () => {
              setErr(""); setMsg(""); setPublication("Publication sur le store (envoi du zip à GitHub)…");
              try {
                const { pack, nom } = await publierHistoire(h.id);
                appliquer(await getHistoire(h.id));
                setMsg(`Publié sur « ${nom} », version ${pack.version}. Telmi Sync la verra d'ici 5 minutes.`);
              } catch (e) { setErr(messageErreur(e)); } finally { setPublication(""); }
            }}>
              {publication ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}{publication || `Publier sur « ${depotDe(depots, u.store)?.nom} »`}
            </Button>
          )}
          {h.pack && <p className="text-xs text-muted-foreground"><RefreshCw className="mr-1 inline h-3 w-3" />Après une modification, refais le pack avant de le télécharger.</p>}
        </Section>
      )}
    </div>
  );
}
