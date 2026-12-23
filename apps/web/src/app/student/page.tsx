"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { DownloadButton } from "@/components/download";
import { ReadinessFactors } from "@/components/profile-parts";
import { Card, EmptyState, Load, StatusPill } from "@/components/ui";
import type { Schemas } from "@/lib/api";
import { formatDate, mockRounds, words } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export default function StudentHome() {
  const profile = useApi<Schemas["ProfileOut"]>("/students/me/profile");
  const recourse = useApi<Schemas["RecourseOut"]>(profile.data?.onboarded ? "/students/me/recourse" : null);
  return (
    <Load state={profile}>
      {(p) => (
        <>
          <header className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
            <div>
              <p className="mb-1 flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-brand">
                <span aria-hidden className="size-1.5 rounded-full bg-brand" />
                Student · Profile
              </p>
              <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-[28px]">{p.name}</h1>
              <p className="mt-1 flex flex-wrap items-center gap-x-2 text-xs tabular-nums text-muted">
                <span className="tag-muted">{p.branch}</span>
                <span>CGPA {p.cgpa.toFixed(2)}</span>
                <span aria-hidden>·</span>
                <span>{p.offer_count ? `${words(p.current_offer_tier)} offer at ${p.current_ctc_lpa} LPA` : "No offer yet"}</span>
              </p>
            </div>
            {p.onboarded && <DownloadButton path="/students/me/resume.pdf" filename="resume.pdf">Resume PDF</DownloadButton>}
          </header>

          {p.onboarded ? (
            <div className="space-y-6">
              <Load state={recourse} rows={1}>{(r) => <NextAction recourse={r} />}</Load>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card title="Placement readiness">
                  {p.readiness ? <ReadinessFactors data={p.readiness} /> : <p className="text-xs text-muted">Not enough information yet.</p>}
                </Card>

                <Card title="Upcoming drives" aside={<Link href="/student/drives" className="link text-xs">All drives</Link>}>
                  <Load state={recourse} rows={2}>{(r) => r.drives.length ? (
                    <ul className="divide-y divide-line/80">
                      {r.drives.slice(0, 5).map((d) => {
                        const missing = d.steps.filter((s) => s.skill).map((s) => s.skill!);
                        return (
                          <li key={d.drive_id} className="flex flex-wrap items-start justify-between gap-3 py-3 first:pt-0 last:pb-0">
                            <div className="min-w-0">
                              <p className="text-sm font-semibold text-ink">{d.company_name}</p>
                              <p className="text-xs tabular-nums text-muted">{d.role_title} · {d.ctc_lpa} LPA · {formatDate(d.drive_date)}</p>
                              {!d.eligible && missing.length > 0 && (
                                <p className="mt-1 text-xs font-medium text-brand">Needs: {missing.join(", ")}</p>
                              )}
                            </div>
                            <StatusPill
                              status={d.eligible ? "ELIGIBLE" : "NOT_ELIGIBLE"}
                              label={d.eligible ? "Eligible" : missing.length === 1 ? `Needs ${missing[0]}` : "Not yet eligible"}
                            />
                          </li>
                        );
                      })}
                    </ul>
                  ) : <p className="text-xs text-muted">No drives are open right now.</p>}</Load>
                </Card>

                <Card title="Skills ledger" aside={<Link href="/student/skills" className="link text-xs">All skills</Link>}>
                  {p.skills.length ? (
                    <ul className="divide-y divide-line/80">
                      {p.skills.slice(0, 5).map((s) => (
                        <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 first:pt-0 last:pb-0">
                          <div>
                            <p className="text-sm font-medium text-ink">{s.name}</p>
                            <p className="text-xs text-muted">
                              {s.evidence_type ? words(s.evidence_type) : "No evidence yet"}
                              {s.state === "VERIFIED" && s.days_to_expiry !== null && ` · ${s.days_to_expiry}d left`}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusPill status={s.state} />
                            {s.state !== "VERIFIED" && (
                              <Link href={`/student/verify?skill=${encodeURIComponent(s.name)}`} className="text-xs font-semibold text-brand hover:underline">
                                Verify
                              </Link>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : <p className="text-xs text-muted">No skills added yet.</p>}
                </Card>

                <Card title="Latest mock drive" aside={<Link href="/student/mock-drive" className="link text-xs">Mock drives</Link>}>
                  {p.latest_mock ? <MockScores mock={p.latest_mock} /> : (
                    <EmptyState title="No mock drive yet">
                      <p>One hour: 30 aptitude questions, 2 coding tasks, and 5 interview questions.</p>
                      <Link href="/student/mock-drive" className="btn-plain mt-3">Browse mock drives</Link>
                    </EmptyState>
                  )}
                </Card>
              </div>
            </div>
          ) : (
            <EmptyState title="A parent or guardian needs to give consent first" art="shield">
              <p>You are under 18. Until your placement office has checked their consent, skill checks, mock drives, and recruiter discovery stay locked.</p>
              <Link href="/student/privacy" className="btn-primary mt-4">See your privacy settings</Link>
            </EmptyState>
          )}
        </>
      )}
    </Load>
  );
}

function NextAction({ recourse }: { recourse: Schemas["RecourseOut"] }) {
  const best = recourse.skill_unlocks[0];
  if (!best) return null;
  const opens = best.unlocks > 0;
  return (
    <section className="card paper-dots flex flex-wrap items-center justify-between gap-4 border-l-4 border-l-brand p-5">
      <div className="flex items-start gap-3">
        <span aria-hidden className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full border border-brand/40 bg-brand-soft text-brand">
          <ArrowRight className="size-4" />
        </span>
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-brand">Next best action</p>
          <h2 className="mt-0.5 text-base font-semibold text-ink">Verify {best.skill}</h2>
          <p className="mt-0.5 text-xs text-muted">
            {opens
              ? `Opens ${best.unlocks} drive${best.unlocks > 1 ? "s" : ""} to you: ${best.drives.join(", ")}.`
              : `${best.needed_by} drive${best.needed_by > 1 ? "s ask" : " asks"} for it, along with other requirements.`}
          </p>
        </div>
      </div>
      <Link href={best.link} className="btn-primary">Verify {best.skill}</Link>
    </section>
  );
}

function MockScores({ mock }: { mock: Schemas["MockSummary"] }) {
  const bars: [string, number | null, number][] = [
    ["Aptitude", mock.aptitude_score, 30],
    ["Machine test", mock.machine_test_score, 20],
    ["Interview", mock.ai_interview_score, 50],
  ];
  const labels = mockRounds(mock);

  return (
    <div className="space-y-4">
      <p className="text-xs text-muted">
        <span className="font-medium text-ink">{mock.role_title}</span>
        {mock.completed_at && ` · ${formatDate(mock.completed_at)}`}
      </p>
      <ul className="space-y-3">
        {bars.map(([name, val, max], i) => {
          const pct = val != null ? Math.min(100, (val / max) * 100) : 0;
          return (
            <li key={name}>
              <div className="flex justify-between text-xs">
                <span className="font-medium text-ink">{labels[i]?.[0] ?? name}</span>
                <span className="tabular-nums text-muted">{labels[i]?.[1] ?? "Not graded"}</span>
              </div>
              <div aria-hidden className="mt-1.5 h-2 overflow-hidden rounded-full bg-paper">
                {val != null && <div className={`h-full rounded-full ${pct >= 70 ? "bg-pass" : "bg-brand"}`} style={{ width: `${pct}%` }} />}
              </div>
            </li>
          );
        })}
      </ul>
      {mock.weak_topics.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3 text-xs">
          <span className="text-muted">Focus next:</span>
          {mock.weak_topics.map((t) => (
            <span key={t} className="tag-tier border-warn/25 bg-warn-soft text-warn">{t}</span>
          ))}
        </div>
      )}
    </div>
  );
}
