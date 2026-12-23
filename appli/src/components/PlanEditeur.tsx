import { Fragment } from "react";
import { ArrowDown, ArrowUp, Lock, LockOpen, Plus, Trash2, Wand2 } from "lucide-react";
import { Button, Input } from "./ui";
import { ETAPES_MAX, PlanScene, cleNeuve } from "../lib/histoires";
import { cn } from "../lib/utils";

const zone = "w-full rounded-lg border border-input bg-card p-2 text-sm";
export const LIBELLE_NOEUD: Record<string, string> = { intro: "Début", recit: "Récit", situation: "Étape", entree: "Choix", resultat: "Suite", fin: "Fin",
  rencontre: "Défi", preparation: "Avant le défi", tour: "Tour", tirage: "Au hasard" };
const AIGUILLAGES_DEFI: Record<string, string> = {
  init: "Aiguillage : cœurs de départ selon les contretemps de la route (0, 1 ou 2)",
  verif: "Aiguillage : défi gagné ? Sinon l'adversaire (ou l'épreuve) répond",
  verif_heros: "Aiguillage : plus de cœurs ? Repli en douceur et la quête continue, sinon nouveau tour",
};

export type ActionPlan = { action: "refaire" | "ajouter" | "retirer"; cibles?: string[]; etape?: number };
interface Props {
  plan: PlanScene[];
  /** Clés des étapes dont la scène est déjà écrite */
  ecrites: Set<string>;
  disabled: boolean;
  onChange: (p: PlanScene[]) => void;
  /** Demande au conteur (le plan à l'écran est enregistré d'abord) */
  onAction: (a: ActionPlan) => void;
}

const pluriel = (n: number, un: string, des: string) => (n > 1 ? `${n} ${des}` : un);
/** Vrai si rien d'écrit n'est perdu, ou si la personne est d'accord. */
function accord(cles: string[], ecrites: Set<string>, quoi: string): boolean {
  const n = cles.filter((c) => ecrites.has(c)).length;
  return !n || window.confirm(`${quoi} ? ${pluriel(n, "Une scène déjà écrite sera effacée", "scènes déjà écrites seront effacées")}, avec les images et les enregistrements.`);
}

function Cadenas({ ferme, nom, disabled, onClick }: { ferme: boolean; nom: string; disabled: boolean; onClick: () => void }) {
  return (
    <Button size="icon" variant="ghost" disabled={disabled} onClick={onClick} aria-pressed={ferme} aria-label={`${ferme ? "Déverrouiller" : "Verrouiller"} ${nom}`}
      title={ferme ? "Verrouillée : gardée telle quelle quand tu refais les autres" : "Verrouiller (garder telle quelle)"}>
      {ferme ? <Lock className="h-4 w-4 text-primary" /> : <LockOpen className="h-4 w-4" />}
    </Button>
  );
}

function RefaireLibres({ libres, total, unite, disabled, onClick }: { libres: number; total: number; unite: string; disabled: boolean; onClick: () => void }) {
  return (
    <>
      <Button variant="outline" className="h-auto min-h-10 w-full whitespace-normal py-2 leading-tight" disabled={disabled || !libres} onClick={onClick}>
        <Wand2 className="h-4 w-4 shrink-0" />
        {!libres ? "Tout est verrouillé" : libres === total ? `Refaire toutes les ${unite}` : `Refaire les ${unite} non verrouillées (${libres} sur ${total})`}
      </Button>
      <p className="text-xs text-muted-foreground">Le cadenas garde une étape telle quelle. Le titre, la présentation et les étapes verrouillées ne changent pas.</p>
    </>
  );
}

function PlanSimple({ plan, ecrites, disabled, onChange, onAction }: Props) {
  const maj = (i: number, data: Partial<PlanScene>) => onChange(plan.map((x, j) => (j === i ? { ...x, ...data } : x)));
  const deplacer = (i: number, d: number) => {
    const n = [...plan];
    [n[i], n[i + d]] = [n[i + d], n[i]];
    onChange(n);
  };
  const inserer = (i: number) => onChange([...plan.slice(0, i), { cle: cleNeuve(), titre: "", resume: "", fiches: [] }, ...plan.slice(i)]);
  const libres = plan.filter((p) => !p.verrou);
  const refaire = (cibles: PlanScene[], tout: boolean) => {
    const cles = cibles.map((p) => p.cle!);
    if (accord(cles, ecrites, tout ? "Refaire ces étapes" : "Refaire cette étape")) onAction({ action: "refaire", ...(tout ? {} : { cibles: cles }) });
  };
  return (
    <>
      <ol className="space-y-1">
        {plan.map((p, i) => (
          <Fragment key={p.cle}>
            <li className={cn("space-y-1 rounded-lg bg-muted p-2", p.verrou && "ring-1 ring-primary/60")}>
              <div className="flex items-center gap-1">
                <span className="w-6 text-center font-bold text-primary">{i + 1}</span>
                <Input value={p.titre} disabled={disabled} placeholder="Titre de l'étape" onChange={(e) => maj(i, { titre: e.target.value })} aria-label={`Titre de l'étape ${i + 1}`} className="min-w-0 flex-1" />
              </div>
              <textarea rows={3} value={p.resume} disabled={disabled} placeholder="Ce qui se passe… ou laisse vide et touche la baguette : le conteur l'invente."
                onChange={(e) => maj(i, { resume: e.target.value })} className={zone} aria-label={`Résumé de l'étape ${i + 1}`} />
              {p.fiches.length > 0 && <p className="text-xs text-muted-foreground">Avec : {p.fiches.join(", ")}</p>}
              <div className="flex justify-end">
                <Cadenas ferme={!!p.verrou} nom={`l'étape ${i + 1}`} disabled={disabled} onClick={() => maj(i, { verrou: !p.verrou })} />
                <Button size="icon" variant="ghost" disabled={disabled || p.verrou} onClick={() => refaire([p], false)} aria-label={`Refaire l'étape ${i + 1}`} title="Refaire seulement cette étape"><Wand2 className="h-4 w-4" /></Button>
                <Button size="icon" variant="ghost" disabled={disabled || i === 0} onClick={() => deplacer(i, -1)} aria-label={`Monter l'étape ${i + 1}`}><ArrowUp className="h-4 w-4" /></Button>
                <Button size="icon" variant="ghost" disabled={disabled || i === plan.length - 1} onClick={() => deplacer(i, 1)} aria-label={`Descendre l'étape ${i + 1}`}><ArrowDown className="h-4 w-4" /></Button>
                <Button size="icon" variant="ghost" disabled={disabled || p.verrou || plan.length < 2} aria-label={`Retirer l'étape ${i + 1}`}
                  onClick={() => accord([p.cle!], ecrites, "Retirer cette étape") && onChange(plan.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4" /></Button>
              </div>
            </li>
            <li><Ajouter disabled={disabled} onClick={() => inserer(i + 1)} /></li>
          </Fragment>
        ))}
      </ol>
      <RefaireLibres libres={libres.length} total={plan.length} unite="étapes" disabled={disabled} onClick={() => refaire(libres, true)} />
    </>
  );
}

function Ajouter({ disabled, onClick }: { disabled: boolean; onClick: () => void }) {
  return (
    <button type="button" disabled={disabled} onClick={onClick}
      className="flex w-full items-center justify-center gap-1 rounded-lg border border-dashed border-input py-1 text-xs text-muted-foreground hover:border-primary disabled:opacity-40">
      <Plus className="h-3 w-3" />Ajouter une étape ici
    </button>
  );
}

/** intro et p0_* → 0 ; e1…, r1…, p1_*, d1_* → 1 ; fins et dernier aiguillage → "fin" */
function groupe(id = ""): number | "fin" {
  if (id === "intro") return 0;
  const m = /^[erpd](\d+)/.exec(id);
  return m ? Number(m[1]) : "fin";
}

function PlanInteractif({ plan, ecrites, disabled, onChange, onAction }: Props) {
  const maj = (cle: string | undefined, data: Partial<PlanScene>) => onChange(plan.map((x) => (x.cle === cle ? { ...x, ...data } : x)));
  const groupes = [...new Set(plan.map((p) => groupe(p.id)))].map((g) => ({ g, noeuds: plan.filter((p) => groupe(p.id) === g) }));
  const n = groupes.filter(({ g }) => g !== "fin" && g > 0).length;
  const textes = (noeuds: PlanScene[]) => noeuds.filter((p) => p.kind !== "aiguillage");
  const ferme = (noeuds: PlanScene[]) => textes(noeuds).every((p) => p.verrou);
  const libres = groupes.filter(({ noeuds }) => !ferme(noeuds));
  const nomObjet = (cle: string) => plan[0]?.inventaire?.find((o) => o.id === cle)?.nom ?? cle;
  const refaire = (noeuds: PlanScene[], tout: boolean) => {
    const cles = textes(noeuds).filter((p) => !tout || !p.verrou).map((p) => p.cle!);
    if (accord(cles, ecrites, tout ? "Refaire ces étapes" : "Refaire cette étape")) onAction({ action: "refaire", ...(tout ? {} : { cibles: cles }) });
  };
  const verrouiller = (noeuds: PlanScene[]) => {
    const verrou = !ferme(noeuds);
    const cles = new Set(textes(noeuds).map((p) => p.cle));
    onChange(plan.map((p) => (cles.has(p.cle) ? { ...p, verrou } : p)));
  };
  return (
    <>
      <div className="space-y-1">
        {groupes.map(({ g, noeuds }) => {
          const nom = g === 0 ? "Début" : g === "fin" ? "Fins" : `Étape ${g}`;
          const verrou = ferme(noeuds);
          return (
            <Fragment key={g}>
              <section aria-label={nom} className={cn("rounded-xl border border-input p-2", verrou && "border-primary/60 bg-primary/5")}>
                <div className="flex items-center">
                  <h3 className="flex-1 font-bold">{nom}</h3>
                  <Cadenas ferme={verrou} nom={nom} disabled={disabled} onClick={() => verrouiller(noeuds)} />
                  <Button size="icon" variant="ghost" disabled={disabled || verrou} onClick={() => refaire(noeuds, false)} aria-label={`Refaire : ${nom}`} title="Refaire seulement cette partie"><Wand2 className="h-4 w-4" /></Button>
                  {typeof g === "number" && g > 0 && (
                    <Button size="icon" variant="ghost" disabled={disabled || verrou || n <= 2} aria-label={`Retirer : ${nom}`}
                      title={n <= 2 ? "Il faut garder au moins 2 étapes" : "Retirer l'étape entière (les chemins sont recalculés)"}
                      onClick={() => window.confirm(`Retirer l'étape ${g} entière ? Les chemins sont recalculés. Ses scènes écrites, images et enregistrements seront effacés ; le reste est gardé.`) && onAction({ action: "retirer", etape: g })}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  )}
                </div>
                <ol className="space-y-1.5">
                  {noeuds.map((p) => (
                    p.kind === "aiguillage" ? (
                      <li key={p.cle} className="rounded-lg border border-dashed p-2 text-xs text-muted-foreground">
                        {AIGUILLAGES_DEFI[(p.id ?? "").replace(/^d\d+_/, "")] ?? <>Aiguillage : belle fin avec assez de bonnes idées ({p.choix?.[0]?.si?.[0]?.[2]} étoiles ou plus), sinon fin douce</>}
                      </li>
                    ) : (
                      <li key={p.cle} className={cn("space-y-1 rounded-lg p-2", p.kind === "entree" ? "ml-6 border border-primary/40" : p.kind === "resultat" ? "ml-10 bg-muted" : "bg-muted")}>
                        <div className="flex items-center gap-2">
                          <span className="shrink-0 rounded-full bg-card px-2 py-0.5 text-[10px] font-bold uppercase text-primary">{LIBELLE_NOEUD[p.kind ?? ""] ?? p.kind}</span>
                          <Input value={p.titre} disabled={disabled} onChange={(e) => maj(p.cle, { titre: e.target.value })} aria-label={`Titre ${p.id}`} className="h-8 flex-1" />
                        </div>
                        {p.kind !== "entree" && (
                          <textarea rows={2} value={p.resume} disabled={disabled} onChange={(e) => maj(p.cle, { resume: e.target.value })} className={zone} aria-label={`Résumé ${p.id}`} />
                        )}
                        {(p.objets ?? []).filter(([o]) => o !== "etoiles").map(([o, op, v]) => (
                          <p key={o + op} className="text-xs text-muted-foreground">{/^[oj]\d/.test(o)
                            ? `${op === "-=" ? "Utilise" : op === "+=" ? "Jauge +1" : "Trouve"} : ${nomObjet(o)}`
                            : `${nomObjet(o)} ${op === "=" ? "=" : op === "+=" ? "+" : "−"} ${v}`}</p>
                        ))}
                        {p.hasard && <p className="text-xs text-muted-foreground">🎲 Au hasard : {p.hasard.map((c) => `${plan.find((x) => x.id === c.scene)?.titre ?? c.scene} (${c.poids ?? 1})`).join(" · ")}</p>}
                        {(p.objets ?? []).some(([o]) => o === "etoiles") && <p className="text-xs text-muted-foreground">⭐ bonne idée</p>}
                      </li>
                    )
                  ))}
                </ol>
              </section>
              {typeof g === "number" && (
                <Ajouter disabled={disabled || n >= ETAPES_MAX} onClick={() => onAction({ action: "ajouter", etape: g })} />
              )}
            </Fragment>
          );
        })}
      </div>
      <p className="text-xs text-muted-foreground">
        Ajouter ou retirer une étape recalcule les chemins ({ETAPES_MAX} étapes au plus, 2 au moins). Les autres étapes et leurs scènes écrites sont
        gardées : relis seulement la scène qui suit, pour l'enchaînement.
      </p>
      <RefaireLibres libres={libres.length} total={groupes.length} unite="parties" disabled={disabled} onClick={() => refaire(plan, true)} />
    </>
  );
}

export default function PlanEditeur(p: Props) {
  return p.plan.some((x) => x.kind) ? <PlanInteractif {...p} /> : <PlanSimple {...p} />;
}
