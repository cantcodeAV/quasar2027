"use client";

import Link from "next/link";
import { useState } from "react";
import { BlindSwitch } from "@/components/blind-switch";
import { Button, Card, Dialog, EmptyState, Field, FormError, Load, Notice, PageHeader, StatusPill } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

export default function Shortlist() {
  const [query, setQuery] = useQuery({ blind: "on" });
  const state = useApi<Schemas["ShortlistOut"][]>(`/recruiters/shortlist?blind_mode=${query.blind === "on"}`);
  const skills = useApi<Schemas["SkillOption"][]>("/skills");
  const [open, setOpen] = useState<Schemas["ShortlistOut"]>();
  const [message, setMessage] = useState<string>();
  const { busy, error, run, clear } = useAction();
  return (
    <>
      <PageHeader title="Shortlist" description="Turn blind mode off to see names and contact details of people you shortlisted. They were told that you can." action={<BlindSwitch on={query.blind === "on"} onChange={(on) => setQuery({ blind: on ? "on" : "off" })} />} />
      {message && <div className="mb-4"><Notice tone="pass">{message}</Notice></div>}
      <Load state={state}>
        {(rows) => rows.length ? (
          <div className="space-y-4">{rows.map((r) => (
            <Card key={r.id} title={r.candidate.display_name} aside={<StatusPill status={r.status} />}>
              <p className="text-muted">{r.drive.replace(" - ", ", ")}, added {formatDate(r.created_at)}</p>
              {r.email && <p className="mt-1"><a className="link" href={`mailto:${r.email}`}>{r.email}</a></p>}
              <p className="mt-2">{r.candidate.branch}, CGPA {r.candidate.cgpa_band}. Verified: {r.candidate.skills.map((s) => s.skill).join(", ") || "none now"}</p>
              <div className="mt-4">{r.feedback_given ? <span className="tag-muted">Feedback sent</span> : <Button primary onClick={() => { clear(); setMessage(undefined); setOpen(r); }}>Give feedback</Button>}</div>
            </Card>
          ))}</div>
        ) : <EmptyState title="Nobody is shortlisted yet"><Link href="/recruiter" className="link">Find candidates</Link></EmptyState>}
      </Load>
      <Dialog open={!!open} onClose={() => setOpen(undefined)} title={`Feedback on ${open?.candidate.display_name ?? ""}`}>
        <form onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const topics = form.getAll("gap").map(String);
          void run(async () => {
            if (topics.length > 5) throw new Error("Choose up to five gaps");
            const out = await request<Schemas["Message"]>("/recruiters/feedback", { body: { shortlist_id: open!.id, rating: Number(form.get("rating")), outcome: form.get("outcome"), gap_topics: topics, comment: String(form.get("comment") ?? "").trim() || null } });
            setOpen(undefined); setMessage(out.message); state.reload();
          });
        }}>
          <Field label="Outcome">{(id) => <select id={id} name="outcome" className="field"><option value="SHORTLISTED">Still in process</option><option value="OFFERED">Offered</option><option value="REJECTED">Not selected</option></select>}</Field>
          <Field label="Rating">{(id) => <select id={id} name="rating" defaultValue="3" className="field"><option value="5">5, excellent</option><option value="4">4</option><option value="3">3, as expected</option><option value="2">2</option><option value="1">1, poor</option></select>}</Field>
          <fieldset className="mt-4"><legend className="mb-2 text-xs font-medium text-ink">Gaps you noticed (up to five)</legend><div className="grid max-h-40 grid-cols-2 gap-1 overflow-y-auto">{skills.data?.map((s) => <label key={s.name} className="flex min-h-8 items-center gap-2 text-sm"><input type="checkbox" name="gap" value={s.name} className="size-4 accent-[#B85D0E]" />{s.name}</label>)}</div></fieldset>
          <Field label="Comment (optional)" hint="The placement office can read this.">{(id) => <textarea id={id} name="comment" rows={3} maxLength={1000} className="field" />}</Field>
          <FormError message={error} />
          <div className="mt-6 flex justify-end gap-3"><Button onClick={() => setOpen(undefined)}>Cancel</Button><Button primary busy={busy} type="submit">Send feedback</Button></div>
        </form>
      </Dialog>
    </>
  );
}
