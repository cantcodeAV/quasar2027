"use client";
import { PortalError } from "@/components/boundary";
export default function RootError({ reset }: { reset: () => void }) { return <main className="mx-auto max-w-xl p-6"><PortalError reset={reset} /></main>; }
