import type { Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { StatusPill } from "./ui";

/** Shows which engine produced the score and how each factor contributed. */
export function ReadinessFactors({ data }: { data: Schemas["Readiness"] }) {
  const largest = Math.max(...data.factors.map((f) => Math.abs(f.contribution)), 0.01);
  const points = data.unit === "points";
  return (
    <div>
      <p><span className="text-3xl font-semibold">{data.score.toFixed(1)}</span> <span className="text-muted">out of 100</span></p>
      <ul className="mt-4 space-y-3">
        {data.factors.map((f) => (
          <li key={f.factor}>
            <div className="flex justify-between gap-3">
              <span>{f.label}</span>
              <span className="tabular-nums text-muted">{points ? `${f.contribution.toFixed(1)} of ${f.max}` : f.contribution.toFixed(2)}</span>
            </div>
            <div aria-hidden className="mt-1 h-1.5 rounded bg-line">
              <div className={`h-full rounded ${f.contribution < 0 ? "bg-warn" : "bg-info"}`} style={{ width: `${Math.min(100, (100 * Math.abs(f.contribution)) / (points ? f.max : largest))}%` }} />
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-muted">
        {data.engine === "LIGHTGBM"
          ? `LightGBM model, contributions in log-odds${data.synthetic_training_data ? ", trained on synthetic data" : ""}.`
          : "Weighted formula, not a trained model."}
      </p>
    </div>
  );
}

export function SkillList({ skills }: { skills: Schemas["SkillOut"][] }) {
  if (!skills.length) return <p className="text-muted">No skills added yet.</p>;
  return (
    <ul className="divide-y divide-line">
      {skills.map((s) => (
        <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 first:pt-0 last:pb-0">
          <div>
            <p className="font-medium">{s.name}</p>
            <p className="text-muted">
              {s.evidence_type ? words(s.evidence_type) : "No evidence yet"}
              {s.state === "VERIFIED" && s.expires_at && `, valid to ${formatDate(s.expires_at)}`}
            </p>
          </div>
          <StatusPill status={s.state} />
        </li>
      ))}
    </ul>
  );
}
