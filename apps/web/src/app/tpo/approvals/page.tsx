"use client";

import { useState } from "react";
import { Button, Card, EmptyState, Load, NoteDialog, Notice, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatTime, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Decision = { path: string; decision: string; title: string; confirm: string };
const agents: [string, string][] = [["run-gap-profiler", "Check skill gaps"], ["run-forecast", "Update forecast"], ["build-playbooks", "Review recruiter feedback"]];

export default function Approvals() {
  const [query, setQuery] = useQuery({ tab: "proposals", show: "open" });
  const appeals = query.tab === "appeals";
  const open = query.show === "open";
  const proposalState = useApi<Schemas["ProposalOut"][]>(appeals ? null : `/tpo/hitl?status=${open ? "PENDING" : "DECIDED"}`);
  const appealState = useApi<Schemas["AppealOut"][]>(appeals ? `/tpo/appeals?status=${open ? "OPEN" : "DECIDED"}` : null);
  const reload = appeals ? appealState.reload : proposalState.reload;
  const [asking, setAsking] = useState<Decision>();
  const [message, setMessage] = useState<string>();
  const decide = useAction();
  const agent = useAction();
  const ask = (decision: Decision) => { decide.clear(); setMessage(undefined); setAsking(decision); };
  return (
    <>
      <PageHeader title="Approvals" description="Agents and students can ask. Nothing changes until you decide." />
      <Tabs label="Type" value={query.tab} options={[["proposals", "Agent proposals"], ["appeals", "Student appeals"]]} onChange={(tab) => setQuery({ tab })} />
      <Tabs label="Status" value={query.show} options={[["open", "Waiting"], ["done", "Decided"]]} onChange={(show) => setQuery({ show })} />
      {(message || agent.error) && <div className="mb-4"><Notice tone={agent.error ? "warn" : "pass"}>{agent.error ?? message}</Notice></div>}
      {appeals ? (
        <Load state={appealState}>
          {(items) => items.length ? <div className="space-y-4">{items.map((a) => (
            <Card key={a.id} title={`${a.student_name}: ${a.company_name}`} aside={<StatusPill status={a.status} />}>
              <p>{a.student_note}</p>
              <p className="mt-3 text-muted">Did not meet, under rule {a.version_tag}: {a.reasons.join("; ")}</p>
              {a.status === "OPEN" && <div className="mt-4 flex gap-3">
                <Button onClick={() => ask({ path: `/tpo/appeals/${a.id}/decide`, decision: "APPROVED", title: `Approve ${a.student_name}'s appeal?`, confirm: "Approve appeal" })}>Approve</Button>
                <Button onClick={() => ask({ path: `/tpo/appeals/${a.id}/decide`, decision: "REJECTED", title: `Reject ${a.student_name}'s appeal?`, confirm: "Reject appeal" })}>Reject</Button>
              </div>}
            </Card>
          ))}</div> : <EmptyState title={open ? "No appeals are waiting" : "No appeals decided yet"} />}
        </Load>
      ) : (
        <>
          {open && <div className="mb-4 flex flex-wrap gap-3">{agents.map(([id, label]) => <Button key={id} disabled={agent.busy} onClick={() => agent.run(async () => { setMessage(undefined); setMessage((await request<Schemas["AgentRun"]>(`/tpo/agents/${id}`, { method: "POST" })).message); proposalState.reload(); })}>{label}</Button>)}</div>}
          <Load state={proposalState}>
            {(items) => items.length ? <div className="space-y-4">{items.map((p) => (
              <Card key={p.id} title={p.title} aside={<StatusPill status={p.status} />}>
                <p>{p.rationale}</p>
                <p className="mt-2 text-muted">{words(p.agent_name)}, {formatTime(p.created_at)}</p>
                {p.reviewer_note && <p className="mt-2">Your note: {p.reviewer_note}</p>}
                {p.status === "PENDING" && <div className="mt-4 flex gap-3">
                  <Button onClick={() => ask({ path: `/tpo/hitl/${p.id}/decide`, decision: "APPROVED", title: "Approve this proposal?", confirm: "Approve" })}>Approve</Button>
                  <Button onClick={() => ask({ path: `/tpo/hitl/${p.id}/decide`, decision: "OVERRIDDEN", title: "Override this proposal?", confirm: "Override" })}>Override</Button>
                </div>}
              </Card>
            ))}</div> : <EmptyState title={open ? "No proposals are waiting" : "Nothing decided yet"}>{open && "Run a check above to look for new ones."}</EmptyState>}
          </Load>
        </>
      )}
      <NoteDialog open={!!asking} onClose={() => setAsking(undefined)} title={asking?.title ?? ""} confirm={asking?.confirm ?? ""} busy={decide.busy} error={decide.error}
        onConfirm={(note) => decide.run(async () => {
          const out = await request<Schemas["Message"]>(asking!.path, { body: { decision: asking!.decision, note } });
          setAsking(undefined); setMessage(out.message); reload();
        })} />
    </>
  );
}
