"use client";

import { ArrowRight, CheckCircle2, ShieldCheck } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { AuditChainDiagram, ForecastGauge, WaffleMatrix } from "@/components/graphics";
import { Card, DataTable, EmptyState, KpiCard, Load, PageHeader, StatusPill } from "@/components/ui";
import type { Schemas } from "@/lib/api";
import { formatDate, formatTime, percent, words } from "@/lib/format";
import { useApi } from "@/lib/hooks";

const GapChart = dynamic(
  () => import("@/components/gap-chart").then((m) => m.GapChart),
  { ssr: false, loading: () => <div role="status" aria-label="Loading" className="h-80 animate-pulse rounded-lg bg-paper" /> },
);

const heatTone = (v: number): [string, string] => {
  if (v <= 0) return ["#F2F0EA", "#7A766D"];
  if (v < 0.15) return ["#E4EFE8", "#166534"];
  if (v < 0.35) return ["#B9D7C4", "#14161A"];
  if (v < 0.55) return ["#539A70", "#FFFFFF"];
  return ["#166534", "#FFFFFF"];
};

export default function Overview() {
  const state = useApi<Schemas["DashboardOut"]>("/tpo/dashboard");
  return (
    <>
      <PageHeader
        graphic
        eyebrow="Placement office · Overview"
        title="Overview"
        description="Where this batch stands today, and what needs your decision."
        action={
          <div className="flex flex-wrap gap-2.5">
            <Link href="/tpo/audit" className="btn-plain">
              <ShieldCheck aria-hidden className="size-4 text-pass" />
              Verify chain
            </Link>
            <Link href="/tpo/drives" className="btn-primary">+ Create drive</Link>
          </div>
        }
      />
      <Load state={state}>{(d) => <Dashboard d={d} />}</Load>
    </>
  );
}

function Dashboard({ d }: { d: Schemas["DashboardOut"] }) {
  const { forecast: f } = d;
  const coverage = d.kpis.find((k) => k.key === "verified_coverage");
  const nextDrive = d.fairness[0];
  const skills = d.skill_gaps.map((g) => g.skill);
  const atRiskShare = d.cohort > 0 ? Math.min(100, (f.at_risk_count / d.cohort) * 100) : 0;
  const badge = f.engine === "LIGHTGBM" ? `LightGBM${f.synthetic_training_data ? " · synth" : ""}` : "Formula mode";
  const modelNote = f.engine === "LIGHTGBM"
    ? `${f.outcomes} past outcomes recorded`
    : `${f.outcomes} / ${f.outcomes_needed} outcomes for ML`;
  const ratioPct = nextDrive?.ratio != null ? Math.min(100, (nextDrive.ratio / 1) * 100) : 0;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="6-month placement forecast"
          value={f.placement_forecast === null ? "No data" : `${f.placement_forecast.toFixed(1)}%`}
          badge={badge}
          note={modelNote}
          visual={f.placement_forecast !== null ? <div className="flex justify-center pt-1"><ForecastGauge value={f.placement_forecast} target={75} /></div> : undefined}
        />
        <KpiCard
          label="Verified skill coverage"
          value={coverage?.value == null ? "No data" : `${coverage.value}%`}
          note={`Of ${d.cohort} students in batch`}
          visual={
            coverage?.value != null ? (
              <div className="flex items-end justify-between gap-3 pt-1">
                <WaffleMatrix percentValue={coverage.value} />
                <div className="space-y-1 text-[11px] text-muted">
                  <span className="flex items-center gap-1.5"><span className="size-2 rounded-[2px] bg-pass" />Verified</span>
                  <span className="flex items-center gap-1.5"><span className="size-2 rounded-[2px] bg-line" />Pending</span>
                </div>
              </div>
            ) : undefined
          }
        />
        <KpiCard
          label="At-risk students"
          value={String(f.at_risk_count)}
          valueClass="text-fail"
          note={f.flagged_count ? `${f.flagged_count} flagged after approval` : "Pending mentorship approval"}
          visual={
            <div className="space-y-2 pt-2">
              <div className="flex h-3 w-full overflow-hidden rounded-full border border-line bg-paper">
                <div className="bg-fail transition-all" style={{ width: `${atRiskShare}%` }} />
                <div className="bg-pass/25 transition-all" style={{ width: `${100 - atRiskShare}%` }} />
              </div>
              <div className="flex justify-between text-[11px] text-muted tabular-nums">
                <span className="font-medium text-fail">{atRiskShare.toFixed(1)}% at risk</span>
                <span>{d.cohort - f.at_risk_count} on track</span>
              </div>
            </div>
          }
        />
        <KpiCard
          label={nextDrive ? `Fairness · ${nextDrive.company_name}` : "Fairness ratio"}
          value={nextDrive?.ratio == null ? "Undefined" : nextDrive.ratio.toFixed(2)}
          valueClass={nextDrive?.status === "FAIL" ? "text-fail" : nextDrive?.status === "PASS" ? "text-pass" : "text-ink"}
          status={nextDrive?.status ?? undefined}
          note={nextDrive ? "Threshold: 0.80 or higher passes" : "No drive published yet"}
          visual={
            nextDrive?.ratio != null ? (
              <div className="space-y-1.5 pt-2">
                <div className="relative h-3 w-full rounded-full border border-line bg-paper">
                  <div
                    className={`h-full rounded-full ${nextDrive.status === "FAIL" ? "bg-fail" : "bg-pass"}`}
                    style={{ width: `${ratioPct}%` }}
                  />
                  <span aria-hidden className="absolute -top-1 bottom-[-4px] w-0.5 bg-ink" style={{ left: "80%" }} title="0.80 threshold" />
                </div>
                <div className="flex justify-between text-[11px] text-subtle tabular-nums">
                  <span>0.00</span>
                  <span className="font-medium text-ink">0.80 pass</span>
                  <span>1.00</span>
                </div>
              </div>
            ) : undefined
          }
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-12">
        <Card title="Skill demand and verified supply" className="xl:col-span-8">
          {d.skill_gaps.length ? <GapChart gaps={d.skill_gaps} /> : <EmptyState title="No job descriptions yet" />}
          {d.trends.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-3 border-t border-line pt-4">
              {d.trends.map((t) => (
                <div key={t.skill} className="inline-flex items-center gap-2 rounded-lg border border-pass/20 bg-pass-soft px-3 py-1.5 text-xs text-pass">
                  <CheckCircle2 aria-hidden className="size-3.5 shrink-0" />
                  <span><span className="font-semibold">{t.skill} workshop:</span> weak students fell from {t.weak_before}% to {t.weak_after}%.</span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card
          title={`Needs your decision (${d.pending_count + d.open_appeals + d.account_requests})`}
          aside={<Link href="/tpo/approvals" className="link text-xs">Open queue</Link>}
          className="xl:col-span-4"
        >
          {d.open_appeals > 0 && (
            <Link href="/tpo/approvals?tab=appeals" className="mb-3 flex items-center justify-between rounded-lg border border-warn/25 bg-warn-soft px-3 py-2 text-xs font-medium text-warn hover:border-warn/50">
              <span>{d.open_appeals} open student appeal{d.open_appeals > 1 ? "s" : ""}</span>
              <ArrowRight className="size-3.5" />
            </Link>
          )}
          {d.account_requests > 0 && (
            <Link href="/tpo/approvals?tab=accounts" className="mb-3 flex items-center justify-between rounded-lg border border-warn/25 bg-warn-soft px-3 py-2 text-xs font-medium text-warn hover:border-warn/50">
              <span>{d.account_requests} new account request{d.account_requests > 1 ? "s" : ""}</span>
              <ArrowRight className="size-3.5" />
            </Link>
          )}
          {!d.pending.length && !d.open_appeals && !d.account_requests ? (
            <EmptyState title="All caught up" art="check"><p>No agent proposals or appeals are waiting right now.</p></EmptyState>
          ) : (
            <ul className="divide-y divide-line">
              {d.pending.map((p) => (
                <li key={p.id} className="py-3.5 first:pt-0 last:pb-0">
                  <Link href="/tpo/approvals" className="text-sm font-semibold text-ink hover:text-brand hover:underline">{p.title}</Link>
                  <p className="mt-1 text-xs leading-relaxed text-muted">{p.rationale}</p>
                  <div className="mt-2.5 flex items-center justify-between">
                    <span className="tag-muted">{words(p.agent_name)}</span>
                    <Link href="/tpo/approvals" className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:underline">
                      Review <ArrowRight className="size-3" />
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Upcoming drives" aside={<Link href="/tpo/drives" className="link text-xs">Manage drives</Link>} className="xl:col-span-8">
          {d.drives.length ? (
            <DataTable caption="Upcoming drives" rows={d.drives} columns={[
              { head: "Company", cell: (r) => <Link href={`/tpo/drives/${r.id}`} className="font-semibold text-info hover:text-brand hover:underline">{r.company_name}</Link> },
              { head: "Role", cell: (r) => r.role_title },
              { head: "Tier", cell: (r) => <span className="tag-muted">{words(r.offer_tier)}</span> },
              { head: "LPA", right: true, cell: (r) => r.ctc_lpa.toFixed(1) },
              { head: "Date", cell: (r) => <span className="whitespace-nowrap tabular-nums text-muted">{formatDate(r.drive_date)}</span> },
              { head: "Status", cell: (r) => <StatusPill status={r.status} /> },
            ]} />
          ) : <EmptyState title="No drives planned"><Link href="/tpo/drives" className="link">Plan the first one</Link></EmptyState>}
        </Card>

        <Card title="Recent audit entries" aside={<Link href="/tpo/audit" className="link text-xs">Audit trail</Link>} className="xl:col-span-4">
          {d.audit.length > 0 && (
            <div className="paper-dots mb-4 rounded-lg border border-line bg-paper/50 p-2.5">
              <AuditChainDiagram entries={d.audit} />
            </div>
          )}
          <ul className="divide-y divide-line/80">
            {d.audit.slice(0, 4).map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2 py-2.5 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-ink">{words(a.action_type)}</p>
                  <p className="text-[11px] text-subtle tabular-nums">{a.entry_hash.slice(0, 10)}</p>
                </div>
                <span className="shrink-0 text-[11px] text-muted tabular-nums">{formatTime(a.created_at)}</span>
              </li>
            ))}
          </ul>
        </Card>

        {skills.length > 0 && (
          <Card
            title="Verified share by branch"
            className="xl:col-span-12"
            aside={
              <div className="flex items-center gap-2 text-xs text-muted">
                <span>0%</span>
                <div className="flex gap-0.5" aria-hidden>
                  <span className="h-3 w-4 rounded-sm bg-[#F2F0EA]" />
                  <span className="h-3 w-4 rounded-sm bg-[#E4EFE8]" />
                  <span className="h-3 w-4 rounded-sm bg-[#B9D7C4]" />
                  <span className="h-3 w-4 rounded-sm bg-[#539A70]" />
                  <span className="h-3 w-4 rounded-sm bg-[#166534]" />
                </div>
                <span>55%+</span>
              </div>
            }
          >
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Verified share by branch">
              <table className="w-full min-w-[600px] border-separate border-spacing-1.5 text-center">
                <caption className="sr-only">Share of each branch with a current verification, by skill</caption>
                <thead>
                  <tr>
                    <th scope="col" className="px-2 py-1 text-left text-xs font-medium text-muted">Branch</th>
                    {skills.map((s) => <th key={s} scope="col" className="px-2 py-1 text-xs font-medium text-muted">{s}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {d.coverage.map((row) => (
                    <tr key={row.branch}>
                      <th scope="row" className="px-2 py-1 text-left text-xs font-semibold text-ink">
                        {words(row.branch).length > 5 ? words(row.branch) : row.branch}
                      </th>
                      {skills.map((s) => {
                        const v = row.skills[s] ?? 0;
                        const [bg, fg] = heatTone(v);
                        return (
                          <td
                            key={s}
                            title={`${row.branch}, ${s}: ${percent(v)}`}
                            className="rounded-md px-2 py-2 text-xs font-medium tabular-nums"
                            style={{ background: bg, color: fg }}
                          >
                            {percent(v)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
