"use client";

import type { Schemas } from "@/lib/api";
import { words } from "@/lib/format";

/** Custom interlocked geometric seal mark for VeriPlace. */
export function BrandSeal({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true" className="shrink-0">
      <rect x="1" y="1" width="30" height="30" rx="7" fill="#B85D0E" />
      <rect x="3.5" y="3.5" width="25" height="25" rx="5" stroke="#F6F5F1" strokeOpacity="0.4" strokeWidth="0.9" strokeDasharray="2.5 2" />
      <circle cx="12.5" cy="16" r="5" stroke="#F6F5F1" strokeWidth="2.1" />
      <circle cx="19.5" cy="16" r="5" stroke="#F6F5F1" strokeWidth="2.1" />
      <circle cx="16" cy="16" r="1.5" fill="#F6F5F1" />
    </svg>
  );
}

/** Subtle architectural drafting compass linework etched into headers. */
export function HeaderCompassArt({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 280 180"
      fill="none"
      aria-hidden="true"
      className={`pointer-events-none select-none ${className}`}
    >
      <circle cx="200" cy="95" r="78" stroke="#CBC6B8" strokeWidth="0.9" />
      <circle cx="200" cy="95" r="60" stroke="#B85D0E" strokeWidth="0.85" strokeDasharray="3 4" strokeOpacity="0.65" />
      <circle cx="200" cy="95" r="42" stroke="#166534" strokeWidth="0.85" strokeOpacity="0.55" />
      <line x1="80" y1="95" x2="278" y2="95" stroke="#CBC6B8" strokeWidth="0.7" />
      <line x1="200" y1="10" x2="200" y2="178" stroke="#CBC6B8" strokeWidth="0.7" />
      <path d="M145 150 L255 40" stroke="#B85D0E" strokeWidth="0.8" strokeOpacity="0.6" />
      <circle cx="200" cy="95" r="3.5" fill="#B85D0E" fillOpacity="0.8" />
      <circle cx="158" cy="53" r="2.8" fill="#166534" fillOpacity="0.7" />
      <circle cx="242" cy="137" r="2.8" fill="#14161A" fillOpacity="0.45" />
    </svg>
  );
}

/** Semi-circular drafting-compass arc gauge with tick marks and benchmark notch. */
export function ForecastGauge({ value, target = 75 }: { value: number; target?: number }) {
  const clamped = Math.max(0, Math.min(100, value));
  const arcLen = Math.PI * 80; // radius 80 semicircle
  const dashOffset = arcLen * (1 - clamped / 100);
  const targetAngle = Math.PI - (target / 100) * Math.PI;
  const valAngle = Math.PI - (clamped / 100) * Math.PI;
  const vx = 110 + 80 * Math.cos(valAngle);
  const vy = 96 - 80 * Math.sin(valAngle);
  const tx1 = 110 + 70 * Math.cos(targetAngle);
  const ty1 = 96 - 70 * Math.sin(targetAngle);
  const tx2 = 110 + 90 * Math.cos(targetAngle);
  const ty2 = 96 - 90 * Math.sin(targetAngle);
  const tlx = 110 + 99 * Math.cos(targetAngle);
  const tly = 96 - 99 * Math.sin(targetAngle);

  return (
    <svg viewBox="0 0 220 112" className="w-full max-w-[216px]" aria-label={`Forecast ${clamped.toFixed(1)}%`}>
      {Array.from({ length: 21 }, (_, i) => {
        const a = Math.PI - (i / 20) * Math.PI;
        const r1 = i % 5 === 0 ? 64 : 67;
        const r2 = 70;
        return (
          <line
            key={i}
            x1={(110 + r1 * Math.cos(a)).toFixed(1)}
            y1={(96 - r1 * Math.sin(a)).toFixed(1)}
            x2={(110 + r2 * Math.cos(a)).toFixed(1)}
            y2={(96 - r2 * Math.sin(a)).toFixed(1)}
            stroke={i % 5 === 0 ? "#5F5C54" : "#D6D2C7"}
            strokeWidth={i % 5 === 0 ? 1.2 : 0.85}
          />
        );
      })}
      <path d="M 30 96 A 80 80 0 0 1 190 96" stroke="#E3E0D8" strokeWidth="9" strokeLinecap="round" fill="none" />
      <path
        d="M 30 96 A 80 80 0 0 1 190 96"
        stroke={clamped >= target ? "#166534" : "#B85D0E"}
        strokeWidth="9"
        strokeLinecap="round"
        fill="none"
        strokeDasharray={arcLen}
        strokeDashoffset={dashOffset}
      />
      <line x1={tx1} y1={ty1} x2={tx2} y2={ty2} stroke="#14161A" strokeWidth="1.5" />
      <text x={tlx} y={Math.max(11, tly)} textAnchor="middle" fill="#5F5C54" fontSize="10" fontWeight="500" className="tabular-nums">
        {target}%
      </text>
      <circle cx={vx} cy={vy} r="4.5" fill={clamped >= target ? "#166534" : "#B85D0E"} stroke="#FFFFFF" strokeWidth="2" />
      <text x="30" y="110" fontSize="10" fill="#7A766D" className="tabular-nums">0%</text>
      <text x="190" y="110" textAnchor="end" fontSize="10" fill="#7A766D" className="tabular-nums">100%</text>
    </svg>
  );
}

/** 10×10 waffle cell matrix showing percentage coverage. */
export function WaffleMatrix({ percentValue }: { percentValue: number }) {
  const filled = Math.round(Math.max(0, Math.min(100, percentValue)));
  return (
    <div className="grid grid-cols-10 gap-[3px]" aria-label={`${filled} of 100 covered`}>
      {Array.from({ length: 100 }, (_, i) => (
        <span
          key={i}
          className="block size-2.5 rounded-[2px]"
          style={{
            background: i < filled ? (i >= Math.max(0, filled - 6) ? "#2F7D4E" : "#166534") : "#E7E4DC",
          }}
        />
      ))}
    </div>
  );
}

/** Circular compass-style readiness dial used in Student Home & Drawer. */
export function ReadinessRing({ score, size = 124 }: { score: number; size?: number }) {
  const clamped = Math.max(0, Math.min(100, score));
  const r = 50;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - clamped / 100);
  const stroke = clamped >= 75 ? "#166534" : clamped >= 55 ? "#B85D0E" : "#9F2D20";
  return (
    <svg viewBox="0 0 128 128" width={size} height={size} className="shrink-0" aria-label={`Readiness ${clamped.toFixed(1)} out of 100`}>
      <circle cx="64" cy="64" r={r} fill="none" stroke="#E8E5DD" strokeWidth="9.5" />
      <circle
        cx="64"
        cy="64"
        r={r}
        fill="none"
        stroke={stroke}
        strokeWidth="9.5"
        strokeLinecap="round"
        strokeDasharray={c}
        strokeDashoffset={offset}
        transform="rotate(-90 64 64)"
      />
      <circle cx="64" cy="64" r="39" fill="none" stroke="#CBC6B8" strokeWidth="0.9" strokeDasharray="2 4" />
      <text x="64" y="62" textAnchor="middle" fontSize="22" fontWeight="600" fill="#14161A" className="tabular-nums">
        {clamped.toFixed(1)}
      </text>
      <text x="64" y="79" textAnchor="middle" fontSize="11" fill="#7A766D">
        out of 100
      </text>
    </svg>
  );
}

/** Compact linked-node proof-chain graphic for Audit / Dashboard. */
export function AuditChainDiagram({
  entries,
  valid = true,
}: {
  entries: Schemas["AuditOut"][];
  valid?: boolean;
}) {
  const sample = [...entries].slice(0, 3).reverse();
  if (!sample.length) return null;
  const stroke = valid ? "#166534" : "#9F2D20";
  const soft = valid ? "#E8F2EC" : "#F9ECEA";
  const count = sample.length;
  const width = 360;
  const boxW = count === 1 ? 140 : count === 2 ? 132 : 98;
  const gap = count === 1 ? 0 : (width - 16 - boxW * count) / (count - 1);

  return (
    <svg viewBox={`0 0 ${width} 64`} className="w-full" aria-label="Audit proof chain diagram">
      {sample.map((entry, idx) => {
        const x = 8 + idx * (boxW + gap);
        const isLast = idx === count - 1;
        return (
          <g key={entry.id}>
            {idx < count - 1 && (
              <line
                x1={x + boxW}
                y1={32}
                x2={x + boxW + gap}
                y2={32}
                stroke={stroke}
                strokeWidth="1.5"
                strokeDasharray={valid ? undefined : "3 3"}
              />
            )}
            <rect
              x={x}
              y={11}
              width={boxW}
              height={42}
              rx={7}
              fill={isLast ? soft : "#FFFFFF"}
              stroke={isLast ? stroke : "#CBC6B8"}
              strokeWidth={isLast ? 1.4 : 1}
            />
            <text
              x={x + boxW / 2}
              y={29}
              textAnchor="middle"
              fontSize="11.5"
              fontWeight={isLast ? "600" : "500"}
              fill={isLast ? stroke : "#14161A"}
              className="tabular-nums"
            >
              {entry.entry_hash.slice(0, 8)}
            </text>
            <text
              x={x + boxW / 2}
              y={44}
              textAnchor="middle"
              fontSize="10"
              fill={isLast ? stroke : "#7A766D"}
            >
              {words(entry.actor_role).slice(0, 12)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

/** 4-step editorial verification ladder showing what counts for drives. */
export function SkillLadder({ active }: { active?: "CLAIMED" | "EVIDENCE_LINKED" | "OBSERVED" | "VERIFIED" }) {
  const steps: [string, string, string][] = [
    ["CLAIMED", "Claimed", "Self-declared"],
    ["EVIDENCE_LINKED", "Evidence linked", "Work attached"],
    ["OBSERVED", "Observed", "Checked once"],
    ["VERIFIED", "Verified", "Counts for drives"],
  ];
  const activeIdx = active ? steps.findIndex(([k]) => k === active) : -1;
  return (
    <div className="rounded-xl border border-line bg-paper/60 px-5 py-3.5">
      <ol className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {steps.map(([key, label, hint], i) => {
          const done = activeIdx >= 0 ? i < activeIdx : key === "VERIFIED";
          const current = activeIdx === i;
          return (
            <li key={key} className="relative flex items-center gap-2.5">
              <span
                className={`grid size-6 shrink-0 place-items-center rounded-full border text-xs font-semibold tabular-nums ${
                  current
                    ? "border-brand bg-brand text-white"
                    : done
                      ? "border-pass bg-pass-soft text-pass"
                      : "border-edge bg-card text-subtle"
                }`}
              >
                {i + 1}
              </span>
              <div className="min-w-0">
                <p className={`truncate text-xs font-semibold ${current ? "text-brand" : done ? "text-pass" : "text-ink"}`}>{label}</p>
                <p className="truncate text-[11px] text-muted">{hint}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

/** Compact editorial spot drawing for empty states. */
export function EmptySpotArt({ kind = "ledger" }: { kind?: "ledger" | "shield" | "check" }) {
  return (
    <svg width="56" height="56" viewBox="0 0 64 64" fill="none" aria-hidden="true" className="mx-auto mb-3">
      <circle cx="32" cy="32" r="27" fill="#EFECE5" stroke="#CBC6B8" strokeWidth="1" strokeDasharray="3 3" />
      {kind === "shield" ? (
        <>
          <path d="M32 17l13 5v9c0 8.5-5.6 14.8-13 17-7.4-2.2-13-8.5-13-17v-9l13-5z" fill="#FFFFFF" stroke="#14161A" strokeWidth="1.4" />
          <path d="M27 32l3.5 3.5L37.5 28" stroke="#166534" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
        </>
      ) : kind === "check" ? (
        <>
          <rect x="19" y="19" width="26" height="26" rx="6" fill="#FFFFFF" stroke="#14161A" strokeWidth="1.4" />
          <path d="M26 32.5l4 4 8-8.5" stroke="#166534" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </>
      ) : (
        <>
          <rect x="18" y="17" width="28" height="30" rx="4" fill="#FFFFFF" stroke="#14161A" strokeWidth="1.4" />
          <line x1="24" y1="25" x2="40" y2="25" stroke="#B85D0E" strokeWidth="1.8" strokeLinecap="round" />
          <line x1="24" y1="32" x2="38" y2="32" stroke="#CBC6B8" strokeWidth="1.6" strokeLinecap="round" />
          <line x1="24" y1="39" x2="33" y2="39" stroke="#CBC6B8" strokeWidth="1.6" strokeLinecap="round" />
        </>
      )}
    </svg>
  );
}
