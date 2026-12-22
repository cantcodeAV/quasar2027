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
      <PageHeader title="Students" description="Everyone in this batch, with their verified skills and readiness." />
      <div className="mb-4 flex flex-wrap gap-3">
        <input type="search" aria-label="Search by name or roll number" placeholder="Name or roll number" value={typed} maxLength={80} onChange={(e) => setTyped(e.target.value)} className="field max-w-xs" />
        <select aria-label="Branch" value={query.branch} onChange={(e) => setQuery({ branch: e.target.value, page: "0" })} className="field w-auto"><option value="">All branches</option>{BRANCHES.map((b) => <option key={b}>{b}</option>)}</select>
      </div>
      <Tabs label="Filter" value={query.filter} options={[["all", "All"], ["at_risk", "At risk"], ["placed", "Has an offer"], ["minor", "Under 18"]]} onChange={(filter) => setQuery({ filter, page: "0" })} />
      <Load state={state}>
        {(data) => data.items.length ? (
          <Card>
            <DataTable caption="Students" rows={data.items} onOpen={(s) => setQuery({ student: s.id }, true)} openLabel={(s) => `Open ${s.name}`} columns={[
              { head: "Name", cell: (s) => s.name }, { head: "Roll number", cell: (s) => <span className="whitespace-nowrap">{s.roll_number}</span> }, { head: "Branch", cell: (s) => s.branch },
              { head: "CGPA", right: true, cell: (s) => s.cgpa.toFixed(2) }, { head: "Backlogs", right: true, cell: (s) => s.active_backlogs },
              { head: "Offer", cell: (s) => (s.current_offer_tier === "NONE" ? <span className="text-muted">None</span> : words(s.current_offer_tier)) },
              { head: "Verified skills", cell: (s) => s.verified_skills.join(", ") || <span className="text-muted">None</span> },
              { head: "Readiness", right: true, cell: (s) => s.readiness_score?.toFixed(0) ?? "" },
              { head: "Flags", cell: (s) => <span className="flex flex-col">{s.at_risk_flag && <StatusPill status="AT_RISK" />}{s.is_minor && <StatusPill status={s.parental_consent_verified ? "PASS" : "PENDING"} label={s.parental_consent_verified ? "Under 18, consent given" : "Under 18, consent needed"} />}</span> },
            ]} />
            <div className="mt-4 flex items-center justify-between text-muted">
              <span>{page * SIZE + 1} to {page * SIZE + data.items.length} of {data.total}</span>
              <span className="flex gap-2"><Button disabled={page === 0} onClick={() => setQuery({ page: String(page - 1) })}>Previous</Button><Button disabled={(page + 1) * SIZE >= data.total} onClick={() => setQuery({ page: String(page + 1) })}>Next</Button></span>
            </div>
          </Card>
        ) : <EmptyState title="No students match"><Button onClick={() => { setTyped(""); setQuery({ q: "", branch: "", filter: "all", page: "0" }); }} className="mt-2">Clear filters</Button></EmptyState>}
      </Load>
      <Drawer open={!!query.student} onClose={() => setQuery({ student: "" })} title="Student">{query.student && <Detail id={query.student} onChange={state.reload} />}</Drawer>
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
          <div><p className="text-lg font-semibold">{p.name}</p><p className="text-muted">{p.roll_number}, {p.branch}, CGPA {p.cgpa.toFixed(2)}, {p.active_backlogs} backlogs</p></div>
          {message && <Notice tone="pass">{message}</Notice>}
          {p.is_minor && (
            <Notice tone={p.parental_consent_verified ? "pass" : "warn"}>
              <p>Under 18. {p.parental_consent_verified ? "A guardian's consent is on record." : "Locked until a guardian's consent is checked."} Typing signals are never collected.</p>
              <Button className="mt-3" onClick={() => { clear(); setAsking("consent"); }}>{p.parental_consent_verified ? "Withdraw consent" : "Record consent"}</Button>
            </Notice>
          )}
          {p.readiness && <section><h3 className="mb-3 font-semibold">Readiness</h3><ReadinessFactors data={p.readiness} /></section>}
          <section><h3 className="mb-3 font-semibold">Skills</h3><SkillList skills={p.skills} />
            {p.skills.some((s) => s.credential) && <div className="mt-4 flex flex-wrap gap-2">{p.skills.filter((s) => s.credential).map((s) => <Button key={s.id} onClick={() => { clear(); setAsking(s); }}>Revoke {s.name}</Button>)}</div>}
          </section>
          <NoteDialog open={!!asking} onClose={() => setAsking(undefined)} busy={busy} error={error} onConfirm={(note) => finish(note, p)}
            title={asking === "consent" ? (p.parental_consent_verified ? "Withdraw parental consent?" : "Record parental consent?") : `Revoke ${asking?.name ?? ""}?`}
            confirm={asking === "consent" ? (p.parental_consent_verified ? "Withdraw consent" : "Record consent") : "Revoke credential"}>
            <p className="mb-4 text-muted">{asking === "consent" ? "Note how you checked the guardian's identity and decision." : "The credential stops verifying and the skill no longer counts towards drives."}</p>
          </NoteDialog>
        </div>
      )}
    </Load>
  );
}
