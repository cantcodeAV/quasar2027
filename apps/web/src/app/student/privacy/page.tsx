"use client";

import { CheckCircle2, Lock } from "lucide-react";
import { useState } from "react";
import { Card, EmptyState, FormError, Load, Notice, PageHeader } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, formatTime } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";

export default function Privacy() {
  const state = useApi<Schemas["PrivacyOut"]>("/privacy/consents");
  const { busy, error, run } = useAction();
  const [changing, setChanging] = useState<string>();
  const [savedScope, setSavedScope] = useState<string>();

  const toggle = (scope: string, granted: boolean) => {
    setChanging(scope);
    setSavedScope(undefined);
    void run(async () => {
      state.setData(await request(`/privacy/consents/${scope}/toggle`, { body: { granted } }));
      setSavedScope(scope);
    });
  };

  return (
    <>
      <PageHeader
        eyebrow="Student · DPDP controls"
        title="Privacy"
        description="Each permission is separate and controlled by you. Turning one off takes effect immediately."
      />
      <Load state={state}>
        {(p) => (
          <div className="space-y-6">
            {p.is_minor && (
              <Notice tone={p.parental_consent_verified ? "pass" : "warn"}>
                {p.parental_consent_verified
                  ? "You are under 18 and your guardian's consent is on record."
                  : "You are under 18. Your placement office must check a parent or guardian's consent before you can turn these on."}{" "}
                Typing signals are never collected from you.
              </Notice>
            )}
            <Card title="Permissions">
              <ul className="divide-y divide-line">
                {p.consents.map((c) => (
                  <li key={c.scope} className="flex items-start justify-between gap-6 py-4 first:pt-0 last:pb-0">
                    <div>
                      <p id={`c-${c.scope}`} className="text-sm font-semibold text-ink">{c.label}</p>
                      <p className="mt-0.5 max-w-[65ch] text-xs leading-relaxed text-muted">{c.purpose}</p>
                      {c.locked_reason ? (
                        <p className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-warn">
                          <Lock aria-hidden className="size-3.5" /> {c.locked_reason}
                        </p>
                      ) : (
                        <p className="mt-1.5 flex items-center gap-2 text-xs text-subtle tabular-nums">
                          {c.changed_at && <span>{c.granted ? "On" : "Off"} since {formatDate(c.changed_at)}</span>}
                          {savedScope === c.scope && (
                            <span className="inline-flex items-center gap-1 font-medium text-pass">
                              <CheckCircle2 aria-hidden className="size-3.5" /> Saved just now
                            </span>
                          )}
                        </p>
                      )}
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={c.granted}
                      aria-labelledby={`c-${c.scope}`}
                      aria-busy={busy && changing === c.scope}
                      disabled={busy || (!c.granted && !!c.locked_reason)}
                      onClick={() => toggle(c.scope, !c.granted)}
                      className="flex min-h-10 shrink-0 items-center gap-2.5 disabled:cursor-not-allowed disabled:opacity-55"
                    >
                      <span className={`w-6 text-right text-xs font-medium ${c.granted ? "text-pass" : "text-muted"}`}>{c.granted ? "On" : "Off"}</span>
                      <span className={`flex h-6 w-11 items-center rounded-full border p-0.5 transition-colors ${c.granted ? "justify-end border-pass bg-pass" : "border-edge bg-paper"}`}>
                        <span className="size-4 rounded-full bg-white shadow-sm" />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
              <FormError message={error} />
            </Card>

            <Card title="Who has seen your details">
              {p.sharing_log.length ? (
                <ul className="divide-y divide-line">
                  {p.sharing_log.map((s, i) => (
                    <li key={i} className="flex flex-wrap justify-between gap-2 py-3 first:pt-0 last:pb-0">
                      <div><p className="text-sm font-semibold text-ink">{s.shared_with}</p><p className="text-xs text-muted">{s.what}</p></div>
                      <span className="text-xs tabular-nums text-muted">{formatTime(s.at)}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="Nobody has viewed your identity yet" art="shield">
                  Recruiters can only see your verified skills in blind mode. A company appears here only after it shortlists you.
                </EmptyState>
              )}
            </Card>
          </div>
        )}
      </Load>
    </>
  );
}
