"use client";

import { ArrowRight, BookOpen, GraduationCap, Search, Shield, ShieldCheck, UserCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type ComponentType } from "react";
import { Logo } from "@/components/app-shell";
import { FormError, Spinner } from "@/components/ui";
import { useAction } from "@/lib/hooks";
import { personas, signIn } from "@/lib/session";

const roleIcons: Record<string, ComponentType<{ className?: string; "aria-hidden"?: boolean }>> = {
  tpo: ShieldCheck,
  student: GraduationCap,
  minor: Shield,
  recruiter: Search,
  faculty: BookOpen,
  college_b: UserCheck,
};

function Roles() {
  const router = useRouter();
  const next = useSearchParams().get("next");
  const { busy, error, run } = useAction();
  const [selected, setSelected] = useState<string>(personas[0]!.id);

  const activePersona = personas.find((p) => p.id === selected) ?? personas[0]!;

  const enter = (persona: (typeof personas)[number]) => {
    setSelected(persona.id);
    void run(async () => {
      await signIn(persona.id);
      const back = next && (next === persona.home || next.startsWith(`${persona.home}/`));
      router.push(back ? next : persona.home);
    });
  };

  return (
    <div className="mt-6">
      <FormError message={error} />
      <ul className="space-y-2">
        {personas.map((p) => {
          const isSelected = selected === p.id;
          const Icon = roleIcons[p.id] ?? UserCheck;
          return (
            <li key={p.id}>
              <button
                type="button"
                disabled={busy}
                onClick={() => setSelected(p.id)}
                onDoubleClick={() => enter(p)}
                className={`flex w-full items-center gap-3.5 rounded-xl border px-4 py-3 text-left transition-colors disabled:opacity-60 ${
                  isSelected
                    ? "border-brand bg-brand-soft/60 ring-1 ring-brand/25"
                    : "border-line bg-card hover:border-edge hover:bg-canvas"
                }`}
              >
                <span className={`grid size-5 shrink-0 place-items-center rounded-full border ${isSelected ? "border-brand bg-brand" : "border-edge bg-card"}`}>
                  {isSelected && <span className="size-2 rounded-full bg-white" />}
                </span>
                <Icon aria-hidden className={`size-4 shrink-0 ${isSelected ? "text-brand" : "text-muted"}`} />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium text-ink">{p.name}</span>
                  <span className="block truncate text-xs text-muted">{p.about}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      <button
        type="button"
        disabled={busy}
        onClick={() => enter(activePersona)}
        className="btn-primary mt-5 w-full justify-center py-2.5"
      >
        {busy ? <Spinner label="Signing in" /> : null}
        <span>Continue as {activePersona.name.split(":")[0]}</span>
        {!busy && <ArrowRight aria-hidden className="size-4" />}
      </button>
      <p className="mt-4 text-center text-xs text-subtle">
        DPDP-ready design · Audit-chained records · Isolated code sandbox
      </p>
    </div>
  );
}

export default function Login() {
  return (
    <div className="min-h-dvh bg-canvas lg:grid lg:grid-cols-12">
      {/* Left editorial engraving panel */}
      <aside className="paper-dots hidden flex-col justify-between border-r border-line bg-paper p-10 lg:col-span-7 lg:flex xl:p-14">
        <div className="flex items-center justify-between text-xs font-medium uppercase tracking-widest text-muted">
          <span>Placement ledger · Demo</span>
          <span>DPDP-2023 aligned</span>
        </div>

        <div className="my-auto py-8">
          <div className="mx-auto max-w-lg overflow-hidden rounded-xl border border-line bg-card p-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/brand-engraving.png"
              alt="VeriPlace verification seal, audit chain links, and blind discovery cards"
              className="h-auto w-full rounded-lg object-cover"
            />
          </div>
          <div className="mx-auto mt-8 max-w-lg text-center">
            <h2 className="text-2xl font-semibold tracking-tight text-ink xl:text-3xl">
              Campus placements, backed by proof.
            </h2>
            <p className="mt-2 text-sm text-muted">
              Students verify skills. Officers publish defensible rules. Recruiters discover talent blind.
            </p>
          </div>
        </div>

        <p className="text-center text-xs text-subtle">
          All people, scores, and outcomes in this workspace are synthetic.
        </p>
      </aside>

      {/* Right clean sign-in panel */}
      <main className="flex flex-col justify-center bg-card px-6 py-10 sm:px-12 lg:col-span-5 lg:px-10 xl:px-14">
        <div className="mx-auto w-full max-w-md">
          <Link href="/" className="inline-block"><Logo /></Link>
          <h1 className="mt-8 text-2xl font-semibold tracking-tight text-ink">Enter VeriPlace</h1>
          <p className="mt-1 text-sm text-muted">
            Choose a demo role to explore the placement ledger. You can switch role any time from the profile menu.
          </p>
          <Suspense><Roles /></Suspense>
        </div>
      </main>
    </div>
  );
}
