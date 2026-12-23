import { useCallback, useSyncExternalStore } from "react";

/** Thème Auto / Clair / Sombre — la logique vit dans le script de index.html (window.appTheme). */
export type ThemeMode = "auto" | "light" | "dark";

declare global {
  interface Window {
    appTheme?: {
      readonly mode: ThemeMode;
      readonly theme: "light" | "dark";
      set(mode: ThemeMode): void;
      cycle(): ThemeMode;
    };
  }
}

function subscribe(onChange: () => void) {
  document.addEventListener("themechange", onChange);
  return () => document.removeEventListener("themechange", onChange);
}

export function useTheme() {
  const mode = useSyncExternalStore(
    subscribe,
    () => window.appTheme?.mode ?? "auto",
    () => "auto" as ThemeMode,
  );
  const cycle = useCallback(() => window.appTheme?.cycle(), []);
  return { mode, cycle };
}

export const THEME_LABELS: Record<ThemeMode, string> = {
  auto: "Auto (système)",
  light: "Clair",
  dark: "Sombre",
};
