"use client";

import Link from "next/link";
import { DownloadButton } from "@/components/download";
import { ReadinessFactors, SkillList } from "@/components/profile-parts";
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
          <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-2xl font-semibold">{p.name}</h1>
              <p className="mt-1 flex flex-wrap gap-x-4 text-muted">
                <span>{p.branch}</span><span>CGPA {p.cgpa.toFixed(2)}</span>
                <span>{p.offer_count ? `${words(p.current_offer_tier)} offer at ${p.current_ctc_lpa} LPA` : "No offer yet"}</span>
              </p>
            </div>
            {p.onboarded && <DownloadButton path="/students/me/resume.pdf" filename="resume.pdf">Resume PDF</DownloadButton>}
          </header>
          {p.onboarded ? (
            <div className="space-y-6">
              <Load state={recourse} rows={1}>{(r) => <NextAction recourse={r} />}</Load>
              <div className="grid gap-6 lg:grid-cols-2">
                <Card title="Readiness">{p.readiness ? <ReadinessFactors data={p.readiness} /> : <p className="text-muted">Not enough information yet.</p>}</Card>
                <Card title="Upcoming drives" aside={<Link href="/student/drives" className="link">All drives</Link>}>
                  <Load state={recourse} rows={2}>{(r) => r.drives.length ? (
                    <ul className="divide-y divide-line">{r.drives.slice(0, 5).map((d) => (
                      <li key={d.drive_id} className="flex flex-wrap justify-between gap-2 py-3 first:pt-0">
                        <div><p className="font-medium">{d.company_name}</p><p className="text-muted">{d.role_title}, {d.ctc_lpa} LPA, {formatDate(d.drive_date)}</p></div>
                        <StatusPill status={d.eligible ? "ELIGIBLE" : "NOT_ELIGIBLE"} label={d.eligible ? "Eligible" : "Not yet eligible"} />
                      </li>
                    ))}</ul>
                  ) : <p className="text-muted">No drives are open right now.</p>}</Load>
                </Card>
                <Card title="Skills" aside={<Link href="/student/skills" className="link">All skills</Link>}><SkillList skills={p.skills.slice(0, 5)} /></Card>
                <Card title="Latest mock drive" aside={<Link href="/student/mock-drive" className="link">Mock drives</Link>}>
                  {p.latest_mock ? <MockScores mock={p.latest_mock} /> : <p className="text-muted">You have not taken one yet. It is one hour: aptitude, coding and interview.</p>}
                </Card>
              </div>
            </div>
          ) : (
            <EmptyState title="A parent or guardian needs to give consent first">
              <p>You are under 18. Until your placement office has checked their consent, skill checks, mock drives and recruiter discovery stay locked.</p>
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
    <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-brand/40 bg-card p-6">
      <div>
        <h2 className="text-lg font-semibold">Verify {best.skill}</h2>
        <p className="text-muted">{opens ? `This opens ${best.unlocks} drive${best.unlocks > 1 ? "s" : ""} to you: ${best.drives.join(", ")}.` : `${best.needed_by} drive${best.needed_by > 1 ? "s ask" : " asks"} for it, along with other requirements.`}</p>
      </div>
      <Link href={best.link} className="btn-primary">Verify {best.skill}</Link>
    </section>
  );
}

function MockScores({ mock }: { mock: Schemas["MockSummary"] }) {
  
  return (
    <>
      <p className="text-muted">{mock.role_title}{mock.completed_at && `, ${formatDate(mock.completed_at)}`}</p>
      <dl className="mt-3 grid grid-cols-3 gap-3">{mockRounds(mock).map(([label, score]) => <div key={label}><dt className="text-muted">{label}</dt><dd className="font-semibold">{score}</dd></div>)}</dl>
      {mock.weak_topics.length > 0 && <p className="mt-3">Work on: {mock.weak_topics.join(", ")}</p>}
    </>
  );
}
