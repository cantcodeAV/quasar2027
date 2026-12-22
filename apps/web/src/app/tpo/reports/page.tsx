"use client";

import { DownloadButton } from "@/components/download";
import { Card, Load, PageHeader } from "@/components/ui";
import type { Schemas } from "@/lib/api";
import { useApi } from "@/lib/hooks";

export default function Reports() {
  const state = useApi<Schemas["DashboardOut"]>("/tpo/dashboard");
  const today = new Date().toISOString().slice(0, 10);
  return (
    <>
      <PageHeader title="Reports" description="The figures accreditation teams ask for, computed from current records."
        action={<div className="flex flex-wrap gap-3">
          <DownloadButton path="/exports/naac-nirf?format=xlsx" filename={`naac-nirf-${today}.xlsx`}>Excel workbook</DownloadButton>
          <DownloadButton primary path="/exports/naac-nirf?format=pdf" filename={`naac-nirf-${today}.pdf`}>PDF summary</DownloadButton>
        </div>} />
      <Load state={state}>
        {(d) => (
          <Card title="Key figures in the report">
            <dl className="divide-y divide-line">
              {d.kpis.map((k) => (
                <div key={k.key} className="flex flex-wrap items-baseline justify-between gap-x-6 py-3">
                  <dt><span className="font-medium">{k.label}</span><span className="block text-muted">{k.meaning}</span></dt>
                  <dd className="text-xl font-semibold tabular-nums">{k.value === null ? "No data" : `${k.value}${k.unit === "%" ? "%" : ` ${k.unit}`}`}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-muted">The files also cover branch outcomes, salary bands, higher studies, skill coverage, fairness and the audit check. They are a working summary, not the official NAAC or NIRF form.</p>
          </Card>
        )}
      </Load>
    </>
  );
}
