import { useEffect, useState } from "react";

/** Routage par hash : #/ , #/demandes , #/b/<build> , #/b/<build>/<doc> */
/** Garde de sortie : une page avec des changements non enregistrés la pose ; elle renvoie true si on peut partir. */
let garde: (() => boolean) | null = null;
export const poserGarde = (g: (() => boolean) | null) => { garde = g; };

export function useRoute(): string[] {
  const read = () => window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const [route, setRoute] = useState(read);
  useEffect(() => {
    let avant = window.location.hash;
    let ignorer = false;
    const on = () => {
      if (ignorer) { ignorer = false; return; }
      if (garde && !garde()) { ignorer = true; window.location.hash = avant; return; }
      garde = null;
      avant = window.location.hash;
      setRoute(read());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return route;
}
export const go = (path: string) => {
  window.location.hash = path;
};
