import { EyeOff, Eye } from "lucide-react";

export function BlindSwitch({ on, onChange }: { on: boolean; onChange: (on: boolean) => void }) {
  const Icon = on ? EyeOff : Eye;
  return <button type="button" role="switch" aria-checked={on} aria-label="Blind mode" onClick={() => onChange(!on)} className="chip"><Icon aria-hidden className="size-4" /> Blind mode: {on ? "on" : "off"}</button>;
}
