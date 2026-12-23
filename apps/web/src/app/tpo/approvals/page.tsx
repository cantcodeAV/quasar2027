"use client";

import { Play } from "lucide-react";
import { useState } from "react";
import { Button, Card, EmptyState, Load, NoteDialog, Notice, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatTime, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Decision = { path: string; decision: string; title: string; confirm: string };
const agents: [string, string][] = [
  ["run-gap-profiler", "Check skill gaps"],
  ["run-forecast", "Update forecast"],
  ["build-playbooks", "Review recruiter feedback"],
];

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

  const activeCount = appeals ? appealState.data?.length : proposalState.data?.length;

  return (
    <>
      <PageHeader
        eyebrow="Placement office · Human-in-the-loop"
        title="Approvals"
        description="Agents and students can ask. Nothing changes until you decide."
      />

      <div className="mb-5 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-line bg-paper/60 p-3.5">
        <div className="flex flex-wrap items-center gap-3">
          <Tabs
            label="Type"
            value={query.tab}
            options={[
              ["proposals", `Agent proposals${!appeals && activeCount !== undefined ? ` (${activeCount})` : ""}`],
              ["appeals", `Student appeals${appeals && activeCount !== undefined ? ` (${activeCount})` : ""}`],
            ]}
            onChange={(tab) => setQuery({ tab })}
            className="mb-0"
          />
          <span aria-hidden className="hidden h-5 w-px bg-line sm:inline-block" />
          <Tabs
            label="Status"
            value={query.show}
            options={[["open", "Waiting"], ["done", "Decided"]]}
            onChange={(show) => setQuery({ show })}
            className="mb-0"
          />
        </div>
        {!appeals && open && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-muted">Run check:</span>
            {agents.map(([id, label]) => (
              <Button
                key={id}
                disabled={agent.busy}
                className="min-h-8 px-3 py-1 text-xs"
                onClick={() => agent.run(async () => {
                  setMessage(undefined);
                  setMessage((await request<Schemas["AgentRun"]>(`/tpo/agents/${id}`, { method: "POST" })).message);
                  proposalState.reload();
                })}
              >
                <Play aria-hidden className="size-3 text-brand" />
                {label}
              </Button>
            ))}
          </div>
        )}
      </div>

      {(message || agent.error) && <div className="mb-4"><Notice tone={agent.error ? "warn" : "pass"}>{agent.error ?? message}</Notice></div>}

      {appeals ? (
        <Load state={appealState}>
          {(items) => items.length ? (
            <div className="space-y-4">
              {items.map((a) => (
                <Card key={a.id} title={`${a.student_name} · ${a.company_name}`} aside={<StatusPill status={a.status} />}>
                  <p className="text-sm text-ink">{a.student_note}</p>
                  <p className="mt-2.5 rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
                    Did not meet under rule <span className="font-semibold text-ink">{a.version_tag}</span>: {a.reasons.join("; ")}
                  </p>
                  {a.status === "OPEN" && (
                    <div className="mt-4 flex flex-wrap gap-2.5">
                      <Button primary onClick={() => ask({ path: `/tpo/appeals/${a.id}/decide`, decision: "APPROVED", title: `Approve ${a.student_name}'s appeal?`, confirm: "Approve appeal" })}>Approve appeal</Button>
                      <Button onClick={() => ask({ path: `/tpo/appeals/${a.id}/decide`, decision: "REJECTED", title: `Reject ${a.student_name}'s appeal?`, confirm: "Reject appeal" })}>Reject</Button>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          ) : <EmptyState title={open ? "No appeals are waiting" : "No appeals decided yet"} art="check" />}
        </Load>
      ) : (
        <Load state={proposalState}>
          {(items) => items.length ? (
            <div className="space-y-4">
              {items.map((p) => (
                <Card key={p.id} title={p.title} aside={<StatusPill status={p.status} />}>
                  <p className="text-sm leading-relaxed text-ink">{p.rationale}</p>
                  <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
                    <span className="tag-muted">{words(p.agent_name)}</span>
                    <span className="tabular-nums">{formatTime(p.created_at)}</span>
                  </div>
                  {p.reviewer_note && (
                    <p className="mt-3 rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
                      <span className="font-semibold text-ink">Your note:</span> {p.reviewer_note}
                    </p>
                  )}
                  {p.status === "PENDING" && (
                    <div className="mt-4 flex flex-wrap gap-2.5">
                      <Button primary onClick={() => ask({ path: `/tpo/hitl/${p.id}/decide`, decision: "APPROVED", title: "Approve this proposal?", confirm: "Approve" })}>Approve</Button>
                      <Button onClick={() => ask({ path: `/tpo/hitl/${p.id}/decide`, decision: "OVERRIDDEN", title: "Override this proposal?", confirm: "Override" })}>Override</Button>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          ) : (
            <EmptyState title={open ? "No proposals are waiting" : "Nothing decided yet"} art="check">
              {open && "Run one of the checks above to scan for new proposals."}
            </EmptyState>
          )}
        </Load>
      )}
      <NoteDialog
        open={!!asking}
        onClose={() => setAsking(undefined)}
        title={asking?.title ?? ""}
        confirm={asking?.confirm ?? ""}
        busy={decide.busy}
        error={decide.error}
        onConfirm={(note) => decide.run(async () => {
          const out = await request<Schemas["Message"]>(asking!.path, { body: { decision: asking!.decision, note } });
          setAsking(undefined); setMessage(out.message); reload();
        })}
      />
    </>
  );
}
