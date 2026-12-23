"use client";

import { useEffect, useState } from "react";
import { ReadinessFactors, SkillList } from "@/components/profile-parts";
import { Button, Card, DataTable, Drawer, EmptyState, Load, NoteDialog, Notice, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { words } from "@/lib/format";
import { useAction, useApi, useDebounced, useQuery } from "@/lib/hooks";
import { BRANCHES } from "@/lib/rule";

const SIZE = 25;

export default function Students() {
  const [query, setQuery] = useQuery({ q: "", branch: "", filter: "all", page: "0", student: "" });
  const [typed, setTyped] = useState(query.q);
  const search = useDebounced(typed);
  useEffect(() => { if (search !== query.q) setQuery({ q: search, page: "0" }); }, [search]); // eslint-disable-line react-hooks/exhaustive-deps
  const page = Math.max(0, Number(query.page) || 0);
  const params = new URLSearchParams({ q: query.q, filter: query.filter, limit: String(SIZE), offset: String(page * SIZE) });
  if (query.branch) params.set("branch", query.branch);
  const state = useApi<Schemas["StudentPage"]>(`/tpo/students?${params}`);

  return (
    <>
      <PageHeader eyebrow="Placement office · Batch directory" title="Students" description="Everyone in this batch, with verified skills, offers, and readiness." />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2.5">
          <input type="search" aria-label="Search by name or roll number" placeholder="Search name or roll number" value={typed} maxLength={80} onChange={(e) => setTyped(e.target.value)} className="field w-64" />
          <select aria-label="Branch" value={query.branch} onChange={(e) => setQuery({ branch: e.target.value, page: "0" })} className="field w-auto">
            <option value="">All branches</option>
            {BRANCHES.map((b) => <option key={b}>{b}</option>)}
          </select>
        </div>
        {state.data && <p className="text-xs font-medium tabular-nums text-muted">{state.data.total} matching student{state.data.total === 1 ? "" : "s"}</p>}
      </div>
      <Tabs label="Filter" value={query.filter} options={[["all", "All"], ["at_risk", "At risk"], ["placed", "Has an offer"], ["minor", "Under 18"]]} onChange={(filter) => setQuery({ filter, page: "0" })} />
      <Load state={state}>
        {(data) => data.items.length ? (
          <Card>
            <DataTable caption="Students" rows={data.items} onOpen={(s) => setQuery({ student: s.id }, true)} openLabel={(s) => `Open ${s.name}`} columns={[
              { head: "Name", cell: (s) => <span className="font-semibold">{s.name}</span> },
              { head: "Roll number", cell: (s) => <span className="whitespace-nowrap text-xs tabular-nums text-muted">{s.roll_number}</span> },
              { head: "Branch", cell: (s) => <span className="tag-muted">{s.branch}</span> },
              { head: "CGPA", right: true, cell: (s) => s.cgpa.toFixed(2) },
              { head: "Backlogs", right: true, cell: (s) => <span className={s.active_backlogs > 0 ? "font-semibold text-fail" : "text-muted"}>{s.active_backlogs}</span> },
              { head: "Offer", cell: (s) => (s.current_offer_tier === "NONE" ? <span className="text-xs text-subtle">None</span> : <span className="tag-tier border-pass/20 bg-pass-soft text-pass">{words(s.current_offer_tier)}</span>) },
              {
                head: "Verified skills",
                cell: (s) => s.verified_skills.length ? (
                  <div className="flex flex-wrap gap-1">
                    {s.verified_skills.map((sk) => <span key={sk} className="tag-skill">{sk}</span>)}
                  </div>
                ) : <span className="text-xs text-subtle">None</span>,
              },
              {
                head: "Readiness",
                right: true,
                cell: (s) => s.readiness_score == null ? <span className="text-xs text-subtle">—</span> : (
                  <div className="inline-flex items-center justify-end gap-2">
                    <span className="hidden h-1.5 w-14 overflow-hidden rounded-full bg-paper sm:inline-block" aria-hidden>
                      <span
                        className={`block h-full rounded-full ${s.readiness_score >= 75 ? "bg-pass" : s.readiness_score >= 55 ? "bg-brand" : "bg-fail"}`}
                        style={{ width: `${Math.min(100, s.readiness_score)}%` }}
                      />
                    </span>
                    <span className="w-7 text-right text-xs font-semibold tabular-nums text-ink">{s.readiness_score.toFixed(0)}</span>
                  </div>
                ),
              },
              {
                head: "Flags",
                cell: (s) => (
                  <span className="flex flex-col gap-1">
                    {s.at_risk_flag && <StatusPill status="AT_RISK" />}
                    {s.is_minor && <StatusPill status={s.parental_consent_verified ? "PASS" : "PENDING"} label={s.parental_consent_verified ? "Consent given" : "Consent needed"} />}
                    {!s.at_risk_flag && !s.is_minor && <span className="text-xs text-subtle">—</span>}
                  </span>
                ),
              },
            ]} />
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4 text-xs text-muted">
              <span className="tabular-nums">Showing {page * SIZE + 1}–{page * SIZE + data.items.length} of {data.total}</span>
              <span className="flex gap-2">
                <Button disabled={page === 0} onClick={() => setQuery({ page: String(page - 1) })}>Previous</Button>
                <Button disabled={(page + 1) * SIZE >= data.total} onClick={() => setQuery({ page: String(page + 1) })}>Next</Button>
              </span>
            </div>
          </Card>
        ) : <EmptyState title="No students match"><Button onClick={() => { setTyped(""); setQuery({ q: "", branch: "", filter: "all", page: "0" }); }} className="mt-3">Clear filters</Button></EmptyState>}
      </Load>
      <Drawer open={!!query.student} onClose={() => setQuery({ student: "" })} title="Student record">{query.student && <Detail id={query.student} onChange={state.reload} />}</Drawer>
    </>
  );
}

function Detail({ id, onChange }: { id: string; onChange: () => void }) {
  const state = useApi<Schemas["ProfileOut"]>(`/tpo/students/${id}`);
  const [asking, setAsking] = useState<"consent" | Schemas["SkillOut"]>();
  const { busy, error, run, clear } = useAction();
  const [message, setMessage] = useState<string>();
  const finish = (note: string, p: Schemas["ProfileOut"]) => run(async () => {
    const out = asking === "consent"
      ? await request<Schemas["Message"]>(`/tpo/students/${id}/parental-consent`, { body: { verified: !p.parental_consent_verified, note } })
      : await request<Schemas["Message"]>(`/tpo/credentials/${String(asking!.credential!.id).replace("urn:uuid:", "")}/revoke`, { body: { note } });
    setAsking(undefined); setMessage(out.message); state.reload(); onChange();
  });
  return (
    <Load state={state} rows={2}>
      {(p) => (
        <div className="space-y-6">
          <div className="rounded-lg border border-line bg-canvas p-4">
            <p className="text-lg font-semibold text-ink">{p.name}</p>
            <p className="mt-0.5 text-xs tabular-nums text-muted">{p.roll_number} · {p.branch} · CGPA {p.cgpa.toFixed(2)} · {p.active_backlogs} backlog{p.active_backlogs === 1 ? "" : "s"}</p>
          </div>
          {message && <Notice tone="pass">{message}</Notice>}
          {p.is_minor && (
            <Notice tone={p.parental_consent_verified ? "pass" : "warn"}>
              <p>Under 18. {p.parental_consent_verified ? "A guardian's consent is on record." : "Locked until a guardian's consent is checked."} Typing signals are never collected.</p>
              <Button className="mt-3" onClick={() => { clear(); setAsking("consent"); }}>{p.parental_consent_verified ? "Withdraw consent" : "Record consent"}</Button>
            </Notice>
          )}
          {p.readiness && <section><h3 className="mb-3 text-sm font-semibold">Readiness</h3><ReadinessFactors data={p.readiness} compact /></section>}
          <section>
            <h3 className="mb-3 text-sm font-semibold">Skills</h3>
            <SkillList skills={p.skills} />
            {p.skills.some((s) => s.credential) && (
              <div className="mt-4 flex flex-wrap gap-2">
                {p.skills.filter((s) => s.credential).map((s) => <Button key={s.id} onClick={() => { clear(); setAsking(s); }}>Revoke {s.name}</Button>)}
              </div>
            )}
          </section>
          <NoteDialog open={!!asking} onClose={() => setAsking(undefined)} busy={busy} error={error} onConfirm={(note) => finish(note, p)}
            title={asking === "consent" ? (p.parental_consent_verified ? "Withdraw parental consent?" : "Record parental consent?") : `Revoke ${asking?.name ?? ""}?`}
            confirm={asking === "consent" ? (p.parental_consent_verified ? "Withdraw consent" : "Record consent") : "Revoke credential"}>
            <p className="mb-4 text-xs text-muted">{asking === "consent" ? "Note how you checked the guardian's identity and decision." : "The credential stops verifying and the skill no longer counts towards drives."}</p>
          </NoteDialog>
        </div>
      )}
    </Load>
  );
}
