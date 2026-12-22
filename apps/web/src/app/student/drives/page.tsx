"use client";

import Link from "next/link";
import { useState } from "react";
import { DownloadButton } from "@/components/download";
import { Button, Card, EmptyState, Load, NoteDialog, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Row = Schemas["DriveEligibility"];

export default function StudentDrives() {
  const state = useApi<Schemas["RecourseOut"]>("/students/me/recourse");
  const appeals = useApi<Schemas["AppealOut"][]>(state.data ? "/students/me/appeals" : null);
  const [query, setQuery] = useQuery({ tab: "eligible" });
  const [appealing, setAppealing] = useState<Row>();
  const { busy, error, run, clear } = useAction();
  return (
    <>
      <PageHeader title="Drives" description="Every open drive, checked against the officer's published rule." />
      <Load state={state}>
        {({ drives }) => {
          const yes = drives.filter((d) => d.eligible);
          const shown = query.tab === "eligible" ? yes : drives.filter((d) => !d.eligible);
          return (
            <>
              <Tabs label="Eligibility" value={query.tab} options={[["eligible", `Eligible (${yes.length})`], ["not-yet", `Not yet eligible (${drives.length - yes.length})`]]} onChange={(tab) => setQuery({ tab })} />
              {shown.length ? (
                <div className="space-y-4">{shown.map((d) => (
                  <Card key={d.drive_id} title={d.company_name} aside={<StatusPill status={d.eligible ? "ELIGIBLE" : "NOT_ELIGIBLE"} label={d.via_appeal ? "Eligible by appeal" : d.eligible ? "Eligible" : "Not yet eligible"} />}>
                    <p className="flex flex-wrap gap-x-4 text-muted"><span>{d.role_title}</span><span>{words(d.offer_tier)}</span><span>{d.ctc_lpa} LPA</span><span>{formatDate(d.drive_date)}</span></p>
                    {d.eligible ? (
                      <div className="mt-4"><DownloadButton path={`/students/me/resume.pdf?role=${encodeURIComponent(d.role_title)}`} filename={`resume-${d.company_name.toLowerCase().replaceAll(" ", "-")}.pdf`}>Resume for this role</DownloadButton></div>
                    ) : <Steps drive={d} onAppeal={() => { clear(); setAppealing(d); }} />}
                  </Card>
                ))}</div>
              ) : query.tab === "eligible" ? <EmptyState title="No drives are open to you yet"><button type="button" className="link" onClick={() => setQuery({ tab: "not-yet" })}>See what each one needs</button></EmptyState>
                : <EmptyState title="Nothing is out of reach">You qualify for every open drive.</EmptyState>}
              {!!appeals.data?.length && (
                <Card title="Your appeals" className="mt-6">
                  <ul className="divide-y divide-line">{appeals.data.map((a) => <li key={a.id} className="flex flex-wrap justify-between gap-2 py-3 first:pt-0"><div><p className="font-medium">{a.company_name}</p><p className="text-muted">{a.student_note}</p></div><StatusPill status={a.status} /></li>)}</ul>
                </Card>
              )}
            </>
          );
        }}
      </Load>
      <NoteDialog open={!!appealing} onClose={() => setAppealing(undefined)} title={`Appeal to ${appealing?.company_name ?? ""}`} confirm="Send appeal" label="Why should this be looked at again?" busy={busy} error={error}
        onConfirm={(note) => run(async () => {
          await request("/students/me/appeals", { body: { drive_id: appealing!.drive_id, note } });
          setAppealing(undefined); state.reload(); appeals.reload();
        })}>
        <p className="mb-4 text-muted">Your record and the rule are saved as they are now, so the officer sees exactly what you see.</p>
      </NoteDialog>
    </>
  );
}

function Steps({ drive: d, onAppeal }: { drive: Row; onAppeal: () => void }) {
  return (
    <div className="mt-4 border-t border-line pt-4">
      <h3 className="font-medium">{d.achievable ? "What would make you eligible" : "What the rule asks for"}</h3>
      <ul className="mt-2 space-y-4">
        {d.steps.map((s, i) => (
          <li key={i}>
            <div className="flex flex-wrap items-center justify-between gap-3"><p>{s.action}{!s.actionable && <span className="block text-muted">You cannot change this one.</span>}</p>{s.link && <Link href={s.link} className="btn-plain">Verify {s.skill}</Link>}</div>
            {s.learning_path.length > 0 && <details className="mt-1"><summary className="text-info">Learning path</summary><ol className="mt-2 list-decimal space-y-1 pl-5">{s.learning_path.map((l) => <li key={l.step}><span className="font-medium">{l.step}.</span> <span className="text-muted">{l.detail}</span></li>)}</ol></details>}
          </li>
        ))}
      </ul>
      <div className="mt-4">{d.appeal_status ? <span className="flex gap-2">Your appeal: <StatusPill status={d.appeal_status} /></span> : <Button onClick={onAppeal}>Appeal this decision</Button>}</div>
    </div>
  );
}
