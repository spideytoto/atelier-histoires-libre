import { INSTALLATION } from "../installation";
import { FormEvent, useEffect, useState } from "react";
import { Button, Card, Input, Label } from "../components/ui";
import { PinInput } from "../components/PinInput";
import ThemeToggle from "../components/ThemeToggle";
import Notice from "../components/Notice";
import { creerCompte, loginWithPin, premierDemarrage } from "../lib/pb";

/** Écran de connexion ; au tout premier démarrage, il crée le compte administrateur. */
export default function AuthPage({ onAuth }: { onAuth: () => void }) {
  const [premier, setPremier] = useState<boolean | null>(null);
  const [nom, setNom] = useState("");
  const [pin, setPin] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    premierDemarrage().then(setPremier).catch(() => { setPremier(false); setError("L'Atelier ne répond pas. Est-il bien démarré ?"); });
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (premier && pin.trim().toUpperCase() !== confirmation.trim().toUpperCase()) return setError("Les deux codes sont différents.");
    setLoading(true);
    try {
      if (premier) await creerCompte(nom, pin);
      else await loginWithPin(pin);
      onAuth();
    } catch (err: any) {
      setError(err?.message || "Code PIN incorrect.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center gap-6 p-6">
      <div className="fixed right-3 top-3 flex gap-1" style={{ top: "max(0.75rem, env(safe-area-inset-top))" }}>
        <Notice />
        <ThemeToggle />
      </div>
      <div className="text-center">
        <img src="/icon-192.png" alt="" className="mx-auto h-16 w-16 rounded-2xl shadow-md" />
        <h1 className="mt-3 text-2xl font-extrabold">Atelier d'histoires</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {premier ? "Bienvenue ! Crée ton compte pour commencer. Il reste sur cet ordinateur." : "Connecte-toi avec ton code PIN (2 lettres, 4 chiffres)."}
        </p>
      </div>
      {premier !== null && (
        <Card className="p-4">
          <form onSubmit={submit} className="space-y-3">
            {premier && <div className="space-y-1"><Label htmlFor="nom">Ton nom</Label><Input id="nom" value={nom} onChange={(e) => setNom(e.target.value)} maxLength={60} required /></div>}
            <div className="space-y-1">
              <Label htmlFor="pin">{premier ? "Choisis un code PIN" : "Code PIN"}</Label>
              <PinInput id="pin" value={pin} onChange={(e) => setPin(e.target.value)} placeholder="••••••" maxLength={6} required aria-describedby={premier ? "aide-pin" : undefined} />
              {premier && <p id="aide-pin" className="text-xs text-muted-foreground">2 lettres puis 4 chiffres, par exemple AB1234. Note-le : il ne peut pas être retrouvé.</p>}
            </div>
            {premier && <div className="space-y-1"><Label htmlFor="pin2">Le même code, encore une fois</Label><PinInput id="pin2" value={confirmation} onChange={(e) => setConfirmation(e.target.value)} placeholder="••••••" maxLength={6} required /></div>}
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <Button type="submit" size="lg" className="w-full" disabled={loading || pin.trim().length < 6 || (premier && !nom.trim())}>
              {loading ? "Un instant…" : premier ? "Créer mon compte" : "Entrer"}
            </Button>
          </form>
        </Card>
      )}
      {premier === false && <p className="text-center text-xs text-muted-foreground">{INSTALLATION.aideConnexion}</p>}
    </main>
  );
}
