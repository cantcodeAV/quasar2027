"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { Card, DataTable, EmptyState, KpiCard, Load, PageHeader, StatusPill } from "@/components/ui";
import type { Schemas } from "@/lib/api";
import { formatDate, formatTime, percent, words } from "@/lib/format";
import { useApi } from "@/lib/hooks";

const GapChart = dynamic(() => import("@/components/gap-chart").then((m) => m.GapChart), { ssr: false, loading: () => <div role="status" aria-label="Loading" className="h-96 animate-pulse rounded-lg bg-line" /> });

export default function Overview() {
  const state = useApi<Schemas["DashboardOut"]>("/tpo/dashboard");
  return (
    <>
      <PageHeader title="Overview" description="Where this batch stands today, and what needs your decision." action={<Link href="/tpo/drives" className="btn-primary">Plan a drive</Link>} />
      <Load state={state}>{(d) => <Dashboard d={d} />}</Load>
    </>
  );
}

function Dashboard({ d }: { d: Schemas["DashboardOut"] }) {
  const { forecast: f } = d;
  const coverage = d.kpis.find((k) => k.key === "verified_coverage");
  const nextDrive = d.fairness[0];
  const skills = d.skill_gaps.map((g) => g.skill);
  const model = f.engine === "LIGHTGBM"
    ? `LightGBM on ${f.outcomes} past outcomes${f.synthetic_training_data ? " (synthetic)" : ""}`
    : `Weighted formula. A trained model needs ${f.outcomes_needed} past outcomes; there are ${f.outcomes}.`;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Six-month placement forecast" value={f.placement_forecast === null ? "No data" : `${f.placement_forecast.toFixed(1)}%`} note={model} />
        <KpiCard label="Verified skill coverage" value={coverage?.value == null ? "No data" : `${coverage.value}%`} note={`Of ${d.cohort} students`} />
        <KpiCard label="At-risk students" value={String(f.at_risk_count)} note={f.flagged_count ? `${f.flagged_count} flagged after approval` : "None flagged until you approve"} />
        <KpiCard label={nextDrive ? `Fairness ratio, ${nextDrive.company_name}` : "Fairness ratio"} value={nextDrive?.ratio == null ? "Undefined" : nextDrive.ratio.toFixed(2)} status={nextDrive?.status ?? undefined} note={nextDrive ? "0.80 or more passes" : "No drive is published"} />
      </div>
      <div className="grid gap-6 xl:grid-cols-12">
        <Card title="Skill demand and verified supply" className="xl:col-span-8">
          {d.skill_gaps.length ? <GapChart gaps={d.skill_gaps} /> : <EmptyState title="No job descriptions yet" />}
          {d.trends.map((t) => (
            <p key={t.skill} className="mt-4 border-t border-line pt-4">
              <span className="font-medium">{t.skill} workshop:</span> weak students fell from {t.weak_before}% to {t.weak_after}%.
            </p>
          ))}
        </Card>
        <Card title="Needs action" aside={<Link href="/tpo/approvals" className="link">All {d.pending_count}</Link>} className="xl:col-span-4">
          {d.open_appeals > 0 && <Link href="/tpo/approvals?tab=appeals" className="link mb-3 block">{d.open_appeals} open appeal{d.open_appeals > 1 && "s"}</Link>}
          {!d.pending.length && !d.open_appeals && <p className="text-muted">Nothing is waiting for you.</p>}
          <ul className="divide-y divide-line">
            {d.pending.map((p) => (
              <li key={p.id} className="py-3 first:pt-0"><Link href="/tpo/approvals" className="font-medium hover:underline">{p.title}</Link><p className="mt-1 text-muted">{p.rationale}</p></li>
            ))}
          </ul>
        </Card>
        <Card title="Upcoming drives" className="xl:col-span-8">
          {d.drives.length ? (
            <DataTable caption="Upcoming drives" rows={d.drives} columns={[
              { head: "Company", cell: (r) => <Link href={`/tpo/drives/${r.id}`} className="font-medium text-info hover:underline">{r.company_name}</Link> },
              { head: "Role", cell: (r) => r.role_title }, { head: "Tier", cell: (r) => words(r.offer_tier) },
              { head: "LPA", right: true, cell: (r) => r.ctc_lpa.toFixed(1) }, { head: "Date", cell: (r) => formatDate(r.drive_date) },
              { head: "Status", cell: (r) => <StatusPill status={r.status} /> },
            ]} />
          ) : <EmptyState title="No drives planned"><Link href="/tpo/drives" className="link">Plan the first one</Link></EmptyState>}
        </Card>
        <Card title="Recent audit entries" aside={<Link href="/tpo/audit" className="link">Audit trail</Link>} className="xl:col-span-4">
          <ul className="space-y-3">
            {d.audit.map((a) => (
              <li key={a.id}><p className="flex justify-between gap-2"><span>{words(a.action_type)}</span><span className="text-muted">{formatTime(a.created_at)}</span></p><p className="truncate font-mono text-xs text-muted">{a.entry_hash}</p></li>
            ))}
          </ul>
        </Card>
        {skills.length > 0 && (
          <Card title="Verified share by branch" className="xl:col-span-12">
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Verified share by branch">
              <table className="w-full border-separate border-spacing-0.5 text-center">
                <caption className="sr-only">Share of each branch with a current verification, by skill</caption>
                <thead><tr><th scope="col" className="p-2 text-left font-medium text-muted">Branch</th>{skills.map((s) => <th key={s} scope="col" className="p-2 font-medium text-muted">{s}</th>)}</tr></thead>
                <tbody>
                  {d.coverage.map((row) => (
                    <tr key={row.branch}>
                      <th scope="row" className="p-2 text-left font-medium">{words(row.branch).length > 5 ? words(row.branch) : row.branch}</th>
                      {skills.map((s) => { const v = row.skills[s] ?? 0; return <td key={s} title={`${row.branch}, ${s}: ${percent(v)}`} className="rounded p-2 tabular-nums" style={{ background: `rgb(14 165 233 / ${0.06 + v * 0.5})` }}>{percent(v)}</td>; })}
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
