"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, DataTable, Dialog, EmptyState, Field, FormError, KpiCard, Load, Notice, PageHeader, StatusPill, Tabs } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { formatDate, words } from "@/lib/format";
import { useAction, useApi, useQuery } from "@/lib/hooks";

type Drive = Schemas["DriveOut"];
const text = (form: FormData, key: string) => String(form.get(key) ?? "").trim();

const tierClass = (tier: string) =>
  tier === "SUPER_DREAM"
    ? "border-brand/30 bg-brand-soft text-brand"
    : tier === "DREAM"
      ? "border-info/25 bg-info-soft text-info"
      : "border-line bg-paper text-muted";

export default function Drives() {
  const state = useApi<Drive[]>("/drives");
  const [query, setQuery] = useQuery({ view: "list" });
  const [dialog, setDialog] = useState<"create" | "allocate">();
  const [notice, setNotice] = useState<string>();
  return (
    <>
      <PageHeader
        eyebrow="Placement office · Drives"
        title="Drives"
        description="Plan company visits and configure defensible eligibility rules."
        action={
          <div className="flex flex-wrap gap-2.5">
            <Button onClick={() => setDialog("allocate")}>Find a free slot</Button>
            <Button primary onClick={() => setDialog("create")}>+ Create drive</Button>
          </div>
        }
      />
      {notice && <div className="mb-4"><Notice tone="pass">{notice}. <Link className="link" href="/tpo/approvals">Open approvals</Link></Notice></div>}
      <Load state={state}>
        {(drives) => {
          const published = drives.filter((d) => d.status === "PUBLISHED").length;
          const avgLpa = drives.length ? drives.reduce((s, d) => s + d.ctc_lpa, 0) / drives.length : 0;
          const maxLpa = drives.length ? Math.max(...drives.map((d) => d.ctc_lpa)) : 0;
          return (
            <div className="space-y-5">
              {drives.length > 0 && (
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <KpiCard label="Total drives" value={String(drives.length)} note="In current cycle" />
                  <KpiCard label="Published" value={String(published)} valueClass="text-pass" note={`${drives.length - published} draft or closed`} />
                  <KpiCard label="Average CTC" value={`${avgLpa.toFixed(1)} LPA`} note="Across listed roles" />
                  <KpiCard label="Highest CTC" value={`${maxLpa.toFixed(1)} LPA`} valueClass="text-brand" note="Super-Dream benchmark" />
                </div>
              )}
              <Tabs label="View" value={query.view} options={[["list", `List (${drives.length})`], ["calendar", "Calendar"]]} onChange={(view) => setQuery({ view })} className="mb-0" />
              {query.view === "calendar" ? <Calendar drives={drives} /> : drives.length ? (
                <Card>
                  <DataTable caption="Drives" rows={drives} columns={[
                    { head: "Company", cell: (d) => <Link href={`/tpo/drives/${d.id}`} className="font-semibold text-info hover:text-brand hover:underline">{d.company_name}</Link> },
                    { head: "Role", cell: (d) => d.role_title },
                    { head: "Tier", cell: (d) => <span className={`tag-tier ${tierClass(d.offer_tier)}`}>{words(d.offer_tier)}</span> },
                    { head: "LPA", right: true, cell: (d) => d.ctc_lpa.toFixed(1) },
                    { head: "Date", cell: (d) => <span className="whitespace-nowrap tabular-nums text-muted">{formatDate(d.drive_date)}</span> },
                    { head: "Status", cell: (d) => <StatusPill status={d.status} /> },
                    { head: "Rule", right: true, cell: (d) => <Link href={`/tpo/drives/${d.id}`} className="link text-xs">Simulate</Link> },
                  ]} />
                </Card>
              ) : <EmptyState title="No drives yet">Create a drive, then configure its rule in the simulator.</EmptyState>}
            </div>
          );
        }}
      </Load>
      <DriveForm open={dialog === "create"} onClose={() => setDialog(undefined)} />
      <AllocateForm open={dialog === "allocate"} onClose={() => setDialog(undefined)} onDone={(message) => { setDialog(undefined); setNotice(message); }} />
    </>
  );
}

function DriveFields() {
  return (
    <>
      <Field label="Company">{(id) => <input id={id} name="company_name" required maxLength={120} className="field" />}</Field>
      <Field label="Role">{(id) => <input id={id} name="role_title" required maxLength={120} className="field" />}</Field>
      <div className="mt-4 grid grid-cols-2 gap-4">
        <Field label="Offer tier">{(id) => <select id={id} name="offer_tier" className="field"><option value="STANDARD">Standard</option><option value="DREAM">Dream</option><option value="SUPER_DREAM">Super-Dream</option></select>}</Field>
        <Field label="Pay (LPA)">{(id) => <input id={id} name="ctc_lpa" type="number" required min={0.1} max={500} step={0.1} className="field" />}</Field>
      </div>
    </>
  );
}
const common = (form: FormData) => ({ company_name: text(form, "company_name"), role_title: text(form, "role_title"), offer_tier: text(form, "offer_tier"), ctc_lpa: Number(form.get("ctc_lpa")) });

function DriveForm({ open, onClose }: { open: boolean; onClose: () => void }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <Dialog open={open} onClose={onClose} title="Create drive">
      <form onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const at = (key: string) => `${text(form, "date")}T${text(form, key)}:00+05:30`;
        void run(async () => {
          const drive = await request<Drive>("/drives", { body: { ...common(form), slot_start: at("start"), slot_end: at("end") } });
          router.push(`/tpo/drives/${drive.id}`);
        });
      }}>
        <DriveFields />
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Field label="Date">{(id) => <input id={id} name="date" type="date" required className="field" />}</Field>
          <Field label="Starts (IST)">{(id) => <input id={id} name="start" type="time" required defaultValue="10:00" className="field" />}</Field>
          <Field label="Ends (IST)">{(id) => <input id={id} name="end" type="time" required defaultValue="14:00" className="field" />}</Field>
        </div>
        <FormError message={error} />
        <div className="mt-6 flex justify-end gap-3"><Button onClick={onClose}>Cancel</Button><Button primary busy={busy} type="submit">Create drive</Button></div>
      </form>
    </Dialog>
  );
}

function AllocateForm({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: (message: string) => void }) {
  const { busy, error, run } = useAction();
  return (
    <Dialog open={open} onClose={onClose} title="Find a free slot">
      <p className="mb-4 text-xs text-muted">Paste the recruiter&apos;s message. The agent reads the dates, avoids clashes and sends you a proposal to approve.</p>
      <form onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        void run(async () => onDone((await request<Schemas["AgentRun"]>("/tpo/agents/allocate-drive", { body: { ...common(form), message: text(form, "message") } })).message));
      }}>
        <DriveFields />
        <Field label="Recruiter's message" hint="Dates such as 12 Feb 2027 or 2027-02-12 are understood.">{(id) => <textarea id={id} name="message" rows={4} maxLength={5000} className="field" />}</Field>
        <FormError message={error} />
        <div className="mt-6 flex justify-end gap-3"><Button onClick={onClose}>Cancel</Button><Button primary busy={busy} type="submit">Find a slot</Button></div>
      </form>
    </Dialog>
  );
}

function Calendar({ drives }: { drives: Drive[] }) {
  const [query, setQuery] = useQuery({ view: "list", month: "" });
  const first = query.month || drives.find((d) => d.drive_date >= new Date().toISOString().slice(0, 10))?.drive_date.slice(0, 7) || new Date().toISOString().slice(0, 7);
  const [year, month] = first.split("-").map(Number) as [number, number];
  const start = new Date(Date.UTC(year, month - 1, 1));
  const days = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const blanks = (start.getUTCDay() + 6) % 7;
  const move = (by: number) => setQuery({ month: new Date(Date.UTC(year, month - 1 + by, 1)).toISOString().slice(0, 7) });
  const title = start.toLocaleDateString("en-IN", { month: "long", year: "numeric", timeZone: "UTC" });
  return (
    <Card title={title} aside={<div className="flex gap-2"><Button aria-label="Previous month" onClick={() => move(-1)}><ChevronLeft className="size-4" /></Button><Button aria-label="Next month" onClick={() => move(1)}><ChevronRight className="size-4" /></Button></div>}>
      <div className="grid grid-cols-7 gap-1.5">
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <div key={d} className="p-1 text-center text-xs font-medium text-muted">{d}</div>)}
        {Array.from({ length: blanks }, (_, i) => <div key={`b${i}`} />)}
        {Array.from({ length: days }, (_, i) => {
          const date = `${first}-${String(i + 1).padStart(2, "0")}`;
          const todayDrives = drives.filter((d) => d.drive_date === date);
          return (
            <div key={date} className={`min-h-20 min-w-0 rounded-lg border p-1.5 ${todayDrives.length ? "border-brand/40 bg-brand-soft/35" : "border-line bg-canvas/40"}`}>
              <span className="text-xs font-medium tabular-nums text-muted">{i + 1}</span>
              {todayDrives.map((d) => (
                <Link key={d.id} href={`/tpo/drives/${d.id}`} title={`${d.company_name}, ${d.role_title}`} className="mt-1 block truncate rounded border border-brand/20 bg-card px-1.5 py-1 text-xs font-medium text-brand hover:bg-brand-soft">
                  {d.company_name}
                </Link>
              ))}
            </div>
          );
        })}
      </div>
    </Card>
  );
}
