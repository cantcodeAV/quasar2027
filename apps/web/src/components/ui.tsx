"use client";

import {
  AlertTriangle, CheckCircle2, Circle, CircleDashed, Clock, Info, Loader2, Lock, RotateCcw, X, XCircle,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useRef, type ReactNode } from "react";
import type { ApiState } from "@/lib/hooks";
import { words } from "@/lib/format";
import { EmptySpotArt, HeaderCompassArt } from "./graphics";

type Tone = "pass" | "warn" | "fail" | "info" | "muted";
const tones: Record<Tone, string> = {
  pass: "text-pass",
  warn: "text-warn",
  fail: "text-fail",
  info: "text-info",
  muted: "text-muted",
};
const pillStyles: Record<Tone, string> = {
  pass: "border-pass/20 bg-pass-soft text-pass",
  warn: "border-warn/25 bg-warn-soft text-warn",
  fail: "border-fail/20 bg-fail-soft text-fail",
  info: "border-info/20 bg-info-soft text-info",
  muted: "border-line bg-paper text-muted",
};
const statuses: Record<string, [Tone, LucideIcon]> = {
  VERIFIED: ["pass", CheckCircle2], PASS: ["pass", CheckCircle2], APPROVED: ["pass", CheckCircle2],
  PASSED: ["pass", CheckCircle2], PUBLISHED: ["pass", CheckCircle2], VALID: ["pass", CheckCircle2],
  ELIGIBLE: ["pass", CheckCircle2], OFFERED: ["pass", CheckCircle2],
  EVIDENCE_LINKED: ["warn", Info], OBSERVED: ["info", CircleDashed], SIMULATED: ["info", CircleDashed],
  SHORTLISTED: ["info", Info], CLAIMED: ["muted", Circle], DRAFT: ["muted", Circle],
  PENDING: ["warn", Clock], OPEN: ["warn", Clock], INSUFFICIENT_DATA: ["warn", AlertTriangle],
  NO_ONE_QUALIFIES: ["warn", AlertTriangle], AT_RISK: ["fail", AlertTriangle], EXPIRED: ["warn", Clock],
  FAIL: ["fail", XCircle], FAILED: ["fail", XCircle], REJECTED: ["fail", XCircle],
  BROKEN: ["fail", XCircle], NOT_ELIGIBLE: ["fail", XCircle], OVERRIDDEN: ["muted", XCircle],
};

export function StatusPill({ status, label }: { status: string; label?: string }) {
  const [tone, Icon] = statuses[status] ?? ["muted", Circle];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium ${pillStyles[tone]}`}>
      <Icon aria-hidden className="size-3.5 shrink-0" />
      {label ?? words(status)}
    </span>
  );
}

export function PageHeader({
  title,
  description,
  eyebrow,
  action,
  graphic = false,
}: {
  title: string;
  description: string;
  eyebrow?: string;
  action?: ReactNode;
  graphic?: boolean;
}) {
  if (graphic) {
    return (
      <header className="card paper-dots relative mb-6 overflow-hidden p-5 sm:p-6">
        <div className="relative z-10 flex flex-wrap items-end justify-between gap-4">
          <div>
            {eyebrow && (
              <p className="mb-1 flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-brand">
                <span aria-hidden className="size-1.5 rounded-full bg-brand" />
                {eyebrow}
              </p>
            )}
            <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-[28px]">{title}</h1>
            <p className="mt-1 max-w-[70ch] text-muted">{description}</p>
          </div>
          {action}
        </div>
        <HeaderCompassArt className="absolute -right-8 -top-10 hidden h-44 w-64 opacity-70 sm:block" />
      </header>
    );
  }
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
      <div>
        {eyebrow && (
          <p className="mb-1 flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-brand">
            <span aria-hidden className="size-1.5 rounded-full bg-brand" />
            {eyebrow}
          </p>
        )}
        <h1 className="text-2xl font-semibold tracking-tight text-ink">{title}</h1>
        <p className="mt-1 max-w-[70ch] text-muted">{description}</p>
      </div>
      {action}
    </header>
  );
}

export function Card({ title, aside, children, className = "" }: { title?: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card min-w-0 ${className}`}>
      {title && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {aside}
        </div>
      )}
      {children}
    </section>
  );
}

export function KpiCard({
  label,
  value,
  note,
  status,
  badge,
  valueClass = "text-ink",
  visual,
}: {
  label: string;
  value: string;
  note?: string;
  status?: string;
  badge?: string;
  valueClass?: string;
  visual?: ReactNode;
}) {
  return (
    <div className="card flex flex-col justify-between p-5">
      <div>
        <div className="flex items-start justify-between gap-2">
          <p className="text-xs font-medium text-muted">{label}</p>
          {badge && <span className="tag-muted shrink-0">{badge}</span>}
        </div>
        <div className="mt-1.5 flex flex-wrap items-baseline gap-2">
          <p className={`text-3xl font-semibold tracking-tight tabular-nums ${valueClass}`}>{value}</p>
          {status && <StatusPill status={status} />}
        </div>
        {note && <p className="mt-1 text-xs text-muted">{note}</p>}
      </div>
      {visual && <div className="mt-3">{visual}</div>}
    </div>
  );
}

export function Spinner({ label = "Working" }: { label?: string }) {
  return <Loader2 className="size-4 animate-spin" role="status" aria-label={label} />;
}

export function Button({ busy, primary, quiet, children, ...props }: { busy?: boolean; primary?: boolean; quiet?: boolean } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const variant = primary ? "btn-primary" : quiet ? "btn-quiet" : "btn-plain";
  return (
    <button type="button" {...props} disabled={busy || props.disabled} className={`${variant} ${props.className ?? ""}`}>
      {busy && <Spinner />}
      {children}
    </button>
  );
}

export function Skeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-4">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-24 animate-pulse rounded-xl border border-line bg-paper/70" />
      ))}
    </div>
  );
}

export function EmptyState({ title, art = "ledger", children }: { title: string; art?: "ledger" | "shield" | "check"; children?: ReactNode }) {
  return (
    <div className="card paper-dots p-8 text-center">
      <EmptySpotArt kind={art} />
      <p className="font-semibold text-ink">{title}</p>
      {children && <div className="mx-auto mt-1.5 max-w-[58ch] text-xs text-muted">{children}</div>}
    </div>
  );
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-fail/30 bg-fail-soft p-6">
      <p className="flex items-center gap-2 font-medium text-fail"><XCircle aria-hidden className="size-4" /> {message}</p>
      {retry && <Button onClick={retry} className="mt-4"><RotateCcw aria-hidden className="size-4" /> Retry</Button>}
    </div>
  );
}

export function NoAccess({ children }: { children?: ReactNode }) {
  return (
    <div className="card paper-dots mx-auto max-w-xl p-8 text-center">
      <Lock aria-hidden className="mx-auto size-6 text-warn" />
      <h1 className="mt-3 text-2xl font-semibold">No access</h1>
      <div className="mt-2 text-muted">{children ?? "Your account cannot open this page."}</div>
      <Link href="/login" className="btn-plain mt-6">Switch account</Link>
    </div>
  );
}

/** Loading, error and forbidden states for one request; stale data stays visible on a reload. */
export function Load<T>({ state, rows, children }: { state: ApiState<T>; rows?: number; children: (data: T) => ReactNode }) {
  if (state.error?.status === 401) return <Skeleton rows={rows} />;
  if (state.error?.message === "PARENTAL_CONSENT_REQUIRED") {
    return (
      <EmptyState title="A parent or guardian needs to give consent first" art="shield">
        <p>You are under 18, so this stays locked until your placement office has checked their consent.</p>
        <Link href="/student/privacy" className="btn-primary mt-4">See your privacy settings</Link>
      </EmptyState>
    );
  }
  if (state.error?.status === 403) return <NoAccess />;
  if (state.error) return <ErrorState message={state.error.message} retry={state.reload} />;
  if (state.data === undefined) return <Skeleton rows={rows} />;
  return <>{children(state.data)}</>;
}

export function FormError({ message }: { message?: string }) {
  if (!message) return null;
  return <p role="alert" className="mt-3 flex gap-2 text-fail"><XCircle aria-hidden className="mt-0.5 size-4 shrink-0" /> {message}</p>;
}

export function Notice({ tone = "info", children }: { tone?: Tone; children: ReactNode }) {
  const Icon = tone === "pass" ? CheckCircle2 : tone === "info" ? Info : AlertTriangle;
  const box =
    tone === "pass"
      ? "border-pass/25 bg-pass-soft"
      : tone === "fail"
        ? "border-fail/25 bg-fail-soft"
        : tone === "warn"
          ? "border-warn/25 bg-warn-soft"
          : tone === "info"
            ? "border-info/20 bg-info-soft"
            : "border-line bg-paper";
  return (
    <div role="status" className={`flex gap-3 rounded-lg border p-3.5 text-ink ${box}`}>
      <Icon aria-hidden className={`mt-0.5 size-4 shrink-0 ${tones[tone]}`} />
      <div className="min-w-0 text-sm">{children}</div>
    </div>
  );
}

function useModal(open: boolean) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (open && dialog && !dialog.open) dialog.showModal();
    if (!open && dialog?.open) dialog.close();
  }, [open]);
  return ref;
}

type ModalProps = { open: boolean; onClose: () => void; title: string; children: ReactNode };

function Modal({ open, onClose, title, children, className }: ModalProps & { className: string }) {
  const ref = useModal(open);
  const id = useId();
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby={id} className={`border border-edge bg-card p-0 text-ink shadow-xl ${className}`}>
      {open && (
        <div className="p-6">
          <div className="mb-4 flex items-start justify-between gap-4 border-b border-line pb-3">
            <h2 id={id} className="text-lg font-semibold">{title}</h2>
            <button type="button" onClick={onClose} aria-label="Close" className="-m-2 rounded-lg p-2 text-muted hover:bg-paper hover:text-ink"><X className="size-5" /></button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}

export const Dialog = (props: ModalProps) => <Modal {...props} className="m-auto w-[min(34rem,calc(100vw-2rem))] rounded-xl" />;
export const Drawer = (props: ModalProps) => (
  <Modal {...props} className="my-0 ml-auto mr-0 h-dvh max-h-none w-[min(32rem,100vw)] max-w-none border-y-0 border-r-0" />
);

/** Confirmation that always records a written note. */
export function NoteDialog({ open, onClose, title, confirm, busy, error, onConfirm, children, required = true, label = "Note" }: {
  open: boolean; onClose: () => void; title: string; confirm: string; busy: boolean; error?: string;
  onConfirm: (note: string) => void; children?: ReactNode; required?: boolean; label?: string;
}) {
  return (
    <Dialog open={open} onClose={onClose} title={title}>
      {children}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onConfirm(String(new FormData(event.currentTarget).get("note") ?? "").trim());
        }}
      >
        {required && (
          <Field label={label} hint="Saved in the audit trail.">
            {(id) => <textarea id={id} name="note" required minLength={3} maxLength={1000} rows={3} className="field" />}
          </Field>
        )}
        <FormError message={error} />
        <div className="mt-6 flex justify-end gap-3">
          <Button onClick={onClose}>Cancel</Button>
          <Button primary busy={busy} type="submit">{confirm}</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className="mt-4 first:mt-0">
      <label htmlFor={id} className="mb-1.5 block text-xs font-medium text-ink">{label}</label>
      {children(id)}
      {hint && <p className="mt-1.5 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export type Column<T> = { head: string; cell: (row: T) => ReactNode; right?: boolean };

export function DataTable<T extends { id: string | number }>({ caption, columns, rows, onOpen, openLabel }: {
  caption: string; columns: Column<T>[]; rows: T[]; onOpen?: (row: T) => void; openLabel?: (row: T) => string;
}) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-xs font-medium text-muted">
            {columns.map((c) => <th key={c.head} scope="col" className={`whitespace-nowrap px-3 py-2.5 font-medium ${c.right ? "text-right" : ""}`}>{c.head}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} onClick={onOpen && (() => onOpen(row))} className={`border-b border-line/80 transition-colors last:border-0 ${onOpen ? "cursor-pointer hover:bg-canvas" : ""}`}>
              {columns.map((c, i) => (
                <td key={c.head} className={`px-3 py-3 text-sm ${c.right ? "text-right tabular-nums" : ""}`}>
                  {i === 0 && onOpen ? (
                    <button type="button" aria-label={openLabel?.(row)} onClick={(e) => { e.stopPropagation(); onOpen(row); }} className="text-left font-medium text-info hover:text-brand hover:underline">{c.cell(row)}</button>
                  ) : c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Tabs({ label, value, options, onChange, className = "mb-4" }: {
  label: string; value: string; options: [string, string][]; onChange: (value: string) => void; className?: string;
}) {
  return (
    <div role="group" aria-label={label} className={`flex flex-wrap gap-2 ${className}`}>
      {options.map(([key, text]) => (
        <button key={key} type="button" aria-pressed={value === key} onClick={() => onChange(key)} className="chip">{text}</button>
      ))}
    </div>
  );
}
