import type { Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { ReadinessRing } from "./graphics";
import { StatusPill } from "./ui";

/** Shows readiness compass dial, engine badge, and color-threshold factor bars. */
export function ReadinessFactors({ data, compact = false }: { data: Schemas["Readiness"]; compact?: boolean }) {
  const largest = Math.max(...data.factors.map((f) => Math.abs(f.contribution)), 0.01);
  const points = data.unit === "points";
  const engineLabel = data.engine === "LIGHTGBM"
    ? `LightGBM${data.synthetic_training_data ? " · synthetic" : ""}`
    : "Formula mode";

  return (
    <div>
      <div className="mb-3 flex items-center justify-between gap-2">
        <span className="text-xs text-muted">
          {data.engine === "LIGHTGBM" ? "Trained placement model" : "Weighted readiness rubric"}
        </span>
        <span className="tag-muted">{engineLabel}</span>
      </div>
      <div className={`flex ${compact ? "flex-col" : "flex-wrap items-center"} gap-5`}>
        {!compact && <ReadinessRing score={data.score} />}
        {compact && (
          <p className="tabular-nums">
            <span className="text-3xl font-semibold text-ink">{data.score.toFixed(1)}</span>{" "}
            <span className="text-xs text-muted">out of 100</span>
          </p>
        )}
        <ul className="min-w-[200px] flex-1 space-y-3">
          {data.factors.map((f) => {
            const pct = Math.min(100, (100 * Math.abs(f.contribution)) / (points ? f.max : largest));
            const barColor = f.contribution < 0 ? "bg-fail" : pct >= 75 ? "bg-pass" : "bg-brand";
            return (
              <li key={f.factor}>
                <div className="flex justify-between gap-3 text-xs">
                  <span className="font-medium text-ink">{f.label}</span>
                  <span className="font-medium tabular-nums text-muted">
                    {points ? `${f.contribution.toFixed(1)} / ${f.max}` : f.contribution.toFixed(2)}
                  </span>
                </div>
                <div aria-hidden className="mt-1.5 h-2 overflow-hidden rounded-full bg-paper">
                  <div className={`h-full rounded-full transition-all ${barColor}`} style={{ width: `${pct}%` }} />
                </div>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}

export function SkillList({ skills }: { skills: Schemas["SkillOut"][] }) {
  if (!skills.length) return <p className="text-xs text-muted">No skills added yet.</p>;
  return (
    <ul className="divide-y divide-line/80">
      {skills.map((s) => (
        <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 first:pt-0 last:pb-0">
          <div>
            <p className="text-sm font-medium text-ink">{s.name}</p>
            <p className="text-xs text-muted">
              {s.evidence_type ? words(s.evidence_type) : "No evidence yet"}
              {s.state === "VERIFIED" && s.expires_at && ` · valid to ${formatDate(s.expires_at)}`}
            </p>
          </div>
          <StatusPill status={s.state} />
        </li>
      ))}
    </ul>
  );
}
