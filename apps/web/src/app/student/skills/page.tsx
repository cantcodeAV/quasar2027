"use client";

import { Download } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { SkillLadder } from "@/components/graphics";
import { Button, Drawer, EmptyState, FormError, Load, Notice, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Skill = Schemas["SkillOut"];
const verifyLink = (name: string) => `/student/verify?skill=${encodeURIComponent(name)}`;
const STATES = ["VERIFIED", "EVIDENCE_LINKED", "OBSERVED", "CLAIMED", "EXPIRED"] as const;

export default function Skills() {
  const state = useApi<Schemas["ProfileOut"]>("/students/me/profile");
  const [query, setQuery] = useQuery({ state: "all", skill: "" });

  return (
    <>
      <PageHeader
        eyebrow="Student · Skill ledger"
        title="Skills"
        description="A skill counts for drives only while it is verified. Verification lapses over time, and a short check renews it."
        action={<Link href="/student/verify" className="btn-primary">Verify a skill</Link>}
      />

      <div className="mb-5">
        <SkillLadder />
      </div>

      <Load state={state}>
        {(p) => {
          const count = (key: string) => key === "all" ? p.skills.length : p.skills.filter((s) => s.state === key).length;
          const options: [string, string][] = [
            ["all", `All (${count("all")})`],
            ...STATES.map((s) => [s, `${words(s)} (${count(s)})`] as [string, string]),
          ];
          const shown = p.skills.filter((s) => query.state === "all" || s.state === query.state);
          const open = p.skills.find((s) => s.name === query.skill);

          return (
            <>
              <Tabs label="State" value={query.state} options={options} onChange={(value) => setQuery({ state: value })} />
              {shown.length ? (
                <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {shown.map((s) => {
                    const verified = s.state === "VERIFIED";
                    const lifePct = s.days_to_expiry !== null ? Math.min(100, Math.max(4, (s.days_to_expiry / 540) * 100)) : 0;
                    return (
                      <li key={s.id} className={`card flex flex-col p-5 ${!verified ? "border-brand/30" : ""}`}>
                        <div className="flex items-start justify-between gap-2">
                          <h2 className="text-base font-semibold text-ink">{s.name}</h2>
                          <StatusPill status={s.state} />
                        </div>
                        <p className="mt-2 text-xs text-muted">{s.evidence_type ? words(s.evidence_type) : "No evidence yet"}</p>
                        {verified && s.days_to_expiry !== null ? (
                          <div className="mt-3 mb-4 space-y-1">
                            <div className="flex justify-between text-[11px] text-muted tabular-nums">
                              <span>Validity remaining</span>
                              <span className="font-medium text-pass">{s.days_to_expiry} days left</span>
                            </div>
                            <div className="h-1.5 overflow-hidden rounded-full bg-paper">
                              <div className="h-full rounded-full bg-pass" style={{ width: `${lifePct}%` }} />
                            </div>
                          </div>
                        ) : (
                          <p className="mt-2 mb-4 text-xs text-muted">
                            {s.state === "EXPIRED" ? "Renew with a five-minute check." : s.state === "EVIDENCE_LINKED" ? "Evidence attached — finish verification to unlock drives." : "Complete a short check to verify."}
                          </p>
                        )}
                        <div className="mt-auto">
                          {verified ? (
                            <Button onClick={() => setQuery({ skill: s.name }, true)}>View {s.name} proof</Button>
                          ) : (
                            <Link href={verifyLink(s.name)} className="btn-primary">{s.state === "EXPIRED" ? "Renew" : "Verify"} {s.name}</Link>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <EmptyState title="No skills in this state">
                  <Link href="/student/verify" className="btn-primary mt-3">Verify a skill</Link>
                </EmptyState>
              )}
              <Drawer open={!!open} onClose={() => setQuery({ skill: "" })} title={open?.name ?? ""}>{open && <Proof skill={open} />}</Drawer>
            </>
          );
        }}
      </Load>
    </>
  );
}

function Proof({ skill: s }: { skill: Skill }) {
  const [check, setCheck] = useState<Schemas["CredentialCheck"]>();
  const { busy, error, run } = useAction();
  const facts: [string, string][] = [["Evidence", s.evidence_type ? words(s.evidence_type) : "None"]];
  if (s.evidence_score !== null) facts.push(["Score", `${s.evidence_score} of 100`]);
  if (s.verified_at) facts.push(["Verified", formatDate(s.verified_at)]);
  if (s.expires_at) facts.push(["Valid to", formatDate(s.expires_at)]);
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(s.credential, null, 2)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: `${s.name.toLowerCase().replaceAll(" ", "-")}-credential.json` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  };
  return (
    <div className="space-y-6">
      <StatusPill status={s.state} />
      <dl className="grid grid-cols-2 gap-4 rounded-lg border border-line bg-canvas p-4 text-sm">
        {facts.map(([k, v]) => <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="mt-0.5 font-semibold tabular-nums text-ink">{v}</dd></div>)}
      </dl>
      {s.credential && (
        <section>
          <h3 className="text-sm font-semibold">Credential</h3>
          <p className="mt-1 text-xs text-muted">A signed W3C Verifiable Credential. Anyone can check it without an account.</p>
          <div className="mt-4 flex flex-wrap gap-2.5">
            <Button primary busy={busy} onClick={() => run(async () => setCheck(await request("/credentials/verify", { body: { credential: s.credential } })))}>Check signature</Button>
            <Button onClick={download}><Download aria-hidden className="size-4" /> Download</Button>
          </div>
          <FormError message={error} />
          {check && <div className="mt-4"><Notice tone={check.valid ? "pass" : "fail"}>{check.valid ? "The signature is valid and the credential is active." : !check.signature_valid ? "The signature does not match." : check.expired ? "The credential has expired." : "The credential was revoked."}</Notice></div>}
          <details className="mt-4"><summary className="text-xs font-medium text-muted hover:text-ink">Credential data</summary><pre className="mt-2 max-h-96 overflow-auto rounded-lg border border-line bg-canvas p-3 text-xs tabular-nums">{JSON.stringify(s.credential, null, 2)}</pre></details>
        </section>
      )}
    </div>
  );
}
