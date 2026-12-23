"use client";

import Link from "next/link";
import { useState } from "react";
import { BlindSwitch } from "@/components/blind-switch";
import { Button, Card, Drawer, EmptyState, Load, Notice, PageHeader, StatusPill } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { useAction, useApi, useDebounced, useQuery } from "@/lib/hooks";
import { BRANCHES } from "@/lib/rule";

type Candidate = Schemas["Candidate"];
const list = (value: string) => value.split(",").filter(Boolean);
const flip = (value: string, item: string) => (list(value).includes(item) ? list(value).filter((x) => x !== item) : [...list(value), item]).join(",");

export default function Search() {
  const [query, setQuery] = useQuery({ skills: "", branches: "", cgpa: "0", blind: "on", candidate: "", drive: "" });
  const drives = useApi<Schemas["DriveOut"][]>("/drives");
  const body = useDebounced(JSON.stringify({ skills: list(query.skills), branches: list(query.branches), min_cgpa: Math.min(10, Math.max(0, Number(query.cgpa) || 0)), blind_mode: query.blind === "on" }));
  const state = useApi<Schemas["SearchOut"]>("/recruiters/search", JSON.parse(body));
  const [message, setMessage] = useState<string>();
  const { busy, error, run, clear } = useAction();
  const [adding, setAdding] = useState<string>();
  const drive = drives.data?.find((d) => d.id === query.drive) ?? drives.data?.[0];
  const open = state.data?.items.find((c) => c.candidate_id === query.candidate);
  const shortlist = (c: Candidate) => { setAdding(c.candidate_id); setMessage(undefined); void run(async () => { setMessage((await request<Schemas["Message"]>("/recruiters/shortlist", { body: { candidate_id: c.candidate_id, drive_id: drive!.id } })).message); state.reload(); }); };
  const action = (c: Candidate) => c.shortlisted ? <StatusPill status="SHORTLISTED" /> : <Button primary busy={busy && adding === c.candidate_id} disabled={busy || !drive} onClick={() => shortlist(c)} className="min-h-8 px-3 py-1 text-xs">Shortlist</Button>;
  const feedback = error ? <Notice tone="fail">{error}</Notice> : message && <Notice tone="pass">{message}. <Link href="/recruiter/shortlist" className="link">Open shortlist</Link></Notice>;
  return (
    <>
      <PageHeader title="Find candidates" description="Only students who agreed to be found, matched on verified skills. Names stay hidden until you shortlist." action={<BlindSwitch on={query.blind === "on"} onChange={(on) => setQuery({ blind: on ? "on" : "off" })} />} />
      <div className="grid gap-6 lg:grid-cols-12">
        <Card title="Filters" className="self-start lg:col-span-3">
          <label className="block font-medium">Shortlist for<select value={drive?.id ?? ""} disabled={!drive} onChange={(e) => setQuery({ drive: e.target.value })} className="field mt-2 font-normal">{drives.data?.length ? drives.data.map((d) => <option key={d.id} value={d.id}>{d.role_title}</option>) : <option value="">No published drive</option>}</select></label>
          <fieldset className="mt-5"><legend className="mb-2 font-medium">Verified skills</legend><div className="flex flex-wrap gap-2">{(state.data?.available_skills ?? list(query.skills)).map((s) => <button key={s} type="button" aria-pressed={list(query.skills).includes(s)} onClick={() => setQuery({ skills: flip(query.skills, s) })} className="chip">{s}</button>)}</div></fieldset>
          <fieldset className="mt-5"><legend className="mb-2 font-medium">Branch</legend><div className="flex flex-wrap gap-2">{BRANCHES.map((b) => <button key={b} type="button" aria-pressed={list(query.branches).includes(b)} onClick={() => setQuery({ branches: flip(query.branches, b) })} className="chip">{b}</button>)}</div></fieldset>
          <label className="mt-5 block font-medium">Lowest CGPA<select value={query.cgpa} onChange={(e) => setQuery({ cgpa: e.target.value })} className="field mt-2 font-normal"><option value="0">Any</option>{[6, 7, 8, 9].map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
        </Card>
        <div className="min-w-0 lg:col-span-9">
          <div aria-live="polite" className="mb-4 empty:hidden">{!open && feedback}</div>
          <Load state={state}>
            {(d) => d.items.length ? (
              <>
                <p className="mb-3 text-muted">{d.total} candidate{d.total !== 1 && "s"}{d.total > d.items.length && `, first ${d.items.length} shown`}</p>
                <ul className="grid gap-4 md:grid-cols-2">{d.items.map((c) => (
                  <li key={c.candidate_id} className="card flex flex-col gap-3 p-5">
                    <div className="flex items-start justify-between gap-2"><div><h2 className="text-base font-semibold"><button type="button" className="text-info hover:text-brand hover:underline" onClick={() => { clear(); setMessage(undefined); setQuery({ candidate: c.candidate_id }, true); }}>{c.display_name}</button></h2><p className="mt-0.5 text-xs tabular-nums text-muted">{c.branch} · CGPA {c.cgpa_band}</p></div>{action(c)}</div>
                    <div className="flex flex-wrap gap-1.5">{c.skills.map((s) => <span key={s.skill} className="tag-skill">{s.skill}</span>)}</div>
                    <ul className="space-y-0.5 text-xs text-muted">{c.match_reasons.map((r) => <li key={r}>· {r}</li>)}</ul>
                  </li>
                ))}</ul>
              </>
            ) : <EmptyState title="No candidates match"><Button className="mt-2" onClick={() => setQuery({ skills: "", branches: "", cgpa: "0" })}>Clear filters</Button></EmptyState>}
          </Load>
        </div>
      </div>
      <Drawer open={!!open} onClose={() => setQuery({ candidate: "" })} title={open?.display_name ?? ""}>
        {open && <div className="space-y-6"><p className="text-muted">{open.branch}, CGPA {open.cgpa_band}</p>
          <section><h3 className="mb-3 font-semibold">Verified skills</h3><ul className="divide-y divide-line">{open.skills.map((s) => <li key={s.skill} className="py-2.5"><p className="font-medium">{s.skill}</p><p className="text-muted">{s.method}, {s.verified_month}</p></li>)}</ul></section>
          <section><h3 className="mb-2 font-semibold">Why this candidate</h3><ul className="list-disc pl-5">{open.match_reasons.map((r) => <li key={r}>{r}</li>)}</ul></section>
          {feedback}{action(open)}</div>}
      </Drawer>
    </>
  );
}
