"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { NotFoundCard } from "@/components/boundary";
import { Button, Card, ErrorState, Load, NoteDialog, Notice, Skeleton, Spinner, StatusPill } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, percent, words } from "@/lib/format";
import { useAction, useApi, useDebounced } from "@/lib/hooks";
import { BRANCHES, TIERS, toForm, toRule, type RuleForm } from "@/lib/rule";

export default function DrivePage() {
  const { id } = useParams<{ id: string }>();
  const state = useApi<Schemas["DriveDetail"]>(`/drives/${id}`);
  const skills = useApi<Schemas["SkillOption"][]>("/skills");
  if (state.error && [404, 422].includes(state.error.status)) return <NotFoundCard home="/tpo/drives" />;
  return <Load state={state}>{(drive) => <Simulator key={drive.id} drive={drive} skills={(skills.data ?? []).map((s) => s.name)} reload={state.reload} />}</Load>;
}

function Simulator({ drive, skills, reload }: { drive: Schemas["DriveDetail"]; skills: string[]; reload: () => void }) {
  const saved = drive.draft_rule ?? drive.active_rule;
  const [form, setForm] = useState<RuleForm>(() => toForm(saved?.json_logic_rule, saved?.offer_policy_json));
  const [confirming, setConfirming] = useState(false);
  const [published, setPublished] = useState<Schemas["PublishOut"]>();
  const [draftSaved, setDraftSaved] = useState(false);
  const draft = useAction();
  const publish = useAction();

  const body = useMemo(() => ({
    drive_id: drive.id,
    json_logic_rule: toRule(form),
    offer_policy: { max_total_offers: form.maxOffers, allow_upgrade_from_tiers: form.upgradeFrom, min_ctc_upgrade_multiplier: form.multiplier },
  }), [drive.id, form]);
  const settled = useDebounced(body);
  const sim = useApi<Schemas["SimulationOut"]>("/eligibility/simulate", settled);
  const stale = sim.loading || settled !== body; // the numbers on screen belong to an older rule
  const over = drive.status === "COMPLETED" || drive.drive_date < new Date().toISOString().slice(0, 10);
  const set = (change: Partial<RuleForm>) => { setForm({ ...form, ...change }); setDraftSaved(false); setPublished(undefined); };
  const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

  useEffect(() => { document.title = `${drive.company_name} | VeriPlace`; }, [drive.company_name]);
  const result = sim.data;
  return (
    <>
      <header className="mb-6">
        <h1 className="text-2xl font-semibold">{drive.company_name}</h1>
        <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-muted">
          <span>{drive.role_title}</span><span>{words(drive.offer_tier)}</span><span>{drive.ctc_lpa} LPA</span><span>{formatDate(drive.drive_date)}</span><StatusPill status={drive.status} />
        </p>
      </header>
      {published && (
        <div className="mb-6"><Notice tone="pass">
          Published {published.version.version_tag}. {published.notified} students were notified.
          <span className="mt-1 block break-all font-mono text-xs text-muted">{published.audit_hash}</span>
          <Link href="/tpo/audit" className="link">See it in the audit trail</Link>
        </Notice></div>
      )}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card title="Rules" className="self-start lg:col-span-4">
          <label className="block">
            <span className="flex justify-between font-medium"><span>Minimum CGPA</span><output className="tabular-nums text-brand">{form.cgpa.toFixed(1)}</output></span>
            <input type="range" min={0} max={10} step={0.1} value={form.cgpa} onChange={(e) => set({ cgpa: Number(e.target.value) })} className="mt-2 w-full accent-brand" />
          </label>
          <label className="mt-5 block font-medium">Most active backlogs allowed
            <select value={form.backlogs ?? "any"} onChange={(e) => set({ backlogs: e.target.value === "any" ? null : Number(e.target.value) })} className="field mt-2 font-normal">
              {[0, 1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}<option value="any">No limit</option>
            </select>
          </label>
          <Choices legend="Required verified skills" items={skills} chosen={form.skills} onToggle={(s) => set({ skills: toggle(form.skills, s) })} />
          <Choices legend="Branches" hint="None selected means every branch." items={BRANCHES} chosen={form.branches} onToggle={(b) => set({ branches: toggle(form.branches, b) })} />
          <fieldset className="mt-6 border-t border-line pt-5">
            <legend className="float-left mb-3 w-full font-semibold">Offer policy</legend>
            <Choices legend="Who may apply, by the offer they hold" items={[...TIERS]} chosen={form.upgradeFrom} label={(t) => (t === "NONE" ? "No offer" : words(t))} onToggle={(t) => set({ upgradeFrom: toggle(form.upgradeFrom, t) })} />
            <div className="mt-4 grid grid-cols-2 gap-4">
              <label className="font-medium">Most offers<input type="number" min={1} max={10} value={form.maxOffers} onChange={(e) => set({ maxOffers: Math.min(10, Math.max(1, Math.round(Number(e.target.value)) || 1)) })} className="field mt-2 font-normal" /></label>
              <label className="font-medium">Pay rise needed<select value={form.multiplier} onChange={(e) => set({ multiplier: Number(e.target.value) })} className="field mt-2 font-normal">{[...new Set([1, 1.25, 1.5, 2, form.multiplier])].map((n) => <option key={n} value={n}>{n} times</option>)}</select></label>
            </div>
          </fieldset>
          {form.extra.length > 0 && <p className="mt-4 text-muted">This rule also has {form.extra.length} clause(s) that this form keeps but cannot edit.</p>}
          <details className="mt-5"><summary className="text-muted">Rule as JSON-Logic</summary><pre className="mt-2 overflow-x-auto rounded-lg bg-canvas p-3 font-mono text-xs">{JSON.stringify(body.json_logic_rule, null, 2)}</pre></details>
        </Card>
        <div className="min-w-0 space-y-6 lg:col-span-8" aria-busy={stale}>
          {sim.error ? <ErrorState message={sim.error.message} retry={sim.reload} /> : !result ? <Skeleton rows={3} /> : <Result result={result} stale={stale} />}
        </div>
      </div>
      <div className="sticky bottom-0 z-10 -mx-4 mt-6 flex flex-wrap items-center justify-end gap-3 border-t border-line bg-canvas/95 px-4 py-3 backdrop-blur-sm md:-mx-6 md:px-6">
        <div className="mr-auto text-xs" aria-live="polite">{draft.error ? <span className="font-medium text-fail">{draft.error}</span> : draftSaved ? <span className="font-medium text-pass">Draft saved. Nothing is live yet.</span> : over ? <span className="text-muted">This drive is over, so its rule is locked.</span> : stale ? <span className="flex items-center gap-2 text-muted"><Spinner label="Updating" /> Updating</span> : null}</div>
        <Button busy={draft.busy} disabled={over} onClick={() => draft.run(async () => { await request("/eligibility/draft", { body }); setDraftSaved(true); })}>Save draft</Button>
        <Button primary disabled={over || stale || !result || !!sim.error} onClick={() => { publish.clear(); setConfirming(true); }}>Publish rule</Button>
      </div>
      {result && (
        <NoteDialog open={confirming} onClose={() => setConfirming(false)} title="Publish this rule?" confirm="Publish rule" busy={publish.busy} error={publish.error}
          required={!result.four_fifths_pass} label="Why publish without a fairness pass?"
          onConfirm={(note) => publish.run(async () => {
            const out = await request<Schemas["PublishOut"]>("/eligibility/publish", { body: { ...body, reason: note || null } });
            setConfirming(false); setPublished(out); reload(); window.scrollTo({ top: 0 });
          })}>
          <p>{result.qualified_count} students qualify and {result.excluded_count} do not.</p>
          <p className="my-3 flex flex-wrap gap-2">Fairness ratio {result.four_fifths_ratio?.toFixed(2) ?? "undefined"} <StatusPill status={result.fairness.status} /></p>
          <p className="mb-4 text-muted">Students who qualify are notified, and the rule is recorded in the audit trail.</p>
        </NoteDialog>
      )}
    </>
  );
}

function Choices<T extends string>({ legend, hint, items, chosen, onToggle, label = (x) => x }: { legend: string; hint?: string; items: T[]; chosen: T[]; onToggle: (item: T) => void; label?: (item: T) => string }) {
  return (
    <fieldset className="mt-5 clear-both">
      <legend className="mb-2 font-medium">{legend}</legend>
      <div className="flex flex-wrap gap-2">{items.map((item) => <button key={item} type="button" aria-pressed={chosen.includes(item)} onClick={() => onToggle(item)} className="chip">{label(item)}</button>)}</div>
      {hint && <p className="mt-2 text-muted">{hint}</p>}
    </fieldset>
  );
}

function Result({ result, stale }: { result: Schemas["SimulationOut"]; stale: boolean }) {
  const { fairness } = result;
  return (
    <div className={`space-y-6 transition-opacity ${stale ? "opacity-60" : ""}`}>
      <Card>
        <dl className="grid gap-6 sm:grid-cols-3">
          <div><dt className="text-xs font-medium text-muted">Qualified</dt><dd className="mt-1 text-3xl font-semibold tabular-nums text-pass" data-testid="qualified">{result.qualified_count}</dd><dd className="text-xs text-muted">of {result.total}</dd></div>
          <div><dt className="text-xs font-medium text-muted">Excluded</dt><dd className="mt-1 text-3xl font-semibold tabular-nums text-ink">{result.excluded_count}</dd><dd className="text-xs text-muted">{result.blocked_by_offer_policy} by offer policy</dd></div>
          <div><dt className="text-xs font-medium text-muted">Fairness ratio</dt><dd className={`mt-1 text-3xl font-semibold tabular-nums ${fairness.status === "FAIL" ? "text-fail" : fairness.status === "PASS" ? "text-pass" : "text-ink"}`} data-testid="ratio">{fairness.min_impact_ratio?.toFixed(2) ?? "Undefined"}</dd><dd className="mt-1" data-testid="fairness"><StatusPill status={fairness.status} /></dd></div>
        </dl>
        {fairness.status === "FAIL" && <p className="mt-4 border-t border-line pt-4">At least one group qualifies at less than 80% of the rate of the best-placed group. Lower a cutoff, or give a written reason when you publish.</p>}
      </Card>
      <Card title="Selection rate by group">
        <div className="grid gap-6 md:grid-cols-3">
          {Object.entries(fairness.axes).map(([axis, data]) => (
            <div key={axis}>
              <div className="mb-3 flex flex-wrap justify-between gap-1"><h3 className="font-medium">{words(axis.toUpperCase())}</h3><StatusPill status={data.status} label={data.ratio === null ? undefined : `${words(data.status)} ${data.ratio.toFixed(2)}`} /></div>
              <ul className="space-y-2.5">
                {data.groups.map((g) => (
                  <li key={g.group}>
                    <div className="flex justify-between"><span>{g.group}</span><span className="tabular-nums text-muted">{percent(g.rate)} ({g.qualified} of {g.total})</span></div>
                    <div aria-hidden className="mt-1 h-2 overflow-hidden rounded-full bg-paper"><div className={`h-full rounded-full ${data.status === "FAIL" ? "bg-fail" : "bg-pass"}`} style={{ width: percent(g.rate) }} /></div>
                    {!g.counted && <p className="text-xs text-warn">Fewer than 5 students, so not counted</p>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </Card>
      <Card title="Who is excluded and why">
        {result.exclusion_reasons.length ? (
          <>
            <ul className="space-y-2">{result.exclusion_reasons.slice(0, 8).map((r) => <li key={r.reason} className="flex justify-between gap-4"><span>{r.reason.replace("BLOCKED_BY_OFFER_POLICY: ", "Offer policy: ")}</span><span className="shrink-0 tabular-nums text-muted">{r.count} student{r.count !== 1 && "s"}</span></li>)}</ul>
            <details className="mt-4"><summary className="text-xs font-medium text-info hover:text-brand">Show the first {result.excluded_sample.length} students</summary>
              <ul className="mt-3 max-h-72 divide-y divide-line overflow-y-auto">{result.excluded_sample.map((s) => <li key={s.student_id} className="py-2"><span className="font-medium">{s.name}</span> <span className="text-muted">({s.branch})</span><p className="text-muted">{s.reasons.join("; ")}</p></li>)}</ul>
            </details>
          </>
        ) : <p className="text-muted">Nobody is excluded.</p>}
      </Card>
    </div>
  );
}
