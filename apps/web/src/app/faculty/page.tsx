"use client";

import { ExternalLink } from "lucide-react";
import { useState } from "react";
import { Button, Card, EmptyState, Load, NoteDialog, Notice, PageHeader } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";

export default function Faculty() {
  const state = useApi<Schemas["CosignItem"][]>("/faculty/cosign-queue");
  const [asking, setAsking] = useState<{ item: Schemas["CosignItem"]; approve: boolean }>();
  const [message, setMessage] = useState<string>();
  const { busy, error, run, clear } = useAction();
  const ask = (item: Schemas["CosignItem"], approve: boolean) => { clear(); setMessage(undefined); setAsking({ item, approve }); };
  return (
    <>
      <PageHeader title="Co-sign queue" description="Student work that a code challenge cannot check. Your co-sign verifies the skill." />
      {message && <div className="mb-4"><Notice tone="pass">{message}</Notice></div>}
      <Load state={state}>
        {(items) => items.length ? (
          <div className="space-y-4">{items.map((i) => (
            <Card key={i.evidence_id} title={`${i.skill}: ${i.student_name}`} aside={<span className="text-muted">Sent {formatDate(i.created_at)}</span>}>
              <p className="text-muted">{i.branch}, {i.kind === "FACULTY_COSIGN" ? "project, design or lab work" : words(i.kind).toLowerCase()}</p>
              <p className="mt-2">{i.note}</p>
              {/^https?:/.test(i.uri) && <a href={i.uri} target="_blank" rel="noopener noreferrer" className="link mt-3 inline-flex items-center gap-1.5 break-all">{i.uri} <ExternalLink aria-label="opens in a new tab" className="size-4 shrink-0" /></a>}
              <div className="mt-4 flex gap-2.5"><Button primary onClick={() => ask(i, true)}>Co-sign</Button><Button onClick={() => ask(i, false)}>Return</Button></div>
            </Card>
          ))}</div>
        ) : <EmptyState title="Nothing is waiting for you" art="check">New student work appears here when it is sent for co-sign.</EmptyState>}
      </Load>
      <NoteDialog open={!!asking} onClose={() => setAsking(undefined)} busy={busy} error={error} title={asking ? `${asking.approve ? "Co-sign" : "Return"} ${asking.item.skill} for ${asking.item.student_name}?` : ""} confirm={asking?.approve ? "Co-sign" : "Return"}
        onConfirm={(note) => run(async () => { const out = await request<Schemas["Message"]>("/verify/faculty-cosign", { body: { evidence_id: asking!.item.evidence_id, approve: asking!.approve, note } }); setAsking(undefined); setMessage(out.message); state.reload(); })} />
    </>
  );
}
