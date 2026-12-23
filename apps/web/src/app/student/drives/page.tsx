"use client";

import Link from "next/link";
import { useState } from "react";
import { DownloadButton } from "@/components/download";
import { Button, Card, EmptyState, Load, NoteDialog, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Row = Schemas["DriveEligibility"];

const tierClass = (tier: string) =>
  tier === "SUPER_DREAM"
    ? "border-brand/30 bg-brand-soft text-brand"
    : tier === "DREAM"
      ? "border-info/25 bg-info-soft text-info"
      : "border-line bg-paper text-muted";

export default function StudentDrives() {
  const state = useApi<Schemas["RecourseOut"]>("/students/me/recourse");
  const appeals = useApi<Schemas["AppealOut"][]>(state.data ? "/students/me/appeals" : null);
  const [query, setQuery] = useQuery({ tab: "" });
  const [appealing, setAppealing] = useState<Row>();
  const { busy, error, run, clear } = useAction();

  return (
    <>
      <PageHeader
        eyebrow="Student · Eligibility"
        title="Drives"
        description="Every open drive, checked against the officer's published rule."
      />
      <Load state={state}>
        {({ drives }) => {
          const yes = drives.filter((d) => d.eligible);
          const no = drives.filter((d) => !d.eligible);
          // Default to "not-yet" when zero drives are open yet so students see actionable steps immediately.
          const activeTab = query.tab || (yes.length > 0 ? "eligible" : "not-yet");
          const shown = activeTab === "eligible" ? yes : no;

          return (
            <>
              <Tabs
                label="Eligibility"
                value={activeTab}
                options={[["eligible", `Eligible (${yes.length})`], ["not-yet", `Not yet eligible (${no.length})`]]}
                onChange={(tab) => setQuery({ tab })}
              />
              {shown.length ? (
                <div className="space-y-4">
                  {shown.map((d) => (
                    <Card
                      key={d.drive_id}
                      title={d.company_name}
                      aside={<StatusPill status={d.eligible ? "ELIGIBLE" : "NOT_ELIGIBLE"} label={d.via_appeal ? "Eligible by appeal" : d.eligible ? "Eligible" : "Not yet eligible"} />}
                    >
                      <div className="flex flex-wrap items-center gap-2.5 text-xs text-muted">
                        <span className="font-medium text-ink">{d.role_title}</span>
                        <span className={`tag-tier ${tierClass(d.offer_tier)}`}>{words(d.offer_tier)}</span>
                        <span className="tabular-nums">{d.ctc_lpa} LPA</span>
                        <span aria-hidden>·</span>
                        <span className="tabular-nums">{formatDate(d.drive_date)}</span>
                      </div>
                      {d.eligible ? (
                        <div className="mt-4">
                          <DownloadButton primary path={`/students/me/resume.pdf?role=${encodeURIComponent(d.role_title)}`} filename={`resume-${d.company_name.toLowerCase().replaceAll(" ", "-")}.pdf`}>
                            Resume for this role
                          </DownloadButton>
                        </div>
                      ) : <Steps drive={d} onAppeal={() => { clear(); setAppealing(d); }} />}
                    </Card>
                  ))}
                </div>
              ) : activeTab === "eligible" ? (
                <EmptyState title="No drives are open to you yet">
                  <p>Verify the required skills to unlock upcoming roles.</p>
                  <button type="button" className="btn-primary mt-3" onClick={() => setQuery({ tab: "not-yet" })}>See what each one needs</button>
                </EmptyState>
              ) : (
                <EmptyState title="Nothing is out of reach" art="check">You qualify for every open drive.</EmptyState>
              )}

              {!!appeals.data?.length && (
                <Card title="Your appeals" className="mt-6">
                  <ul className="divide-y divide-line">
                    {appeals.data.map((a) => (
                      <li key={a.id} className="flex flex-wrap justify-between gap-2 py-3 first:pt-0 last:pb-0">
                        <div>
                          <p className="text-sm font-semibold text-ink">{a.company_name}</p>
                          <p className="text-xs text-muted">{a.student_note}</p>
                        </div>
                        <StatusPill status={a.status} />
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
            </>
          );
        }}
      </Load>
      <NoteDialog
        open={!!appealing}
        onClose={() => setAppealing(undefined)}
        title={`Appeal to ${appealing?.company_name ?? ""}`}
        confirm="Send appeal"
        label="Why should this be looked at again?"
        busy={busy}
        error={error}
        onConfirm={(note) => run(async () => {
          await request("/students/me/appeals", { body: { drive_id: appealing!.drive_id, note } });
          setAppealing(undefined); state.reload(); appeals.reload();
        })}
      >
        <p className="mb-4 text-xs text-muted">Your record and the rule are saved as they are now, so the officer sees exactly what you see.</p>
      </NoteDialog>
    </>
  );
}

function Steps({ drive: d, onAppeal }: { drive: Row; onAppeal: () => void }) {
  return (
    <div className="mt-4 border-t border-line pt-4">
      <h3 className="text-xs font-semibold uppercase tracking-wider text-muted">
        {d.achievable ? "What would make you eligible" : "What the rule asks for"}
      </h3>
      <ul className="mt-3 space-y-3">
        {d.steps.map((s, i) => (
          <li key={i} className="rounded-lg border border-line bg-canvas p-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-ink">
                {s.action}
                {!s.actionable && <span className="mt-0.5 block text-xs text-muted">You cannot change this requirement.</span>}
              </p>
              {s.link && <Link href={s.link} className="btn-primary text-xs">Verify {s.skill}</Link>}
            </div>
            {s.learning_path.length > 0 && (
              <details className="mt-2">
                <summary className="text-xs font-medium text-info hover:text-brand">Learning path</summary>
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-xs">
                  {s.learning_path.map((l) => <li key={l.step}><span className="font-medium text-ink">{l.step}.</span> <span className="text-muted">{l.detail}</span></li>)}
                </ol>
              </details>
            )}
          </li>
        ))}
      </ul>
      <div className="mt-4">
        {d.appeal_status ? (
          <span className="inline-flex items-center gap-2 text-xs text-muted">Your appeal: <StatusPill status={d.appeal_status} /></span>
        ) : <Button onClick={onAppeal}>Appeal this decision</Button>}
      </div>
    </div>
  );
}
