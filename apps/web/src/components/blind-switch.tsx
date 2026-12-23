import { EyeOff, Eye } from "lucide-react";

export function BlindSwitch({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  const Icon = on ? EyeOff : Eye;
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label="Blind mode"
      onClick={() => onChange(!on)}
      className={`inline-flex min-h-9 items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors ${
        on
          ? "border-pass/30 bg-pass-soft text-pass hover:border-pass/50"
          : "border-warn/30 bg-warn-soft text-warn hover:border-warn/50"
      }`}
    >
      <Icon aria-hidden className="size-3.5" />
      <span>Blind mode: {on ? "on" : "off"}</span>
    </button>
  );
}
