import { Moon, Sun, SunMoon } from "lucide-react";
import { THEME_LABELS, useTheme } from "../hooks";
import { cn } from "../lib/utils";

const ICONS = { auto: SunMoon, light: Sun, dark: Moon } as const;

/** Bouton qui fait défiler Auto → Clair → Sombre (mémorisé dans localStorage). */
export default function ThemeToggle({ className }: { className?: string }) {
  const { mode, cycle } = useTheme();
  const Icon = ICONS[mode];
  const label = `Thème : ${THEME_LABELS[mode]} — cliquer pour changer`;
  return (
    <button
      type="button"
      onClick={cycle}
      title={label}
      aria-label={label}
      className={cn(
        "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-foreground/80 transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        className,
      )}
    >
      <Icon className="h-4 w-4" />
    </button>
  );
}
