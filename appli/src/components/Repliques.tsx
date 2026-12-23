import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { Button } from "./ui";
import { Enregistreur } from "./Voix";
import { Fiche } from "../lib/pb";
import { Replique, Scene, cleNeuve } from "../lib/histoires";
import { urlSon } from "../lib/voix";
import { cn } from "../lib/utils";

/** Les répliques d'une scène : qui parle, ce qui est dit, et sa voix enregistrée s'il y en a une. */
export default function Repliques({ s, repliques, personnages, modifie, disabled, onChange, onSon }: {
  s: Scene; repliques: Replique[]; personnages: Fiche[]; modifie: boolean; disabled: boolean;
  onChange: (r: Replique[]) => void; onSon: (cle: string, son: Blob | null, texte: string) => Promise<void>;
}) {
  const maj = (i: number, d: Partial<Replique>) => onChange(repliques.map((r, j) => (j === i ? { ...r, ...d } : r)));
  const deplacer = (i: number, d: number) => { const n = [...repliques]; [n[i], n[i + d]] = [n[i + d], n[i]]; onChange(n); };
  return (
    <div className="space-y-2">
      <ol className="space-y-1.5">
        {repliques.map((r, i) => {
          const nom = personnages.find((f) => f.id === r.qui)?.nom;
          const inconnu = r.qui && !nom;
          return (
            <li key={r.cle} className={cn("space-y-1 rounded-lg border p-2", r.qui ? "ml-4 border-primary/50 bg-primary/5" : "border-input")}>
              <div className="flex items-center">
                <select value={r.qui} disabled={disabled} onChange={(e) => maj(i, { qui: e.target.value })} aria-label={`Qui parle, réplique ${i + 1}`}
                  className="h-8 min-w-0 flex-1 rounded-md border border-input bg-background px-2 text-xs font-semibold">
                  <option value="">Conteur</option>
                  {personnages.map((f) => <option key={f.id} value={f.id}>{f.nom}</option>)}
                  {inconnu && <option value={r.qui}>Personnage supprimé (voix du conteur)</option>}
                </select>
                <Button type="button" size="icon" variant="ghost" className="h-8 w-8" disabled={disabled || i === 0} onClick={() => deplacer(i, -1)} aria-label={`Monter la réplique ${i + 1}`}><ArrowUp className="h-4 w-4" /></Button>
                <Button type="button" size="icon" variant="ghost" className="h-8 w-8" disabled={disabled || i === repliques.length - 1} onClick={() => deplacer(i, 1)} aria-label={`Descendre la réplique ${i + 1}`}><ArrowDown className="h-4 w-4" /></Button>
                <Button type="button" size="icon" variant="ghost" className="h-8 w-8" disabled={disabled} aria-label={`Ajouter une réplique après la ${i + 1}`}
                  onClick={() => onChange([...repliques.slice(0, i + 1), { cle: cleNeuve(), qui: "", texte: "" }, ...repliques.slice(i + 1)])}><Plus className="h-4 w-4" /></Button>
                <Button type="button" size="icon" variant="ghost" className="h-8 w-8" disabled={disabled || repliques.length < 2} aria-label={`Retirer la réplique ${i + 1}`}
                  onClick={() => onChange(repliques.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4" /></Button>
              </div>
              <textarea value={r.texte} disabled={disabled} onChange={(e) => maj(i, { texte: e.target.value })} rows={Math.min(8, Math.max(2, Math.ceil(r.texte.length / 45)))}
                className="w-full rounded-lg border border-input bg-card p-2 text-sm" aria-label={`Réplique ${i + 1}, ${nom ?? "conteur"}`} />
              <Enregistreur quoi={`réplique ${i + 1}`} texte={r.texte} actuel={s.enregistrements?.[r.cle]} disabled={disabled || modifie}
                url={s.enregistrements?.[r.cle] ? urlSon(s, s.enregistrements[r.cle].fichier) : ""} onSon={(son) => onSon(r.cle, son, r.texte)} />
            </li>
          );
        })}
      </ol>
      {!personnages.length && <p className="text-xs text-muted-foreground">Coche des personnages dans « Qui et où ? » pour leur donner la parole.</p>}
    </div>
  );
}
