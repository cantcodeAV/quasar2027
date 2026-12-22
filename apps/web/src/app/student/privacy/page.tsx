"use client";

import { Lock } from "lucide-react";
import { useState } from "react";
import { Card, FormError, Load, Notice, PageHeader } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, formatTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";

export default function Privacy() {
  const state = useApi<Schemas["PrivacyOut"]>("/privacy/consents");
  const { busy, error, run } = useAction();
  const [changing, setChanging] = useState<string>();
  const toggle = (scope: string, granted: boolean) => {
    setChanging(scope);
    void run(async () => state.setData(await request(`/privacy/consents/${scope}/toggle`, { body: { granted } })));
  };
  return (
    <>
      <PageHeader title="Privacy" description="Each permission is separate and off until you turn it on. Turning one off takes effect at once." />
      <Load state={state}>
        {(p) => (
          <div className="space-y-6">
            {p.is_minor && <Notice tone={p.parental_consent_verified ? "pass" : "warn"}>{p.parental_consent_verified ? "You are under 18 and your guardian's consent is on record." : "You are under 18. Your placement office must check a parent or guardian's consent before you can turn these on."} Typing signals are never collected from you.</Notice>}
            <Card title="Permissions">
              <ul className="divide-y divide-line">{p.consents.map((c) => (
                <li key={c.scope} className="flex items-start justify-between gap-6 py-4 first:pt-0 last:pb-0">
                  <div><p id={`c-${c.scope}`} className="font-medium">{c.label}</p><p className="max-w-[65ch] text-muted">{c.purpose}</p>
                    {c.locked_reason ? <p className="mt-1 flex items-center gap-1.5 text-warn"><Lock aria-hidden className="size-4" /> {c.locked_reason}</p> : c.changed_at && <p className="mt-1 text-muted">{c.granted ? "On" : "Off"} since {formatDate(c.changed_at)}</p>}</div>
                  <button type="button" role="switch" aria-checked={c.granted} aria-labelledby={`c-${c.scope}`} aria-busy={busy && changing === c.scope} disabled={busy || (!c.granted && !!c.locked_reason)} onClick={() => toggle(c.scope, !c.granted)}
                    className="flex min-h-10 shrink-0 items-center gap-2 disabled:cursor-not-allowed disabled:opacity-60">
                    <span className="w-6 text-right text-muted">{c.granted ? "On" : "Off"}</span>
                    <span className={`flex h-6 w-11 items-center rounded-full border p-0.5 ${c.granted ? "justify-end border-info bg-info/30" : "border-edge"}`}><span className="size-4 rounded-full bg-ink" /></span>
                  </button>
                </li>
              ))}</ul>
              <FormError message={error} />
            </Card>
            <Card title="Who has seen your details">
              {p.sharing_log.length ? <ul className="divide-y divide-line">{p.sharing_log.map((s, i) => <li key={i} className="flex flex-wrap justify-between gap-2 py-3 first:pt-0"><div><p className="font-medium">{s.shared_with}</p><p className="text-muted">{s.what}</p></div><span className="text-muted">{formatTime(s.at)}</span></li>)}</ul> : <p className="text-muted">Nobody yet. A company appears here when it shortlists you.</p>}
            </Card>
          </div>
        )}
      </Load>
    </>
  );
}
