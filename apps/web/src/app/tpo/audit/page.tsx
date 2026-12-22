"use client";

import { useEffect, useState } from "react";
import { Button, Card, DataTable, Drawer, EmptyState, Load, Notice, PageHeader } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatTime, words } from "@/lib/format";
import { useAction, useApi, useDebounced, useQuery } from "@/lib/hooks";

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
      <PageHeader title="Audit trail" description="Each entry includes the hash of the one before it, so a changed entry breaks the chain."
        action={<Button primary busy={busy} onClick={() => run(async () => setCheck(await request("/tpo/audit/verify")))}>Verify chain</Button>} />
      <div aria-live="polite" className="mb-4 empty:hidden">
        {error ? <Notice tone="fail">{error}</Notice> : check && <Notice tone={check.valid ? "pass" : "fail"}>{check.valid ? `Chain is intact. ${check.entries_checked} entries checked.` : `Chain is broken: ${check.error}`}</Notice>}
      </div>
      <input type="search" aria-label="Filter by action" placeholder="Filter by action, such as rule published" value={typed} maxLength={60} onChange={(e) => setTyped(e.target.value)} className="field mb-4 max-w-sm" />
      <Load state={state}>
        {(data) => data.items.length ? (
          <Card>
            <DataTable caption="Audit entries" rows={data.items} onOpen={setOpen} openLabel={(a) => `Open entry ${a.id}`} columns={[
              { head: "Entry", cell: (a) => a.id }, { head: "Time", cell: (a) => <span className="whitespace-nowrap">{formatTime(a.created_at)}</span> },
              { head: "Action", cell: (a) => words(a.action_type) }, { head: "By", cell: (a) => words(a.actor_role) },
              { head: "Previous hash", cell: (a) => <code className="font-mono text-xs text-muted">{a.prev_hash.slice(0, 12)}</code> },
              { head: "Hash", cell: (a) => <code className="font-mono text-xs">{a.entry_hash.slice(0, 12)}</code> },
            ]} />
            <div className="mt-4 flex justify-end gap-2">
              <Button disabled={!query.before} onClick={() => setQuery({ before: "" })}>Newest</Button>
              <Button disabled={!data.next_before} onClick={() => setQuery({ before: String(data.next_before) }, true)}>Older</Button>
            </div>
          </Card>
        ) : <EmptyState title="No entries match">Try a shorter word.</EmptyState>}
      </Load>
      <Drawer open={!!open} onClose={() => setOpen(undefined)} title={open ? words(open.action_type) : ""}>
        {open && (
          <dl className="space-y-4">
            {[["Entry", String(open.id)], ["Time", formatTime(open.created_at)], ["By", words(open.actor_role)], ["Record", `${words(open.entity_type.toUpperCase())} ${open.entity_id ?? ""}`]].map(([k, v]) => <div key={k}><dt className="text-muted">{k}</dt><dd className="break-all">{v}</dd></div>)}
            {[["Previous hash", open.prev_hash], ["Hash", open.entry_hash]].map(([k, v]) => <div key={k}><dt className="text-muted">{k}</dt><dd className="break-all font-mono text-xs">{v}</dd></div>)}
            <div><dt className="text-muted">Details</dt><dd><pre className="mt-1 overflow-x-auto rounded-lg bg-canvas p-3 font-mono text-xs">{JSON.stringify(open.payload_json, null, 2)}</pre></dd></div>
          </dl>
        )}
      </Drawer>
    </>
  );
}
