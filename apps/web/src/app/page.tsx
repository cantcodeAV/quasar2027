import { CheckCircle2, FileCheck2, Scale, UserCheck } from "lucide-react";
import Link from "next/link";
import { Logo } from "@/components/app-shell";
import { SkillLadder } from "@/components/graphics";

const pillars = [
  { icon: FileCheck2, title: "Verified skills", text: "A skill counts only when evidence for that student and that skill is on record and unexpired." },
  { icon: Scale, title: "Fair rules", text: "Officers simulate impact across gender, category, and branch before publishing a drive rule." },
  { icon: UserCheck, title: "Human approval", text: "Agents can only propose. A placement officer's recorded decision is what changes a record." },
];

export default function Landing() {
  return (
    <div className="min-h-dvh bg-canvas">
      <div className="mx-auto max-w-[1200px] px-6">
        <header className="flex h-20 items-center justify-between border-b border-line">
          <Logo />
          <div className="flex items-center gap-3">
            <a href="#how" className="hidden text-sm font-medium text-muted hover:text-ink sm:inline">How it works</a>
            <Link href="/login" className="btn-plain">Log in</Link>
          </div>
        </header>

        <main>
          <section className="grid items-center gap-12 py-12 lg:grid-cols-[1.05fr_1fr] lg:py-20">
            <div>
              <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-line bg-paper px-3 py-1 text-xs font-medium text-brand">
                <span aria-hidden className="size-1.5 rounded-full bg-brand" />
                Campus placement ledger · VPPCOE &amp; VA
              </p>
              <h1 className="max-w-[14ch] text-4xl font-semibold leading-[1.06] tracking-tight text-ink sm:text-5xl md:text-6xl">
                Placements backed by proof.
              </h1>
              <p className="mt-5 max-w-[50ch] text-base leading-relaxed text-muted sm:text-lg">
                Students prove what they can do. Officers publish rules they can defend. Recruiters search verified skills, not names.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link href="/login" className="btn-primary px-6">Try the demo</Link>
                <Link href="/signup" className="btn-plain px-6">Create account</Link>
                <a href="#how" className="btn-quiet px-6">How it works</a>
              </div>
              <dl className="mt-10 grid max-w-md grid-cols-3 gap-4 border-t border-line pt-6 text-xs">
                <div><dt className="text-muted">Audit trail</dt><dd className="mt-1 font-semibold text-ink">SHA-256 linked</dd></div>
                <div><dt className="text-muted">Discovery</dt><dd className="mt-1 font-semibold text-ink">Blind by default</dd></div>
                <div><dt className="text-muted">Code checks</dt><dd className="mt-1 font-semibold text-ink">Isolated sandbox</dd></div>
              </dl>
            </div>

            <div className="paper-dots rounded-2xl border border-line bg-paper p-5 sm:p-7">
              <div className="overflow-hidden rounded-xl border border-line bg-card p-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="/brand-engraving.png"
                  alt="Editorial technical illustration showing an academic verification seal, interlocking audit chain links, and blind-discovery skill ledger cards"
                  className="h-auto w-full rounded-lg object-cover"
                />
              </div>
              <p className="mt-4 text-center text-xs font-medium text-muted">
                Signed credentials · Defensible eligibility · Privacy-first discovery
              </p>
            </div>
          </section>

          <section id="how" className="scroll-mt-8 border-t border-line py-12">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="text-xl font-semibold tracking-tight text-ink">How one skill becomes verified</h2>
                <p className="mt-1 text-muted">Example record: SQL for FinStack Systems — Backend Engineer.</p>
              </div>
              <span className="tag-muted inline-flex items-center gap-1.5"><CheckCircle2 className="size-3.5 text-pass" /> Valid for 540 days</span>
            </div>
            <SkillLadder active="VERIFIED" />
          </section>

          <section aria-label="What VeriPlace does" className="grid gap-6 border-t border-line py-12 md:grid-cols-3">
            {pillars.map(({ icon: Icon, title, text }) => (
              <div key={title} className="card p-6">
                <div className="mb-3 grid size-9 place-items-center rounded-lg border border-line bg-paper text-brand">
                  <Icon aria-hidden className="size-4" />
                </div>
                <h2 className="text-base font-semibold text-ink">{title}</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-muted">{text}</p>
              </div>
            ))}
          </section>
        </main>

        <footer className="space-y-1 border-t border-line py-8 text-xs text-muted">
          <p className="font-medium text-ink">Built by Team Kachuaa for Quasar 5.0, VPPCOE &amp; VA, Mumbai.</p>
          <p>Designed for the DPDP Act 2023 and Rules 2025. Prototype with synthetic data, not a compliance certification.</p>
        </footer>
      </div>
    </div>
  );
}
