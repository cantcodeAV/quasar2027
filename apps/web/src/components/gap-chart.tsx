"use client";

import type { Schemas } from "@/lib/api";
import { percent } from "@/lib/format";

/** Financial Times-style dumbbell skill-gap chart sorted by largest deficit. */
export function GapChart({ gaps }: { gaps: Schemas["SkillGap"][] }) {
  const sorted = [...gaps].sort((a, b) => (a.supply - a.demand) - (b.supply - b.demand));
  const worst = sorted[0];
  const maxVal = Math.max(0.65, ...sorted.map((g) => Math.max(g.demand, g.supply))) + 0.08;

  return (
    <figure>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span>Sorted by widest deficit — verified supply vs. JD demand</span>
        <div className="flex flex-wrap items-center gap-4">
          <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-pass" />Verified</span>
          <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full border-2 border-ink bg-card" />JD demand</span>
          <span className="flex items-center gap-1.5"><span className="h-1 w-3.5 rounded-full bg-brand" />Deficit gap</span>
        </div>
      </div>

      <div className="space-y-1">
        {sorted.map((g) => {
          const deltaPts = Math.round((g.supply - g.demand) * 100);
          const deficit = deltaPts < 0;
          const color = deficit ? "#B85D0E" : "#166534";
          const xStart = (Math.min(g.demand, g.supply) / maxVal) * 100;
          const width = (Math.abs(g.demand - g.supply) / maxVal) * 100;
          const xDemand = (g.demand / maxVal) * 100;
          const xSupply = (g.supply / maxVal) * 100;

          return (
            <div
              key={g.skill}
              className="group grid grid-cols-12 items-center gap-2 rounded-lg px-2 py-2.5 transition-colors hover:bg-canvas"
              title={`${g.skill}: ${percent(g.demand)} demand, ${percent(g.supply)} verified`}
            >
              <div className="col-span-4 truncate text-xs font-medium text-ink sm:col-span-3">{g.skill}</div>
              <div className="relative col-span-6 h-5 sm:col-span-7">
                <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line" />
                <div
                  className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full opacity-85"
                  style={{ left: `${xStart}%`, width: `${Math.max(width, 0.8)}%`, background: color }}
                />
                <span
                  aria-hidden
                  className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-pass ring-2 ring-card"
                  style={{ left: `${xSupply}%` }}
                  title={`Verified: ${percent(g.supply)}`}
                />
                <span
                  aria-hidden
                  className="absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-ink bg-card"
                  style={{ left: `${xDemand}%` }}
                  title={`Demand: ${percent(g.demand)}`}
                />
              </div>
              <div className="col-span-2 text-right text-xs font-semibold tabular-nums" style={{ color }}>
                {deltaPts > 0 ? `+${deltaPts}` : deltaPts} pts
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-1 grid grid-cols-12 gap-2 border-t border-line px-2 pt-2 text-[11px] text-subtle tabular-nums">
        <div className="col-span-4 sm:col-span-3">Skill</div>
        <div className="col-span-6 flex justify-between sm:col-span-7">
          <span>0%</span>
          <span>{Math.round((maxVal * 0.33) * 100)}%</span>
          <span>{Math.round((maxVal * 0.66) * 100)}%</span>
          <span>{Math.round(maxVal * 100)}%</span>
        </div>
        <div className="col-span-2 text-right">Gap</div>
      </div>

      <figcaption className="mt-3 text-xs text-muted">
        {worst && (
          <>
            Widest gap: <span className="font-medium text-ink">{worst.skill}</span> — {percent(worst.demand)} of jobs ask for it, while {percent(worst.supply)} of students are verified.
          </>
        )}
      </figcaption>

      <div className="sr-only">
        <table>
          <caption>Skill demand and verified supply</caption>
          <thead><tr><th scope="col">Skill</th><th scope="col">Jobs asking for it</th><th scope="col">Students verified</th></tr></thead>
          <tbody>{sorted.map((g) => <tr key={g.skill}><th scope="row">{g.skill}</th><td>{percent(g.demand)}</td><td>{percent(g.supply)}</td></tr>)}</tbody>
        </table>
      </div>
    </figure>
  );
}
