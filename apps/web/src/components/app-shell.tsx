"use client";

import {
  Bell, BookOpenCheck, Briefcase, ClipboardCheck, FileBarChart, Home, LayoutDashboard, Link2, Menu,
  Search, ShieldCheck, Timer, UserRound, Users, X, type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { request, type Schemas } from "@/lib/api";
import { formatTime, words } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { signIn, personas } from "@/lib/session";
import { BrandSeal } from "./graphics";
import { ErrorState, NoAccess, Skeleton, Spinner } from "./ui";

export type Portal = "tpo" | "student" | "recruiter" | "faculty";
type NavItem = [href: string, label: string, icon: LucideIcon];

const portals: Record<Portal, { roles: string[]; nav: NavItem[] }> = {
  tpo: {
    roles: ["TPO_OFFICER", "COLLEGE_ADMIN"],
    nav: [
      ["/tpo", "Overview", LayoutDashboard], ["/tpo/drives", "Drives", Briefcase], ["/tpo/students", "Students", Users],
      ["/tpo/approvals", "Approvals", ClipboardCheck], ["/tpo/audit", "Audit", Link2], ["/tpo/reports", "Reports", FileBarChart],
    ],
  },
  student: {
    roles: ["STUDENT"],
    nav: [
      ["/student", "Home", Home], ["/student/skills", "Skills", BookOpenCheck], ["/student/drives", "Drives", Briefcase],
      ["/student/mock-drive", "Mock drive", Timer], ["/student/privacy", "Privacy", ShieldCheck],
    ],
  },
  recruiter: { roles: ["RECRUITER"], nav: [["/recruiter", "Find candidates", Search], ["/recruiter/shortlist", "Shortlist", Users]] },
  faculty: { roles: ["FACULTY"], nav: [["/faculty", "Co-sign queue", ClipboardCheck]] },
};
const portalName: Record<Portal, string> = { tpo: "Placement office", student: "Student", recruiter: "Recruiter", faculty: "Faculty" };

function Popover({ label, trigger, badge, children }: { label: string; trigger: ReactNode; badge?: number; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const escape = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", away);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-label={badge ? `${label}, ${badge} unread` : label}
        onClick={() => setOpen(!open)}
        className="relative inline-flex min-h-9 items-center gap-2 rounded-lg px-2 py-1.5 text-muted transition-colors hover:bg-paper hover:text-ink"
      >
        {trigger}
        {!!badge && (
          <span aria-hidden className="absolute right-0.5 top-0.5 grid min-w-4 place-items-center rounded-full bg-brand px-1 text-[10px] font-semibold text-white tabular-nums">
            {badge}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-[min(20.5rem,calc(100vw-2rem))] rounded-xl border border-edge bg-card p-4 shadow-lg">
          {children(() => setOpen(false))}
        </div>
      )}
    </div>
  );
}

function Notifications() {
  const state = useApi<Schemas["NotificationOut"][]>("/notifications");
  const items = state.data ?? [];
  const unread = items.filter((n) => !n.read_at).length;
  const { run } = useAction();
  return (
    <Popover label="Notifications" badge={unread} trigger={<Bell className="size-4" />}>
      {(close) => (
        <>
          <div className="flex items-center justify-between border-b border-line pb-2">
            <h2 className="text-sm font-semibold">Notifications</h2>
            {unread > 0 && (
              <button
                type="button"
                className="link text-xs"
                onClick={() => run(async () => { await request("/notifications/read", { method: "POST" }); state.reload(); })}
              >
                Mark all read
              </button>
            )}
          </div>
          {state.error ? <p className="mt-3 text-xs text-muted">{state.error.message}</p> : !items.length && <p className="mt-3 text-xs text-muted">Nothing new.</p>}
          <ul className="mt-2 max-h-80 divide-y divide-line/70 overflow-y-auto">
            {items.map((n) => (
              <li key={n.id}>
                <Link href={n.link} onClick={close} className="block rounded-lg px-2 py-2.5 hover:bg-canvas">
                  <span className={`flex items-center gap-2 text-xs ${n.read_at ? "text-ink" : "font-semibold text-ink"}`}>
                    {!n.read_at && <span aria-hidden className="size-1.5 rounded-full bg-brand" />}
                    {n.title}
                  </span>
                  <span className="mt-0.5 block text-xs text-muted">{n.body}</span>
                  <span className="mt-1 block text-[11px] text-subtle tabular-nums">{formatTime(n.created_at)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </Popover>
  );
}

function Profile({ me }: { me: Schemas["MeOut"] }) {
  const router = useRouter();
  const { busy, error, run } = useAction();
  return (
    <Popover
      label="Profile"
      trigger={
        <span className="inline-flex items-center gap-2 rounded-full border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink">
          <UserRound className="size-3.5 text-muted" />
          <span className="hidden sm:inline">{me.demo_mode ? `Demo · ${words(me.role)}` : me.full_name}</span>
        </span>
      }
    >
      {(close) => (
        <>
          <p className="font-semibold text-ink">{me.full_name}</p>
          <p className="text-xs text-muted">{words(me.role)}{me.company_name && `, ${me.company_name}`}</p>
          {me.demo_mode && (
            <div className="mt-3 border-t border-line pt-3">
              <p className="mb-1.5 flex items-center gap-2 text-xs font-medium text-muted">Switch demo role {busy && <Spinner />}</p>
              <div className="space-y-0.5">
                {personas.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    disabled={busy}
                    className="block w-full rounded-lg px-2.5 py-2 text-left text-xs font-medium text-ink transition-colors hover:bg-paper disabled:opacity-60"
                    onClick={() => run(async () => { await signIn(p.id); close(); router.push(p.home); router.refresh(); })}
                  >
                    {p.name}
                  </button>
                ))}
              </div>
              {error && <p role="alert" className="mt-2 text-xs text-fail">{error}</p>}
            </div>
          )}
          <button type="button" className="btn-plain mt-3 w-full text-xs" onClick={() => run(async () => { await fetch("/api/session", { method: "DELETE" }); router.push("/"); })}>
            Sign out
          </button>
        </>
      )}
    </Popover>
  );
}

function Nav({
  items,
  current,
  compact,
  badges = {},
}: {
  items: NavItem[];
  current: string;
  compact?: boolean;
  badges?: Record<string, number>;
}) {
  return (
    <nav aria-label="Main" className="space-y-1">
      {items.map(([href, label, Icon], i) => {
        const active = i === 0 ? current === href : current.startsWith(href);
        const count = badges[href] ?? 0;
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            title={label}
            className={`relative flex min-h-10 items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${compact ? "justify-center lg:justify-start" : ""} ${
              active
                ? "bg-card font-semibold text-ink shadow-[inset_3px_0_0_#B85D0E] ring-1 ring-line"
                : "text-muted hover:bg-canvas/80 hover:text-ink"
            }`}
          >
            <Icon aria-hidden className={`size-[18px] shrink-0 ${active ? "text-brand" : ""}`} />
            <span className={`min-w-0 flex-1 truncate ${compact ? "sr-only lg:not-sr-only" : ""}`}>{label}</span>
            {count > 0 && (
              <span className={`rounded-full bg-brand-soft px-2 py-0.5 text-[11px] font-semibold text-brand tabular-nums ${compact ? "hidden lg:inline-flex" : "inline-flex"}`}>
                {count}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

export function Logo() {
  return (
    <span className="flex items-center gap-2.5 text-base font-semibold tracking-tight text-ink">
      <BrandSeal size={26} />
      <span>VeriPlace</span>
    </span>
  );
}

function TpoBadgeLoader({ onCount }: { onCount: (n: number) => void }) {
  const dash = useApi<Schemas["DashboardOut"]>("/tpo/dashboard");
  useEffect(() => {
    if (dash.data) onCount(dash.data.pending_count + dash.data.open_appeals + dash.data.account_requests);
  }, [dash.data, onCount]);
  return null;
}

export function AppShell({ portal, children }: { portal: Portal; children: ReactNode }) {
  const pathname = usePathname();
  const [drawer, setDrawer] = useState(false);
  const [tpoBadge, setTpoBadge] = useState(0);
  const me = useApi<Schemas["MeOut"]>("/auth/me");
  const { nav, roles } = portals[portal];
  const reload = me.reload;
  useEffect(() => { setDrawer(false); }, [pathname]);
  useEffect(() => { reload(); }, [portal, reload]);

  if (me.error && me.error.status !== 401) return <main className="mx-auto max-w-xl p-6 pt-24"><ErrorState message={me.error.message} retry={me.reload} /></main>;
  if (!me.data) return <main className="mx-auto max-w-7xl p-6"><Skeleton /></main>;
  if (!roles.includes(me.data.role)) {
    if (me.loading) return <main className="mx-auto max-w-7xl p-6"><Skeleton /></main>;
    return <main className="p-6 pt-24"><NoAccess>This area is for the {portalName[portal].toLowerCase()} role. You are signed in as {me.data.full_name}.</NoAccess></main>;
  }

  const focus = pathname.startsWith("/student/verify");
  const page = nav.find(([href], i) => (i === 0 ? pathname === href : pathname.startsWith(href)));
  const nested = page && pathname !== page[0];
  const badges: Record<string, number> = portal === "tpo" && tpoBadge > 0 ? { "/tpo/approvals": tpoBadge } : {};

  return (
    <div className="flex min-h-dvh bg-canvas">
      {portal === "tpo" && <TpoBadgeLoader key={`${me.data.id}-${pathname}`} onCount={setTpoBadge} />}
      <a href="#content" className="btn-primary sr-only z-50 focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
      {!focus && (
        <aside className="sticky top-0 hidden h-dvh w-[72px] shrink-0 flex-col border-r border-line bg-paper p-3 md:flex lg:w-60">
          <Link href={nav[0]![0]} aria-label="VeriPlace home" className="mb-6 flex h-10 items-center overflow-hidden px-2">
            <span className="lg:hidden"><BrandSeal size={28} /></span>
            <span className="hidden lg:inline-flex"><Logo /></span>
          </Link>
          <div className="flex-1">
            <Nav items={nav} current={pathname} compact badges={badges} />
          </div>
          <div className="hidden border-t border-line pt-3 lg:block">
            <p className="truncate px-2 text-xs font-medium text-ink">{me.data.college}</p>
            <div className="mt-1.5 flex items-center gap-2 px-2">
              <span className="tag-muted">{words(me.data.role)}</span>
            </div>
          </div>
        </aside>
      )}
      {drawer && (
        <div className="fixed inset-0 z-40 md:hidden">
          <button type="button" aria-label="Close menu" className="absolute inset-0 bg-ink/35" onClick={() => setDrawer(false)} />
          <aside className="relative flex h-full w-64 flex-col border-r border-line bg-paper p-4">
            <div className="mb-6 flex items-center justify-between"><Logo /><button type="button" aria-label="Close" onClick={() => setDrawer(false)} className="rounded-lg p-2 text-muted hover:bg-canvas"><X className="size-5" /></button></div>
            <div className="flex-1"><Nav items={nav} current={pathname} badges={badges} /></div>
            <div className="border-t border-line pt-3">
              <p className="truncate text-xs font-medium text-ink">{me.data.college}</p>
              <span className="tag-muted mt-1.5">{words(me.data.role)}</span>
            </div>
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-line bg-canvas/95 px-4 backdrop-blur-sm md:px-6">
          {!focus && <button type="button" aria-label="Open menu" onClick={() => setDrawer(true)} className="-ml-2 rounded-lg p-2 text-muted hover:bg-paper md:hidden"><Menu className="size-5" /></button>}
          <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
            <ol className="flex items-center gap-2 truncate text-xs text-muted">
              <li><Link href={nav[0]![0]} className="hover:text-ink">{portalName[portal]}</Link></li>
              {focus ? (
                <><li aria-hidden>/</li><li><Link href="/student/skills" className="hover:text-ink">Skills</Link></li><li aria-hidden>/</li><li aria-current="page" className="font-medium text-ink">Verify</li></>
              ) : page && pathname !== nav[0]![0] && (
                <><li aria-hidden>/</li><li aria-current={nested ? undefined : "page"} className={nested ? "" : "font-medium text-ink"}>{nested ? <Link href={page[0]} className="hover:text-ink">{page[1]}</Link> : page[1]}</li></>
              )}
              {nested && <><li aria-hidden>/</li><li aria-current="page" className="truncate font-medium text-ink">Rule simulator</li></>}
            </ol>
          </nav>
          <span className="hidden max-w-60 truncate text-xs text-subtle sm:block">{me.data.college}</span>
          <Notifications key={me.data.id} />
          <Profile me={me.data} />
        </div>
        <main id="content" key={me.data.id} className={`mx-auto w-full flex-1 p-4 md:p-6 ${focus ? "max-w-[1600px]" : "max-w-[1280px]"}`}>
          <Suspense fallback={<Skeleton />}>{children}</Suspense>
        </main>
      </div>
    </div>
  );
}
