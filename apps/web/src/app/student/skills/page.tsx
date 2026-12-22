"use client";

import { Download } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button, Drawer, EmptyState, FormError, Load, Notice, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Skill = Schemas["SkillOut"];
const verifyLink = (name: string) => `/student/verify?skill=${encodeURIComponent(name)}`;

export default function Skills() {
  const state = useApi<Schemas["ProfileOut"]>("/students/me/profile");
  const [query, setQuery] = useQuery({ state: "all", skill: "" });
  return (
    <>
      <PageHeader title="Skills" description="A skill counts for drives only while it is verified. Verification lapses with time, and a short check renews it."
        action={<Link href="/student/verify" className="btn-primary">Verify a skill</Link>} />
      <Tabs label="State" value={query.state} options={[["all", "All"], ...["VERIFIED", "EVIDENCE_LINKED", "OBSERVED", "CLAIMED", "EXPIRED"].map((s) => [s, words(s)] as [string, string])]} onChange={(value) => setQuery({ state: value })} />
      <Load state={state}>
        {(p) => {
          const shown = p.skills.filter((s) => query.state === "all" || s.state === query.state);
          const open = p.skills.find((s) => s.name === query.skill);
          return (
            <>
              {shown.length ? (
                <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {shown.map((s) => (
                    <li key={s.id} className="card flex flex-col">
                      <div className="flex items-start justify-between gap-2"><h2 className="text-base font-semibold">{s.name}</h2><StatusPill status={s.state} /></div>
                      <p className="mt-2 text-muted">{s.evidence_type ? words(s.evidence_type) : "No evidence yet"}</p>
                      <p className="mb-4 text-muted">{s.state === "VERIFIED" && s.days_to_expiry !== null ? `${s.days_to_expiry} days left` : s.state === "EXPIRED" ? "Renew with a five-minute check" : ""}</p>
                      <div className="mt-auto">
                        {s.state === "VERIFIED" ? <Button onClick={() => setQuery({ skill: s.name }, true)}>View {s.name} proof</Button>
                          : <Link href={verifyLink(s.name)} className="btn-plain">{s.state === "EXPIRED" ? "Renew" : "Verify"} {s.name}</Link>}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : <EmptyState title="No skills in this state"><Link href="/student/verify" className="link">Verify a skill</Link></EmptyState>}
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
      <dl className="grid grid-cols-2 gap-4">{facts.map(([k, v]) => <div key={k}><dt className="text-muted">{k}</dt><dd className="font-medium">{v}</dd></div>)}</dl>
      {s.credential && (
        <section>
          <h3 className="font-semibold">Credential</h3>
          <p className="mt-1 text-muted">A signed W3C Verifiable Credential. Anyone can check it without an account.</p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button busy={busy} onClick={() => run(async () => setCheck(await request("/credentials/verify", { body: { credential: s.credential } })))}>Check signature</Button>
            <Button onClick={download}><Download aria-hidden className="size-4" /> Download</Button>
          </div>
          <FormError message={error} />
          {check && <div className="mt-4"><Notice tone={check.valid ? "pass" : "fail"}>{check.valid ? "The signature is valid and the credential is active." : !check.signature_valid ? "The signature does not match." : check.expired ? "The credential has expired." : "The credential was revoked."}</Notice></div>}
          <details className="mt-4"><summary className="text-muted">Credential data</summary><pre className="mt-2 max-h-96 overflow-auto rounded-lg bg-canvas p-3 font-mono text-xs">{JSON.stringify(s.credential, null, 2)}</pre></details>
        </section>
      )}
    </div>
  );
}
