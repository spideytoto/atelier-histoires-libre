import { useEffect, useRef, useState } from "react";
import { FileAudio, Loader2, Mic, Square, Trash2, Volume2 } from "lucide-react";
import { Button, Input, Label } from "./ui";
import { Enregistrement, Essai, VOIX_PIPER, ecouter } from "../lib/voix";
import { cn } from "../lib/utils";

const liste = "h-9 w-full rounded-md border border-input bg-background px-2 text-sm";

/** Voix Piper ; `vide` ajoute un premier choix sans voix (« Comme le conteur »). */
export function SelectVoix({ id, valeur, vide, disabled, onChange }: { id: string; valeur: string; vide?: string; disabled?: boolean; onChange: (v: string) => void }) {
  const connue = (!valeur && !!vide) || VOIX_PIPER.some((x) => x.v === valeur);
  const [autre, setAutre] = useState(false);
  const [nom, setNom] = useState(connue ? "" : valeur);
  const libre = autre || !connue;
  return (
    <div className="space-y-2">
      <select id={id} value={libre ? "__autre__" : valeur} disabled={disabled} className={liste}
        onChange={(e) => { if (e.target.value === "__autre__") { setAutre(true); setNom(connue ? "" : valeur); } else { setAutre(false); onChange(e.target.value); } }}>
        {vide && <option value="">{vide}</option>}
        {VOIX_PIPER.map((x) => <option key={x.v} value={x.v}>{x.t}</option>)}
        <option value="__autre__">Autre, par son nom…</option>
      </select>
      {libre && (
        <div className="flex gap-2">
          <Input value={nom} placeholder="ex. fr_FR-mls-medium#12" aria-label="Nom de la voix" disabled={disabled} onChange={(e) => setNom(e.target.value)} className="flex-1" />
          <Button type="button" variant="outline" disabled={disabled || !nom.trim() || nom.trim() === valeur} onClick={() => onChange(nom.trim())}>Utiliser</Button>
        </div>
      )}
    </div>
  );
}

export function Ecouter({ essai, titre, disabled, className }: { essai: () => Essai; titre: string; disabled?: boolean; className?: string }) {
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  return (
    <div className={cn("space-y-1", className)}>
      <Button type="button" variant="outline" className="w-full" disabled={disabled || busy} onClick={async () => {
        setBusy(true); setErr(""); setUrl("");
        try { setUrl(URL.createObjectURL(await ecouter(essai()))); } catch (e: any) { setErr(e?.message || "Voix impossible"); } finally { setBusy(false); }
      }}>
        {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Volume2 className="h-4 w-4" />}{busy ? "Préparation de la voix…" : titre}
      </Button>
      {url && <audio src={url} controls autoPlay className="h-9 w-full" />}
      {err && <p role="alert" className="text-xs text-destructive">{err}</p>}
    </div>
  );
}

export interface ReglagesVoix { voix: string; hauteur: number; vitesse: number }

/** Voix d'un personnage dans les dialogues. */
export function VoixPersonnage({ nom, v, disabled, onChange }: { nom: string; v: ReglagesVoix; disabled?: boolean; onChange: (v: Partial<ReglagesVoix>) => void }) {
  const signe = v.hauteur > 0 ? "+" : "";
  return (
    <div className="space-y-2 rounded-lg border border-input p-2">
      <Label htmlFor="v-voix">Voix dans les dialogues</Label>
      <SelectVoix id="v-voix" valeur={v.voix} vide="Comme le conteur" disabled={disabled} onChange={(voix) => onChange({ voix })} />
      <div className="grid gap-2 sm:grid-cols-2">
        <div className="space-y-1">
          <Label htmlFor="v-hauteur">Hauteur : {v.hauteur === 0 ? "normale" : `${signe}${v.hauteur} (${v.hauteur > 0 ? "plus aiguë" : "plus grave"})`}</Label>
          <input id="v-hauteur" type="range" min={-6} max={6} step={1} value={v.hauteur} disabled={disabled} className="h-9 w-full accent-primary" onChange={(e) => onChange({ hauteur: Number(e.target.value) })} />
        </div>
        <div className="space-y-1">
          <Label htmlFor="v-vitesse">Vitesse : {v.vitesse.toFixed(2)}×</Label>
          <input id="v-vitesse" type="range" min={0.7} max={1.4} step={0.05} value={v.vitesse} disabled={disabled} className="h-9 w-full accent-primary" onChange={(e) => onChange({ vitesse: Number(e.target.value) })} />
        </div>
      </div>
      <Ecouter titre="Essayer cette voix" disabled={disabled} essai={() => ({ ...v, texte: `Bonjour ! Je suis ${nom.trim() || "un personnage"}. Tu viens à l'aventure avec moi ?` })} />
      <p className="text-xs text-muted-foreground">
        Il y a peu de voix françaises : change la hauteur pour que deux personnages avec la même voix se distinguent (petit animal vers +4, géant
        vers −4). La vitesse s'ajoute à celle de l'histoire. Une voix choisie pour la première fois est téléchargée (environ 60 Mo).
      </p>
    </div>
  );
}

const texteNet = (t: string) => t.replace(/\s+/g, " ").trim();

/** Micro ou fichier audio à la place de Piper, avec le texte lu ce jour-là pour signaler un changement. */
export function Enregistreur({ quoi, texte, actuel, url, disabled, onSon }: {
  quoi: string; texte: string; actuel?: Enregistrement; url: string; disabled?: boolean; onSon: (son: Blob | null) => Promise<void>;
}) {
  const [secondes, setSecondes] = useState(-1); // -1 : pas d'enregistrement en cours
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const appareil = useRef<MediaRecorder | null>(null);
  const champ = useRef<HTMLInputElement>(null);
  const micro = window.isSecureContext && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder === "function";

  useEffect(() => {
    if (secondes < 0) return;
    const t = window.setTimeout(() => setSecondes((s) => s + 1), 1000);
    return () => window.clearTimeout(t);
  }, [secondes]);
  // Page quittée pendant l'enregistrement : le micro est rendu et rien n'est envoyé
  useEffect(() => () => {
    const a = appareil.current;
    if (a && a.state !== "inactive") { a.onstop = null; a.stop(); }
    a?.stream.getTracks().forEach((p) => p.stop());
  }, []);

  const envoyer = async (son: Blob | null) => {
    setBusy(true); setErr("");
    try { await onSon(son); } catch (e: any) { setErr(e?.message || "Enregistrement impossible"); } finally { setBusy(false); }
  };
  const demarrer = async () => {
    setErr("");
    try {
      const flux = await navigator.mediaDevices.getUserMedia({ audio: true });
      const a = new MediaRecorder(flux);
      const morceaux: Blob[] = [];
      a.ondataavailable = (e) => { if (e.data.size) morceaux.push(e.data); };
      a.onstop = () => {
        flux.getTracks().forEach((p) => p.stop());
        setSecondes(-1);
        if (morceaux.length) envoyer(new Blob(morceaux, { type: a.mimeType || morceaux[0].type }));
      };
      appareil.current = a;
      a.start();
      setSecondes(0);
    } catch (e: any) {
      setErr(e?.name === "NotAllowedError" ? "Micro refusé : autorise-le dans le navigateur (icône à gauche de l'adresse)."
        : e?.name === "NotFoundError" ? "Aucun micro trouvé." : `Micro impossible : ${e?.message || e}`);
    }
  };
  const change = !!actuel && texteNet(actuel.texte) !== texteNet(texte);
  const enCours = secondes >= 0;
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-1">
        {micro && !enCours && (
          <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={disabled || busy} onClick={demarrer} aria-label={`Enregistrer ma voix : ${quoi}`}>
            <Mic className="h-4 w-4" />{actuel ? "Refaire" : "Ma voix"}
          </Button>
        )}
        {enCours && (
          <Button type="button" variant="destructive" className="h-8 px-2 text-xs" onClick={() => appareil.current?.stop()}>
            <Square className="h-4 w-4" />Arrêter ({Math.floor(secondes / 60)}:{String(secondes % 60).padStart(2, "0")})
          </Button>
        )}
        {!enCours && (
          <Button type="button" variant="ghost" className="h-8 px-2 text-xs" disabled={disabled || busy} onClick={() => champ.current?.click()} aria-label={`Fichier audio : ${quoi}`}>
            <FileAudio className="h-4 w-4" />{micro ? "Fichier" : actuel ? "Autre fichier audio" : "Ma voix (fichier audio)"}
          </Button>
        )}
        <input ref={champ} type="file" accept="audio/*,.m4a,.mp3,.wav,.ogg,.opus,.webm,.flac,.aac,.3gp,.amr" hidden
          onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) envoyer(f); }} />
        {busy && <Loader2 className="h-4 w-4 animate-spin text-primary" />}
        {actuel && !enCours && (
          <>
            <audio src={url} controls preload="none" className="h-8 min-w-48 flex-1" aria-label={`Ma voix : ${quoi}`} />
            <Button type="button" size="icon" variant="ghost" className="h-8 w-8" disabled={disabled || busy} aria-label={`Retirer ma voix : ${quoi}`}
              onClick={() => window.confirm("Retirer cet enregistrement ? Piper lira le texte à la place.") && envoyer(null)}><Trash2 className="h-4 w-4" /></Button>
          </>
        )}
      </div>
      {change && <p className="text-xs font-semibold text-warning">Le texte a changé depuis cet enregistrement : refais-le, ou garde-le s'il te convient.</p>}
      {err && <p role="alert" className="text-xs text-destructive">{err}</p>}
    </div>
  );
}
