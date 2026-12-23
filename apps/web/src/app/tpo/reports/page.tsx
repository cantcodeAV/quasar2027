"use client";

import { DownloadButton } from "@/components/download";
import { Card, KpiCard, Load, PageHeader } from "@/components/ui";
import type { Schemas } from "@/lib/api";
import { useApi } from "@/lib/hooks";

export default function Reports() {
  const state = useApi<Schemas["DashboardOut"]>("/tpo/dashboard");
  const today = new Date().toISOString().slice(0, 10);
  return (
    <>
      <PageHeader
        graphic
        eyebrow="Placement office · Accreditation"
        title="Reports"
        description="The figures accreditation teams ask for, computed directly from current records."
        action={
          <div className="flex flex-wrap gap-2.5">
            <DownloadButton path="/exports/naac-nirf?format=xlsx" filename={`naac-nirf-${today}.xlsx`}>Excel workbook</DownloadButton>
            <DownloadButton primary path="/exports/naac-nirf?format=pdf" filename={`naac-nirf-${today}.pdf`}>PDF summary</DownloadButton>
          </div>
        }
      />
      <Load state={state}>
        {(d) => (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {d.kpis.slice(0, 3).map((k) => (
                <KpiCard
                  key={k.key}
                  label={k.label}
                  value={k.value === null ? "No data" : `${k.value}${k.unit === "%" ? "%" : ` ${k.unit}`}`}
                  note={k.meaning}
                />
              ))}
            </div>
            <Card title="All figures in the export">
              <dl className="divide-y divide-line">
                {d.kpis.map((k) => (
                  <div key={k.key} className="flex flex-wrap items-baseline justify-between gap-x-6 py-3.5 first:pt-0 last:pb-0">
                    <dt>
                      <span className="text-sm font-medium text-ink">{k.label}</span>
                      <span className="mt-0.5 block text-xs text-muted">{k.meaning}</span>
                    </dt>
                    <dd className="text-lg font-semibold tabular-nums text-ink">
                      {k.value === null ? "No data" : `${k.value}${k.unit === "%" ? "%" : ` ${k.unit}`}`}
                    </dd>
                  </div>
                ))}
              </dl>
              <p className="mt-4 rounded-lg border border-line bg-paper/60 px-3.5 py-2.5 text-xs text-muted">
                Exports also cover branch outcomes, salary bands, higher studies, skill coverage, fairness checks, and audit verification. Working summary only — not an official NAAC or NIRF submission form.
              </p>
            </Card>
          </div>
        )}
      </Load>
    </>
  );
}
