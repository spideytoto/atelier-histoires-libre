import { FormEvent, useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { Button, Card, Input, Label } from "../components/ui";
import { PinInput } from "../components/PinInput";
import { Compte, creerCompte, listComptes, messageErreur, supprimerCompte, uid } from "../lib/pb";

/** Comptes de la famille (administrateur seulement). */
export default function ComptesPage() {
  const [comptes, setComptes] = useState<Compte[]>([]);
  const [nom, setNom] = useState("");
  const [pin, setPin] = useState("");
  const [admin, setAdmin] = useState(false);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const charger = () => listComptes().then(setComptes).catch((e) => setErr(messageErreur(e)));
  useEffect(() => { charger(); }, []);

  const agir = async (fn: () => Promise<unknown>) => {
    setBusy(true); setErr("");
    try { await fn(); await charger(); return true; } catch (e) { setErr(messageErreur(e)); return false; } finally { setBusy(false); }
  };
  const ajouter = async (e: FormEvent) => {
    e.preventDefault();
    if (await agir(() => creerCompte(nom, pin, admin))) { setNom(""); setPin(""); setAdmin(false); }
  };
  const retirer = (c: Compte) => {
    if (window.confirm(`Supprimer le compte « ${c.name} » ? Ses univers et ses histoires restent dans l'Atelier.`)) agir(() => supprimerCompte(c.id));
  };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-extrabold">Comptes</h1>
      {err && <p role="alert" className="text-sm text-destructive">{err}</p>}
      <Card className="divide-y">
        {comptes.map((c) => (
          <div key={c.id} className="flex items-center gap-2 p-3">
            <div className="min-w-0 flex-1">
              <p className="font-semibold">{c.name}</p>
              <p className="text-xs text-muted-foreground">{c.admin ? "Administrateur" : "Compte simple"}{c.id === uid() ? " · toi" : ""}</p>
            </div>
            {c.id !== uid() && <Button size="icon" variant="ghost" disabled={busy} aria-label={`Supprimer ${c.name}`} onClick={() => retirer(c)}><Trash2 className="h-4 w-4" /></Button>}
          </div>
        ))}
      </Card>
      <Card className="p-4">
        <form onSubmit={ajouter} className="space-y-3">
          <h2 className="font-bold">Ajouter un compte</h2>
          <div className="space-y-1"><Label htmlFor="c-nom">Nom</Label><Input id="c-nom" value={nom} onChange={(e) => setNom(e.target.value)} maxLength={60} required /></div>
          <div className="space-y-1"><Label htmlFor="c-pin">Code PIN (2 lettres, 4 chiffres)</Label><PinInput id="c-pin" value={pin} onChange={(e) => setPin(e.target.value)} placeholder="••••••" maxLength={6} required /></div>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={admin} onChange={(e) => setAdmin(e.target.checked)} className="h-4 w-4 accent-[hsl(var(--primary))]" />Administrateur (gère les comptes et le store)</label>
          <Button type="submit" className="w-full" disabled={busy || !nom.trim() || pin.trim().length < 6}>Ajouter</Button>
        </form>
      </Card>
    </div>
  );
}
