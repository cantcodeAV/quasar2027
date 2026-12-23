"use client";

import { Check, Copy, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { AuditChainDiagram } from "@/components/graphics";
import { Button, Card, DataTable, Drawer, EmptyState, Load, Notice, PageHeader } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatTime, words } from "@/lib/format";
import { useAction, useApi, useDebounced, useQuery } from "@/lib/hooks";

function CopyHash({ value, short = false }: { value: string; short?: boolean }) {
  const [copied, setCopied] = useState(false);
  return (
    <span className="inline-flex items-center gap-1.5">
      <code className="text-xs font-medium tabular-nums text-ink">{short ? value.slice(0, 12) : value}</code>
      <button
        type="button"
        aria-label="Copy hash"
        onClick={(e) => {
          e.stopPropagation();
          void navigator.clipboard?.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 1400);
        }}
        className="rounded p-1 text-subtle hover:bg-paper hover:text-ink"
      >
        {copied ? <Check className="size-3.5 text-pass" /> : <Copy className="size-3.5" />}
      </button>
    </span>
  );
}

export default function Audit() {
  const [query, setQuery] = useQuery({ action: "", before: "" });
  const [typed, setTyped] = useState(query.action);
  const search = useDebounced(typed);
  useEffect(() => { if (search !== query.action) setQuery({ action: search, before: "" }); }, [search]); // eslint-disable-line react-hooks/exhaustive-deps
  const params = new URLSearchParams();
  if (query.action) params.set("action", query.action.trim().replaceAll(" ", "_"));
  if (query.before) params.set("before", query.before);
  const state = useApi<Schemas["AuditPage"]>(`/tpo/audit?${params}`);
  const [open, setOpen] = useState<Schemas["AuditOut"]>();
  const [check, setCheck] = useState<Schemas["AuditCheck"]>();
  const { busy, error, run } = useAction();

  return (
    <>
      <PageHeader
        eyebrow="Placement office · Integrity ledger"
        title="Audit trail"
        description="Each entry includes the hash of the one before it, so any edited entry breaks the chain."
        action={
          <Button primary busy={busy} onClick={() => run(async () => setCheck(await request("/tpo/audit/verify")))}>
            <ShieldCheck aria-hidden className="size-4" />
            Verify chain
          </Button>
        }
      />
      <div aria-live="polite" className="mb-4">
        {error ? (
          <Notice tone="fail">{error}</Notice>
        ) : check ? (
          <Notice tone={check.valid ? "pass" : "fail"}>
            {check.valid ? `Chain is intact. ${check.entries_checked} entries checked.` : `Chain is broken: ${check.error}`}
          </Notice>
        ) : (
          <Notice tone="info">
            Sequence numbers are global across tenants, so gaps mean another college recorded an entry. Press <span className="font-semibold">Verify chain</span> to check every link for your college.
          </Notice>
        )}
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <input type="search" aria-label="Filter by action" placeholder="Filter by action, such as rule published" value={typed} maxLength={60} onChange={(e) => setTyped(e.target.value)} className="field max-w-sm" />
        {state.data && <span className="text-xs text-muted tabular-nums">{state.data.items.length} shown</span>}
      </div>

      <Load state={state}>
        {(data) => data.items.length ? (
          <div className="space-y-4">
            <Card title="Chain link preview">
              <div className="paper-dots rounded-lg border border-line bg-paper/45 p-4">
                <AuditChainDiagram entries={data.items} valid={check ? check.valid : true} />
              </div>
            </Card>
            <Card>
              <DataTable caption="Audit entries" rows={data.items} onOpen={setOpen} openLabel={(a) => `Open entry ${a.id}`} columns={[
                { head: "Entry", cell: (a) => <span className="font-semibold tabular-nums">#{a.id}</span> },
                { head: "Time", cell: (a) => <span className="whitespace-nowrap text-xs tabular-nums text-muted">{formatTime(a.created_at)}</span> },
                { head: "Action", cell: (a) => <span className="font-medium">{words(a.action_type)}</span> },
                { head: "By", cell: (a) => <span className="tag-muted">{words(a.actor_role)}</span> },
                { head: "Previous hash", cell: (a) => <span className="text-xs tabular-nums text-muted">{a.prev_hash.slice(0, 12)}</span> },
                { head: "Hash", cell: (a) => <CopyHash value={a.entry_hash} short /> },
              ]} />
              <div className="mt-4 flex justify-end gap-2 border-t border-line pt-4">
                <Button disabled={!query.before} onClick={() => setQuery({ before: "" })}>Newest</Button>
                <Button disabled={!data.next_before} onClick={() => setQuery({ before: String(data.next_before) }, true)}>Older</Button>
              </div>
            </Card>
          </div>
        ) : <EmptyState title="No entries match">Try a shorter word or clear the filter.</EmptyState>}
      </Load>

      <Drawer open={!!open} onClose={() => setOpen(undefined)} title={open ? words(open.action_type) : ""}>
        {open && (
          <dl className="space-y-4 text-sm">
            {[["Entry", `#${open.id}`], ["Time", formatTime(open.created_at)], ["By", words(open.actor_role)], ["Record", `${words(open.entity_type.toUpperCase())} ${open.entity_id ?? ""}`]].map(([k, v]) => (
              <div key={k}><dt className="text-xs font-medium text-muted">{k}</dt><dd className="mt-0.5 break-all tabular-nums text-ink">{v}</dd></div>
            ))}
            <div><dt className="text-xs font-medium text-muted">Previous hash</dt><dd className="mt-1 break-all rounded-lg border border-line bg-canvas p-2.5"><CopyHash value={open.prev_hash} /></dd></div>
            <div><dt className="text-xs font-medium text-muted">Hash</dt><dd className="mt-1 break-all rounded-lg border border-line bg-canvas p-2.5"><CopyHash value={open.entry_hash} /></dd></div>
            <div><dt className="text-xs font-medium text-muted">Details</dt><dd><pre className="mt-1 overflow-x-auto rounded-lg border border-line bg-canvas p-3 text-xs tabular-nums">{JSON.stringify(open.payload_json, null, 2)}</pre></dd></div>
          </dl>
        )}
      </Drawer>
    </>
  );
}
