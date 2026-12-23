import { useEffect, useState } from "react";
import { ArrowLeft, Cpu, LogOut, Store, Users } from "lucide-react";
import ThemeToggle from "./components/ThemeToggle";
import Notice from "./components/Notice";
import AuthPage from "./pages/AuthPage";
import UniversListPage from "./pages/UniversListPage";
import UniversPage from "./pages/UniversPage";
import FichePage from "./pages/FichePage";
import HistoirePage from "./pages/HistoirePage";
import StorePage from "./pages/StorePage";
import ComptesPage from "./pages/ComptesPage";
import MoteursPage from "./pages/MoteursPage";
import { INSTALLATION } from "./installation";
import { lireDepots } from "./lib/store";
import { currentUser, estAdmin, estType, logout, pb } from "./lib/pb";
import { go, useRoute } from "./lib/route";

/** Routes : #/ · #/u/<univers>[/<onglet>] · #/u/<univers>/f/<fiche> · #/u/<univers>/nouveau/<type> · #/u/<univers>/h/<histoire> · #/store · #/comptes · #/moteurs */
function Shell({ onLogout }: { onLogout: () => void }) {
  const [section, uid, a, b] = useRoute();
  let page = <UniversListPage />;
  let back = "";
  // Le store GitHub est facultatif : sans réglage, rien ne s'affiche
  const [avecStore, setAvecStore] = useState(false);
  useEffect(() => { lireDepots().then((d) => setAvecStore(d.length > 0)).catch(() => undefined); }, []);
  if (section === "store") {
    page = <StorePage />;
    back = "/";
  } else if (section === "comptes" && INSTALLATION.autonome && estAdmin()) {
    page = <ComptesPage />;
    back = "/";
  } else if (section === "moteurs" && INSTALLATION.autonome && estAdmin()) {
    page = <MoteursPage />;
    back = "/";
  } else if (section === "u" && uid) {
    if (a === "f" && b) {
      page = <FichePage key={b} univers={uid} id={b} />;
      back = `/u/${uid}/${sessionStorage.getItem(`onglet-${uid}`) ?? ""}`;
    } else if (a === "h" && b) {
      page = <HistoirePage key={b} univers={uid} id={b} />;
      back = `/u/${uid}/histoires`;
    } else if (a === "nouveau") {
      page = <FichePage key={`n-${b}`} univers={uid} nouveauType={estType(b) ? b : "personnage"} />;
      back = `/u/${uid}/${b ?? ""}`;
    } else {
      page = <UniversPage id={uid} onglet={a} />;
      back = "/";
    }
  }
  return (
    <div className="mx-auto min-h-screen max-w-2xl pb-12">
      <header className="sticky top-0 z-10 flex items-center gap-1 border-b bg-background/90 px-3 py-2 backdrop-blur" style={{ paddingTop: "max(0.5rem, env(safe-area-inset-top))" }}>
        {back ? (
          <button onClick={() => go(back)} aria-label="Retour" className="inline-flex h-9 w-9 items-center justify-center rounded-md hover:bg-accent">
            <ArrowLeft className="h-5 w-5" />
          </button>
        ) : (
          <span className="flex items-center gap-2 font-heading font-extrabold">
            <img src="/icon-192.png" alt="" className="h-8 w-8 rounded-[9px]" />Atelier d'histoires
          </span>
        )}
        <div className="flex-1" />
        {avecStore && (
          <button onClick={() => go("/store")} aria-label="Store Telmi" title="Store Telmi (histoires publiées)" className="inline-flex h-9 w-9 items-center justify-center rounded-md hover:bg-accent">
            <Store className="h-4 w-4" />
          </button>
        )}
        <Notice />
        <ThemeToggle />
        {INSTALLATION.boutons}
        {INSTALLATION.autonome && estAdmin() && (
          <button onClick={() => go("/moteurs")} aria-label="Moteurs" title="Moteurs (modèles de texte et d'images)" className="inline-flex h-9 w-9 items-center justify-center rounded-md hover:bg-accent">
            <Cpu className="h-4 w-4" />
          </button>
        )}
        {INSTALLATION.autonome && estAdmin() && (
          <button onClick={() => go("/comptes")} aria-label="Comptes" title="Comptes" className="inline-flex h-9 w-9 items-center justify-center rounded-md hover:bg-accent">
            <Users className="h-4 w-4" />
          </button>
        )}
        <button onClick={onLogout} aria-label="Se déconnecter" title="Se déconnecter" className="inline-flex h-9 w-9 items-center justify-center rounded-md hover:bg-accent">
          <LogOut className="h-4 w-4" />
        </button>
      </header>
      <main className="p-4">{page}</main>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(currentUser());
  // jeton rafraîchi en silence ; périmé : retour à l'écran PIN
  useEffect(() => {
    if (pb.authStore.isValid) pb.collection("users").authRefresh().catch(() => { pb.authStore.clear(); setUser(null); });
  }, []);
  if (!user) return <AuthPage onAuth={() => setUser(currentUser())} />;
  return <Shell onLogout={() => { logout(); setUser(null); go("/"); }} />;
}
