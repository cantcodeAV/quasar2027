"use client";

import { CheckCircle2, Clock, Play, XCircle } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Extension } from "@uiw/react-codemirror";
import { LeaveGuard } from "@/components/leave-guard";
import { Button, Card, EmptyState, Field, FormError, Load, Notice, PageHeader, Skeleton } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { clock, formatDate } from "@/lib/format";
import { useAction, useApi, useCountdown, useDebounced, useQuery } from "@/lib/hooks";

const CodeEditor = dynamic(() => import("@/components/code-editor"), { ssr: false, loading: () => <div className="h-[22rem] animate-pulse rounded-lg bg-paper" /> });
type Challenge = Schemas["ChallengeOut"];
type Skill = Schemas["SkillOption"];
const names = { sql: "SQL", python: "Python", javascript: "JavaScript" };

export default function Verify() {
  const [query, setQuery] = useQuery({ skill: "" });
  const skills = useApi<Skill[]>("/skills");
  return (
    <Load state={skills}>
      {(all) => {
        const skill = all.find((s) => s.name === query.skill);
        if (skill) return <Workspace key={skill.name} skill={skill} />;
        return (
          <>
            <PageHeader title="Verify a skill" description="Choose the skill you want to prove." />
            {query.skill && <div className="mb-4"><Notice tone="warn">{query.skill} is not in your college&apos;s skill list.</Notice></div>}
            <div className="grid gap-6 lg:grid-cols-2">
              {[{ title: "Code challenge, about ten minutes", items: all.filter((s) => s.language) }, { title: "Mentor co-sign, send your work", items: all.filter((s) => !s.language) }].map((group) => (
                <Card key={group.title} title={group.title}><div className="flex flex-wrap gap-2">{group.items.map((s) => <button key={s.name} type="button" className="chip" onClick={() => setQuery({ skill: s.name }, true)}>{s.name}</button>)}</div></Card>
              ))}
            </div>
          </>
        );
      }}
    </Load>
  );
}

function Workspace({ skill }: { skill: Skill }) {
  const [challenge, setChallenge] = useState<Challenge>();
  if (!skill.language) return <ArtifactForm skill={skill} />;
  if (!challenge) return <Start skill={skill} language={skill.language} onStart={setChallenge} />;
  return <Sandbox key={challenge.id} initial={challenge} onRestart={() => setChallenge(undefined)} />;
}

function parseSamples(text: string): unknown[][] {
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  if (lines.length < 2 || lines.length > 5) throw new Error("Give two to five example calls, one on each line");
  return lines.map((line, i) => {
    try {
      const args: unknown = JSON.parse(line);
      if (Array.isArray(args)) return args;
    } catch { /* reported below */ }
    throw new Error(`Example ${i + 1} should be a list of arguments, such as [3, "abc"]`);
  });
}

function Start({ skill, language, onStart }: { skill: Skill; language: keyof typeof names; onStart: (c: Challenge) => void }) {
  const ownOnly = language === "javascript";
  const [own, setOwn] = useState(ownOnly);
  const [code, setCode] = useState("");
  const [samples, setSamples] = useState("");
  const { busy, error, run } = useAction();
  const start = () => run(async () => {
    const body = own ? { skill: skill.name, source_code: code, samples: parseSamples(samples) } : { skill: skill.name };
    onStart(await request<Challenge>("/verify/ast/start", { body }));
  });
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={`Verify ${skill.name}`} description="You will change working code to meet new rules, then explain one line of what you wrote." />
      <Card>
        <ol className="list-decimal space-y-2 pl-5">
          <li>Read the task and change the code. You have ten minutes, or five if you are renewing.</li>
          <li>Run it on the example as often as you like. You can submit five times against hidden tests.</li>
          <li>When every test passes, explain one line of your code. You have one minute.</li>
        </ol>
        {language !== "sql" && !ownOnly && <label className="mt-5 flex items-center gap-3"><input type="checkbox" checked={own} onChange={(e) => setOwn(e.target.checked)} className="size-4 accent-brand" /> Use a function I wrote instead of the built-in task</label>}
        {own && (
          <div className="mt-5">
            <p className="mb-1.5 font-medium">Your {names[language]} function</p>
            <CodeEditor value={code} onChange={setCode} language={language} label={`Your ${names[language]} function`} height="14rem" />
            <Field label="Example calls" hint={'Two to five lines. Each line is a list of arguments, such as [3, "abc"].'}>{(id) => <textarea id={id} rows={3} value={samples} onChange={(e) => setSamples(e.target.value)} className="field font-mono" />}</Field>
          </div>
        )}
        <FormError message={error} />
        <div className="mt-6 flex flex-wrap items-center gap-4"><Button primary busy={busy} onClick={start}>Start or resume</Button><span className="text-muted">The timer starts now and runs on the server.</span></div>
      </Card>
    </div>
  );
}

function Sandbox({ initial, onRestart }: { initial: Challenge; onRestart: () => void }) {
  const [c, setC] = useState(initial);
  const [code, setCode] = useState(initial.code);
  const [answer, setAnswer] = useState("");
  const [savedCode, setSavedCode] = useState(initial.code);
  const [saveFailed, setSaveFailed] = useState(false);
  const [signals, setSignals] = useState<{ extension: Extension; counts: { typed: number; pasted: number } }>();
  const { busy, error, run } = useAction();
  const running = c.status === "IN_PROGRESS";
  const defending = c.status === "DEFENDING";
  const left = useCountdown(defending ? c.defense?.deadline_at : running ? c.deadline_at : undefined, c.server_now);

  // The signal counter is not even downloaded without consent, and never for a minor.
  useEffect(() => {
    if (initial.tracking_allowed) void import("@/lib/typing-signals").then((m) => setSignals(m.createTypingSignals()));
  }, [initial.tracking_allowed]);

  const settled = useDebounced(code, 1000);
  useEffect(() => {
    if (!running || busy || settled === savedCode) return;
    const controller = new AbortController();
    request(`/verify/ast/${c.id}/code`, { method: "PUT", body: { code: settled }, signal: controller.signal })
      .then(() => { setSavedCode(settled); setSaveFailed(false); })
      .catch(() => { if (!controller.signal.aborted) setSaveFailed(true); });
    return () => controller.abort();
  }, [settled, running, busy, savedCode, c.id]);

  const send = useCallback((path: "run" | "submit" | "defend", body: object) => run(async () => {
    const next = await request<Challenge>(`/verify/ast/${path}`, { body: { challenge_id: c.id, ...body } });
    setC(next);
    if (path !== "defend") setSavedCode(next.code);
  }), [run, c.id]);

  // At zero, ask the server to close the step (and send the answer that is already typed).
  const closed = useRef("");
  useEffect(() => {
    if (left !== 0 || busy || closed.current === c.status) return;
    closed.current = c.status;
    if (running) {
      const timer = setTimeout(() => void send("run", { code }), 1000);
      return () => clearTimeout(timer);
    }
    if (defending) void send("defend", { answer });
  }, [left, busy, c.status, running, defending, send, code, answer]);

  if (!running && !defending) return <Outcome c={c} onRestart={onRestart} />;
  const step = defending ? 3 : 2;
  return (
    <>
      <LeaveGuard active>Your saved code will be here when you come back, but the timer keeps running.</LeaveGuard>
      <header className="mb-4 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold">{c.skill}{c.is_delta_check && " renewal"}</h1>
        <ol aria-label="Steps" className="flex gap-5">{["Task", "Code", "Defend"].map((name, i) => <li key={name} aria-current={i + 1 === step ? "step" : undefined} className={i + 1 === step ? "font-semibold text-ink" : "text-muted"}>{i + 1}. {name}</li>)}</ol>
        <p className={`flex items-center gap-2 rounded-lg border px-3 py-1.5 text-lg font-semibold tabular-nums ${left !== null && left <= 60 ? "border-warn/30 bg-warn-soft text-warn" : "border-line bg-card text-ink"}`}><Clock aria-hidden className="size-4" /><span className="sr-only">Time left</span><span data-testid="timer">{left === null ? "--:--" : clock(left)}</span></p>
      </header>
      <div className="grid gap-4 lg:grid-cols-[35fr_65fr]">
        <Card title="Task" className="self-start">
          <p className="whitespace-pre-line">{c.task}</p>
          <h3 className="mt-5 font-medium">Example input</h3>
          <pre tabIndex={0} className="mt-2 max-h-56 overflow-auto rounded-lg border border-line bg-canvas p-3 text-xs tabular-nums">{c.sample_input}</pre>
          <h3 className="mt-4 text-xs font-semibold text-ink">Expected result</h3>
          <pre tabIndex={0} className="mt-2 max-h-40 overflow-auto rounded-lg border border-line bg-canvas p-3 text-xs tabular-nums">{c.sample_expected}</pre>
          <p className="mt-4 text-muted">{c.tracking_allowed ? "Typed and pasted character counts are recorded, as you agreed. They never change your result." : "No typing signals are collected."}</p>
        </Card>
        <div className="min-w-0 space-y-4">
          {defending && c.defense ? (
            <Card title="Explain your code">
              <p>Line {c.defense.line}</p>
              <pre className="mt-2 overflow-x-auto rounded-lg bg-canvas p-3 font-mono">{c.defense.text}</pre>
              <Field label={c.defense.question} hint="At least 12 words. Refer to something on the line.">{(id) => <textarea id={id} autoFocus rows={4} maxLength={2000} value={answer} onChange={(e) => setAnswer(e.target.value)} className="field" />}</Field>
              {c.message && <div className="mt-3"><Notice tone="warn">{c.message}</Notice></div>}
              <FormError message={error} />
              <div className="mt-4 flex justify-end"><Button primary busy={busy} disabled={!answer.trim()} onClick={() => send("defend", { answer })}>Send answer</Button></div>
              <details className="mt-4"><summary className="text-muted">Your code</summary><pre className="mt-2 overflow-x-auto rounded-lg bg-canvas p-3 font-mono text-xs">{c.code}</pre></details>
            </Card>
          ) : (
            <>
              {initial.tracking_allowed && !signals ? <Skeleton rows={2} /> : <CodeEditor value={code} onChange={setCode} language={c.language} label={`${c.skill} code`} extra={signals?.extension} />}
              <Card title="Test results" aside={<span role="status" className={saveFailed ? "text-warn" : "text-muted"}>{saveFailed ? "Not saved. Your next change tries again" : code === savedCode ? "Saved" : "Saving"}</span>}>
                {c.tests?.length ? <ul className="space-y-2">{c.tests.map((t) => <li key={t.name} className="flex gap-2">{t.passed ? <CheckCircle2 aria-hidden className="size-4 shrink-0 text-pass" /> : <XCircle aria-hidden className="size-4 shrink-0 text-fail" />}<div className="min-w-0"><p>{t.name}: {t.passed ? "passed" : "failed"}</p>{t.detail && <p className="break-words text-xs tabular-nums text-muted">{t.detail}</p>}</div></li>)}</ul> : <p className="text-xs text-muted">Run your code on the example to see the result.</p>}
                {c.message && <p className="mt-3">{c.message}</p>}
                <FormError message={error} />
              </Card>
              <div className="flex flex-wrap items-center justify-end gap-3">
                <span className="mr-auto text-muted">{c.submissions_left} submissions left</span>
                <Button busy={busy} disabled={left === 0} onClick={() => send("run", { code })}><Play aria-hidden className="size-4" /> Run</Button>
                <Button primary disabled={busy || left === 0 || !code.trim()} onClick={() => send("submit", { code, telemetry: signals ? { ...signals.counts } : null })}>Submit</Button>
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}

function Outcome({ c, onRestart }: { c: Challenge; onRestart: () => void }) {
  const passed = c.status === "PASSED";
  return (
    <div className="card mx-auto mt-8 max-w-xl text-center" role="status">
      {passed ? <CheckCircle2 aria-hidden className="mx-auto size-8 text-pass" /> : <XCircle aria-hidden className="mx-auto size-8 text-fail" />}
      <h1 className="mt-3 text-2xl font-semibold">{passed ? `${c.skill} is verified` : c.status === "EXPIRED" ? "Time ran out" : "Not verified this time"}</h1>
      <p className="mt-2 text-muted">{passed ? `Your signed credential is ready${c.skill_result?.expires_at ? ` and valid to ${formatDate(c.skill_result.expires_at)}` : ""}.` : c.message ?? "You can start a new challenge now."}</p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        {passed ? <><Link href={`/student/skills?skill=${encodeURIComponent(c.skill)}`} className="btn-plain">View proof</Link><Link href="/student/drives" className="btn-primary">See your drives</Link></>
          : <><Link href="/student/skills" className="btn-plain">Back to skills</Link><Button primary onClick={onRestart}>Start again</Button></>}
      </div>
    </div>
  );
}

function ArtifactForm({ skill }: { skill: Skill }) {
  const [done, setDone] = useState<string>();
  const { busy, error, run } = useAction();
  if (done) return <EmptyState title={done}><p>You will get a notification when they decide.</p><Link href="/student/skills" className="btn-primary mt-4">Back to skills</Link></EmptyState>;
  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title={`Verify ${skill.name}`} description="A faculty mentor reviews your work and co-signs it." />
      <Card>
        <form onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          void run(async () => setDone((await request<Schemas["Message"]>("/verify/artifact", { body: { skill: skill.name, uri: form.get("uri"), note: form.get("note"), kind: form.get("kind") } })).message));
        }}>
          <Field label="Link to your work" hint="A page your mentor can open.">{(id) => <input id={id} name="uri" type="url" required placeholder="https://" className="field" />}</Field>
          <Field label="Kind of work">{(id) => <select id={id} name="kind" className="field"><option value="FACULTY_COSIGN">Project, design or lab work</option><option value="CODE_DIFF_WALKTHROUGH">Code change I can walk through</option></select>}</Field>
          <Field label="What you did">{(id) => <textarea id={id} name="note" required minLength={3} maxLength={1000} rows={4} className="field" />}</Field>
          <FormError message={error} />
          <Button primary busy={busy} type="submit" className="mt-6">Send to mentor</Button>
        </form>
      </Card>
    </div>
  );
}
