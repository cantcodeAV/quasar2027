"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Logo } from "@/components/app-shell";
import { FormError, Spinner } from "@/components/ui";
import { useAction } from "@/lib/hooks";
import { personas, signIn } from "@/lib/session";

function Roles() {
  const router = useRouter();
  const next = useSearchParams().get("next");
  const { busy, error, run } = useAction();
  const [chosen, setChosen] = useState<string>();
  const enter = (persona: (typeof personas)[number]) => {
    setChosen(persona.id);
    void run(async () => {
      await signIn(persona.id);
      // Return to the page they came from, but only inside the chosen role's own area.
      const back = next && (next === persona.home || next.startsWith(`${persona.home}/`));
      router.push(back ? next : persona.home);
    });
  };
  return (
    <>
      <FormError message={error} />
      <ul className="mt-6 divide-y divide-line rounded-xl border border-line bg-card">
        {personas.map((p) => (
          <li key={p.id}>
            <button type="button" disabled={busy} onClick={() => enter(p)} className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left hover:bg-line/50 disabled:opacity-60">
              <span><span className="block font-medium">{p.name}</span><span className="text-muted">{p.about}</span></span>
              {busy && chosen === p.id && <Spinner label="Signing in" />}
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

export default function Login() {
  return (
    <main className="mx-auto max-w-2xl p-6 pt-12">
      <Link href="/" className="inline-block"><Logo /></Link>
      <h1 className="mt-10 text-2xl font-semibold">Choose a demo role</h1>
      <p className="mt-1 text-muted">All people and records are synthetic. You can switch role at any time from the profile menu.</p>
      <Suspense><Roles /></Suspense>
    </main>
  );
}
