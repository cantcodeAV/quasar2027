"use client";

import { Clock } from "lucide-react";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";
import { LeaveGuard } from "@/components/leave-guard";
import { Button, Card, DataTable, Dialog, EmptyState, FormError, Load, Notice, PageHeader, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { clock, formatDate, mockRounds, words } from "@/lib/format";
import { useAction, useApi, useCountdown } from "@/lib/hooks";

const CodeEditor = dynamic(() => import("@/components/code-editor"), { ssr: false, loading: () => <div className="h-64 animate-pulse rounded-lg bg-paper" /> });
type Mock = Schemas["MockOut"];
type Result = Schemas["MockResult"];
type Answers = { aptitude: Record<string, number>; coding: Record<string, string>; interview: Record<string, string> };

const tierClass = (tier: string) =>
  tier === "SUPER_DREAM"
    ? "border-brand/30 bg-brand-soft text-brand"
    : tier === "DREAM"
      ? "border-info/25 bg-info-soft text-info"
      : "border-line bg-paper text-muted";

export default function MockDrive() {
  const books = useApi<Schemas["PlaybookOut"][]>("/playbooks");
  const history = useApi<Schemas["MockSummary"][]>("/mock-drives");
  const [mock, setMock] = useState<Mock>();
  const [result, setResult] = useState<Result>();
  const { busy, error, run } = useAction();
  const [starting, setStarting] = useState<string>();
  if (result) return <Results result={result} onClose={() => { setResult(undefined); history.reload(); }} />;
  if (mock) return <Exam mock={mock} onDone={(r) => { setMock(undefined); setResult(r); }} onExit={() => setMock(undefined)} />;
  return (
    <>
      <PageHeader
        eyebrow="Student · Practice simulator"
        title="Mock drive"
        description="One hour, like the real thing: 30 aptitude questions, 2 coding tasks, and 5 interview questions."
      />
      <FormError message={error} />
      <Load state={{ ...history, reload: () => { history.reload(); books.reload(); } }}>
        {(past) => (
          <div className="space-y-6">
            <Load state={books}>{(list) => list.length ? (
              <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {list.map((b) => (
                  <li key={b.id} className="card flex flex-col p-5">
                    <div className="flex items-start justify-between gap-2">
                      <h2 className="text-base font-semibold text-ink">{b.company_name}</h2>
                      <span className={`tag-tier shrink-0 ${tierClass(b.offer_tier)}`}>{words(b.offer_tier)}</span>
                    </div>
                    <p className="mt-1 text-xs tabular-nums text-muted">{b.role_title} · {b.ctc_lpa} LPA · 60 min</p>
                    {b.recurring_topics_json.length > 0 && (
                      <div className="my-4">
                        <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-subtle">Often asked</p>
                        <div className="flex flex-wrap gap-1.5">
                          {b.recurring_topics_json.map((topic) => <span key={topic} className="tag-skill">{topic}</span>)}
                        </div>
                      </div>
                    )}
                    <Button
                      primary
                      busy={busy && starting === b.id}
                      disabled={busy}
                      className="mt-auto self-start"
                      onClick={() => {
                        setStarting(b.id);
                        void run(async () => setMock(await request<Mock>("/mock-drives/start", { body: { playbook_id: b.id } })));
                      }}
                    >
                      Start or resume
                    </Button>
                  </li>
                ))}
              </ul>
            ) : <EmptyState title="No mock drives are set up yet" />}</Load>

            <Card title="Past mock drives">
              {past.length ? (
                <DataTable caption="Past mock drives" rows={past} columns={[
                  { head: "Role", cell: (m) => <span className="font-semibold">{m.role_title}</span> },
                  { head: "Date", cell: (m) => <span className="whitespace-nowrap text-xs tabular-nums text-muted">{m.completed_at ? formatDate(m.completed_at) : ""}</span> },
                  { head: "Aptitude", right: true, cell: (m) => m.aptitude_score != null ? `${m.aptitude_score} / 30` : <span className="text-xs text-subtle">Not graded</span> },
                  { head: "Machine test", right: true, cell: (m) => m.machine_test_score != null ? `${m.machine_test_score} / 20` : <span className="text-xs text-subtle">Not graded</span> },
                  { head: "Interview", right: true, cell: (m) => m.ai_interview_score != null ? `${m.ai_interview_score} / 50` : <span className="text-xs text-subtle">Not graded</span> },
                  {
                    head: "Weak topics",
                    cell: (m) => m.weak_topics.length ? (
                      <div className="flex flex-wrap gap-1">{m.weak_topics.map((t) => <span key={t} className="tag-tier border-warn/25 bg-warn-soft text-warn">{t}</span>)}</div>
                    ) : <span className="text-xs text-subtle">None</span>,
                  },
                ]} />
              ) : <p className="text-xs text-muted">Your results will be listed here after you complete a mock drive.</p>}
            </Card>
          </div>
        )}
      </Load>
    </>
  );
}

function Exam({ mock, onDone, onExit }: { mock: Mock; onDone: (r: Result) => void; onExit: () => void }) {
  const key = `veriplace-mock-${mock.id}`;
  const [answers, setAnswers] = useState<Answers>(() => {
    try { const saved = sessionStorage.getItem(key); if (saved) return JSON.parse(saved) as Answers; } catch { /* start blank */ }
    return { aptitude: {}, coding: {}, interview: {} };
  });
  const [round, setRound] = useState<keyof Answers>("aptitude");
  const [confirming, setConfirming] = useState(false);
  const { busy, error, run } = useAction();
  const left = useCountdown(mock.deadline_at, mock.server_now);
  useEffect(() => { try { sessionStorage.setItem(key, JSON.stringify(answers)); } catch { /* storage is optional */ } }, [key, answers]);
  const answer = <R extends keyof Answers>(kind: R, id: string, value: Answers[R][string]) => setAnswers((a) => ({ ...a, [kind]: { ...a[kind], [id]: value } }));
  const submit = useCallback(() => run(async () => {
    const result = await request<Result>(`/mock-drives/${mock.id}/submit`, { body: answers });
    try { sessionStorage.removeItem(key); } catch { /* storage is optional */ }
    onDone(result);
  }), [run, mock.id, answers, key, onDone]);
  const sent = useRef(false);
  useEffect(() => { if (left === 0 && !busy && !sent.current) { sent.current = true; void submit(); } }, [left, busy, submit]);
  const done = (kind: keyof Answers) => mock[kind].filter((q) => { const v = answers[kind][q.id]; return typeof v === "number" || !!v?.trim(); }).length;
  const total = mock.aptitude.length + mock.coding.length + mock.interview.length;
  const answered = done("aptitude") + done("coding") + done("interview");
  const label = (name: string, kind: keyof Answers) => `${name} (${done(kind)} of ${mock[kind].length})`;
  return (
    <>
      <LeaveGuard active={!busy}>Your answers stay in this browser tab, but the timer keeps running.</LeaveGuard>
      <div className="sticky top-14 z-10 -mx-4 mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-line bg-canvas/95 px-4 py-3 backdrop-blur-sm md:-mx-6 md:px-6">
        <div><h1 className="text-base font-semibold">{mock.company_name}</h1><p className="text-xs text-muted">{mock.role_title}</p></div>
        <p className={`flex items-center gap-2 rounded-lg border px-3 py-1.5 text-lg font-semibold tabular-nums ${left !== null && left <= 300 ? "border-warn/30 bg-warn-soft text-warn" : "border-line bg-card text-ink"}`}>
          <Clock aria-hidden className="size-4" /><span className="sr-only">Time left</span>{left === null ? "--:--" : clock(left)}
        </p>
        <Button primary busy={busy} onClick={() => setConfirming(true)}>Submit mock drive</Button>
      </div>
      {error && <div className="mb-4"><FormError message={error} />{left === 0 && <Button className="mt-3" onClick={onExit}>Back to mock drives</Button>}</div>}
      <Tabs label="Round" value={round} options={[["aptitude", label("Aptitude", "aptitude")], ["coding", label("Coding", "coding")], ["interview", label("Interview", "interview")]]} onChange={(v) => { setRound(v as keyof Answers); window.scrollTo({ top: 0 }); }} />
      <ol className="space-y-4">
        {mock[round].map((q, i) => (
          <li key={q.id} className="card p-5">
            {round === "aptitude" ? (
              <fieldset><legend className="mb-3 font-medium text-ink">{i + 1}. {q.prompt}</legend>
                <div className="grid gap-2 sm:grid-cols-2">{q.options.map((option, n) => (
                  <label key={n} className="flex min-h-10 cursor-pointer items-center gap-3 rounded-lg border border-edge bg-card px-3 py-2 transition-colors hover:bg-canvas has-[:checked]:border-brand has-[:checked]:bg-brand-soft/60">
                    <input type="radio" name={q.id} checked={answers.aptitude[q.id] === n} onChange={() => answer("aptitude", q.id, n)} className="accent-[#B85D0E]" />{option}
                  </label>
                ))}</div></fieldset>
            ) : round === "coding" ? (
              <><h2 className="mb-3 whitespace-pre-line font-medium text-ink">{i + 1}. {q.prompt}</h2><CodeEditor value={answers.coding[q.id] ?? q.starter ?? ""} onChange={(v) => answer("coding", q.id, v)} language="python" label={`Answer to coding task ${i + 1}`} height="16rem" /></>
            ) : (
              <><label htmlFor={q.id} className="mb-3 block font-medium text-ink">{i + 1}. {q.prompt}</label><textarea id={q.id} rows={4} maxLength={5000} value={answers.interview[q.id] ?? ""} onChange={(e) => answer("interview", q.id, e.target.value)} className="field" /></>
            )}
          </li>
        ))}
      </ol>
      <Dialog open={confirming} onClose={() => setConfirming(false)} title="Submit your mock drive?">
        <p className="text-sm text-muted">You answered {answered} of {total} questions. You cannot change answers after this.</p>
        <div className="mt-6 flex justify-end gap-3"><Button onClick={() => setConfirming(false)}>Keep working</Button><Button primary onClick={() => { setConfirming(false); void submit(); }}>Submit mock drive</Button></div>
      </Dialog>
    </>
  );
}

function Results({ result: r, onClose }: { result: Result; onClose: () => void }) {
  return (
    <>
      <PageHeader title="Your result" description={r.role_title} action={<Button primary onClick={onClose}>Back to mock drives</Button>} />
      {r.message && <div className="mb-4"><Notice tone="warn">{r.message}</Notice></div>}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Scores" className="lg:col-span-2"><dl className="grid grid-cols-3 gap-4">{mockRounds(r).map(([k, v]) => <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="text-xl font-semibold tabular-nums sm:text-2xl">{v}</dd></div>)}</dl></Card>
        <Card title="Aptitude by topic"><ul className="space-y-2 text-sm">{r.topics.map((t) => <li key={t.topic} className="flex justify-between gap-3"><span>{t.topic}</span><span className="tabular-nums text-muted">{t.correct} of {t.total}</span></li>)}</ul></Card>
        <Card title="Coding">{r.coding.length ? <ul className="space-y-2 text-sm">{r.coding.map((q) => <li key={q.question_id} className="flex justify-between gap-3"><span>{q.topic}</span><span className="tabular-nums text-muted">{q.passed} of {q.total} tests</span></li>)}</ul> : <p className="text-xs text-muted">Not graded.</p>}</Card>
        <Card title="Interview"><ul className="space-y-3 text-sm">{r.interview.map((q) => <li key={q.question_id}><div className="flex justify-between gap-3"><span>{q.topic}</span><span className="tabular-nums text-muted">{q.marks} of 10</span></div>{q.missed.length > 0 && <p className="text-xs text-muted">Not covered: {q.missed.join(", ")}</p>}</li>)}</ul></Card>
        <Card title="What to do next">{r.learning_path.length ? <ul className="space-y-4 text-sm">{r.learning_path.map((p) => <li key={p.topic}><p className="font-semibold">{p.topic}</p><ol className="mt-1 list-decimal space-y-1 pl-5 text-xs">{p.steps.map((s) => <li key={s.step}>{s.step}. <span className="text-muted">{s.detail}</span></li>)}</ol></li>)}</ul> : <p className="text-xs text-muted">No weak topics this time.</p>}</Card>
      </div>
    </>
  );
}
