import * as React from "react";
import { Eye, EyeOff } from "lucide-react";
import { Input } from "./ui";
import { cn } from "../lib/utils";

/** Champ de code PIN : masqué par défaut (●), avec un œil pour l'afficher à la demande. */
export const PinInput = React.forwardRef<HTMLInputElement, Omit<React.InputHTMLAttributes<HTMLInputElement>, "type">>(
  ({ className, ...props }, ref) => {
    const [visible, setVisible] = React.useState(false);
    return (
      <div className="relative w-full">
        <Input
          ref={ref}
          {...props}
          type={visible ? "text" : "password"}
          autoComplete="one-time-code"
          autoCapitalize="characters"
          className={cn("pr-10", className)}
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? "Masquer le code PIN" : "Afficher le code PIN"}
          aria-pressed={visible}
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
    );
  },
);
PinInput.displayName = "PinInput";
