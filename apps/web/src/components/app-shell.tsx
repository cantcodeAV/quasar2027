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

function Popover({ label, icon, badge, children }: { label: string; icon: ReactNode; badge?: number; children: (close: () => void) => ReactNode }) {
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
      <button type="button" aria-expanded={open} aria-label={badge ? `${label}, ${badge} unread` : label} onClick={() => setOpen(!open)} className="relative rounded-lg p-2.5 text-muted hover:bg-line hover:text-ink">
        {icon}
        {!!badge && <span aria-hidden className="absolute right-1 top-1 grid min-w-4 place-items-center rounded-full bg-info px-1 text-[10px] font-semibold text-canvas">{badge}</span>}
      </button>
      {open && <div className="absolute right-0 z-30 mt-2 w-[min(20rem,calc(100vw-2rem))] rounded-xl border border-edge bg-card p-4">{children(() => setOpen(false))}</div>}
    </div>
  );
}

function Notifications() {
  const state = useApi<Schemas["NotificationOut"][]>("/notifications");
  const items = state.data ?? [];
  const unread = items.filter((n) => !n.read_at).length;
  const { run } = useAction();
  return (
    <Popover label="Notifications" badge={unread} icon={<Bell className="size-5" />}>
      {(close) => (
        <>
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Notifications</h2>
            {unread > 0 && <button type="button" className="link" onClick={() => run(async () => { await request("/notifications/read", { method: "POST" }); state.reload(); })}>Mark all read</button>}
          </div>
          {state.error ? <p className="mt-3 text-muted">{state.error.message}</p> : !items.length && <p className="mt-3 text-muted">Nothing new.</p>}
          <ul className="mt-3 max-h-80 space-y-3 overflow-y-auto">
            {items.map((n) => (
              <li key={n.id}>
                <Link href={n.link} onClick={close} className="block rounded-lg p-2 hover:bg-line">
                  <span className={n.read_at ? "" : "font-semibold"}>{n.title}</span>
                  <span className="block text-muted">{n.body}</span>
                  <span className="block text-xs text-muted">{formatTime(n.created_at)}</span>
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
    <Popover label="Profile" icon={<UserRound className="size-5" />}>
      {(close) => (
        <>
          <p className="font-semibold">{me.full_name}</p>
          <p className="text-muted">{words(me.role)}{me.company_name && `, ${me.company_name}`}</p>
          {me.demo_mode && (
            <div className="mt-4 border-t border-line pt-3">
              <p className="mb-1 flex items-center gap-2 text-muted">Switch demo role {busy && <Spinner />}</p>
              {personas.map((p) => (
                <button key={p.id} type="button" disabled={busy} className="block w-full rounded-lg px-2 py-2 text-left hover:bg-line disabled:opacity-60"
                  onClick={() => run(async () => { await signIn(p.id); close(); router.push(p.home); router.refresh(); })}>
                  {p.name}
                </button>
              ))}
              {error && <p role="alert" className="text-[#F87171]">{error}</p>}
            </div>
          )}
          <button type="button" className="btn-plain mt-3 w-full" onClick={() => run(async () => { await fetch("/api/session", { method: "DELETE" }); router.push("/"); })}>Sign out</button>
        </>
      )}
    </Popover>
  );
}

function Nav({ items, current, compact }: { items: NavItem[]; current: string; compact?: boolean }) {
  return (
    <nav aria-label="Main" className="space-y-1">
      {items.map(([href, label, Icon], i) => {
        const active = i === 0 ? current === href : current.startsWith(href);
        return (
          <Link key={href} href={href} aria-current={active ? "page" : undefined} title={label}
            className={`flex min-h-10 items-center gap-3 rounded-lg px-3 py-2 ${compact ? "justify-center lg:justify-start" : ""} ${active ? "bg-brand/10 font-medium text-brand" : "text-muted hover:bg-line hover:text-ink"}`}>
            <Icon aria-hidden className="size-5 shrink-0" />
            <span className={compact ? "sr-only lg:not-sr-only" : ""}>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}

export function Logo() {
  return <span className="flex items-center gap-2 text-base font-semibold"><Link2 aria-hidden className="size-5 text-brand" /> VeriPlace</span>;
}

export function AppShell({ portal, children }: { portal: Portal; children: ReactNode }) {
  const pathname = usePathname();
  const [drawer, setDrawer] = useState(false);
  const me = useApi<Schemas["MeOut"]>("/auth/me");
  const { nav, roles } = portals[portal];
  const reload = me.reload;
  useEffect(() => { setDrawer(false); }, [pathname]);
  useEffect(() => { reload(); }, [portal, reload]); // the demo role may have changed

  if (me.error && me.error.status !== 401) return <main className="mx-auto max-w-xl p-6 pt-24"><ErrorState message={me.error.message} retry={me.reload} /></main>;
  if (!me.data) return <main className="mx-auto max-w-7xl p-6"><Skeleton /></main>;
  if (!roles.includes(me.data.role)) {
    if (me.loading) return <main className="mx-auto max-w-7xl p-6"><Skeleton /></main>;
    return <main className="p-6 pt-24"><NoAccess>This area is for the {portalName[portal].toLowerCase()} role. You are signed in as {me.data.full_name}.</NoAccess></main>;
  }

  const focus = pathname.startsWith("/student/verify"); // the sandbox uses the full width
  const page = nav.find(([href], i) => (i === 0 ? pathname === href : pathname.startsWith(href)));
  const nested = page && pathname !== page[0];
  return (
    <div className="flex min-h-dvh">
      <a href="#content" className="btn-primary sr-only z-50 focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
      {!focus && (
        <aside className="sticky top-0 hidden h-dvh w-[72px] shrink-0 border-r border-line bg-card p-3 md:block lg:w-60">
          <Link href={nav[0]![0]} aria-label="VeriPlace home" className="mb-6 flex h-10 items-center overflow-hidden px-3"><Logo /></Link>
          <Nav items={nav} current={pathname} compact />
        </aside>
      )}
      {drawer && (
        <div className="fixed inset-0 z-40 md:hidden">
          <button type="button" aria-label="Close menu" className="absolute inset-0 bg-black/70" onClick={() => setDrawer(false)} />
          <aside className="relative h-full w-64 border-r border-line bg-card p-4">
            <div className="mb-6 flex items-center justify-between"><Logo /><button type="button" aria-label="Close" onClick={() => setDrawer(false)} className="p-2 text-muted"><X className="size-5" /></button></div>
            <Nav items={nav} current={pathname} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-20 flex h-16 items-center gap-2 border-b border-line bg-canvas px-4 md:px-6">
          {!focus && <button type="button" aria-label="Open menu" onClick={() => setDrawer(true)} className="-ml-2 p-2 text-muted md:hidden"><Menu className="size-5" /></button>}
          <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
            <ol className="flex items-center gap-2 truncate text-muted">
              <li><Link href={nav[0]![0]} className="hover:text-ink">{portalName[portal]}</Link></li>
              {focus ? <><li aria-hidden>/</li><li><Link href="/student/skills" className="hover:text-ink">Skills</Link></li><li aria-hidden>/</li><li aria-current="page" className="text-ink">Verify</li></>
                : page && pathname !== nav[0]![0] && <><li aria-hidden>/</li><li aria-current={nested ? undefined : "page"} className={nested ? "" : "text-ink"}>{nested ? <Link href={page[0]} className="hover:text-ink">{page[1]}</Link> : page[1]}</li></>}
              {nested && <><li aria-hidden>/</li><li aria-current="page" className="truncate text-ink">Rule simulator</li></>}
            </ol>
          </nav>
          <span className="hidden max-w-60 truncate text-muted sm:block">{me.data.college}</span>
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
