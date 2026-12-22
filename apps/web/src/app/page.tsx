import { CheckCircle2, Circle, FileCheck2, Scale, UserCheck } from "lucide-react";
import Link from "next/link";
import { Logo } from "@/components/app-shell";

const record = [
  { icon: Circle, tone: "text-muted", state: "Claimed", text: "The student says they know SQL." },
  { icon: FileCheck2, tone: "text-info", state: "Proved", text: "They changed a query to meet new rules, and four hidden tests passed." },
  { icon: CheckCircle2, tone: "text-pass", state: "Verified", text: "They explained their own line of code. The skill stays valid for 540 days." },
  { icon: UserCheck, tone: "text-brand", state: "Matched", text: "A drive that needs verified SQL is now open to them." },
];
const pillars = [
  { icon: FileCheck2, title: "Verified skills", text: "A skill is marked verified only when evidence for that student and that skill is on record." },
  { icon: Scale, title: "Fair rules", text: "Officers see who a rule leaves out, by gender, category and branch, before they publish it." },
  { icon: UserCheck, title: "Human approval", text: "Agents can suggest. Only a placement officer can change a student's record or a drive." },
];

export default function Landing() {
  return (
    <div className="mx-auto max-w-[1180px] px-6">
      <header className="flex h-20 items-center justify-between"><Logo /><Link href="/login" className="btn-plain">Sign in</Link></header>
      <main>
        <section className="grid items-center gap-12 py-12 lg:grid-cols-[1.1fr_1fr] lg:py-20">
          <div>
            <h1 className="max-w-[14ch] text-5xl font-semibold leading-[1.05] tracking-tight md:text-6xl">Placements backed by proof</h1>
            <p className="mt-6 max-w-[52ch] text-lg text-muted">Students prove what they can do. Officers publish rules they can defend. Recruiters search skills, not names.</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/login" className="btn-primary px-6">Try the demo</Link>
              <a href="#how" className="btn-plain px-6">How it works</a>
            </div>
          </div>
          <div id="how" className="card scroll-mt-6 lg:p-8">
            <h2 className="text-lg font-semibold">How one skill is verified</h2>
            <p className="text-muted">Example record: SQL</p>
            <ol className="mt-6">
              {record.map(({ icon: Icon, tone, state, text }, i) => (
                <li key={state} className="relative flex gap-4 pb-6 last:pb-0">
                  {i < record.length - 1 && <span aria-hidden className="absolute bottom-0 left-[11px] top-7 w-0.5 bg-edge" />}
                  <Icon aria-hidden className={`mt-0.5 size-6 shrink-0 ${tone}`} />
                  <div><p className="font-semibold">{state}</p><p className="text-muted">{text}</p></div>
                </li>
              ))}
            </ol>
          </div>
        </section>
        <section aria-label="What VeriPlace does" className="grid gap-8 border-t border-line py-12 md:grid-cols-3">
          {pillars.map(({ icon: Icon, title, text }) => (
            <div key={title}><Icon aria-hidden className="size-5 text-info" /><h2 className="mt-3 text-base font-semibold">{title}</h2><p className="mt-1 text-muted">{text}</p></div>
          ))}
        </section>
      </main>
      <footer className="space-y-1 border-t border-line py-8 text-muted">
        <p>Built by Team Kachuaa for Quasar 5.0, VPPCOE &amp; VA, Mumbai.</p>
        <p>Designed for the DPDP Act 2023 and Rules 2025. This is a prototype with synthetic data, not a compliance certification.</p>
      </footer>
    </div>
  );
}
