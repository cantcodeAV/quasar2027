"use client";

import Link from "next/link";
import { ErrorState } from "./ui";

export function PortalError({ reset }: { reset: () => void }) {
  return <ErrorState message="This page could not be shown" retry={reset} />;
}

export function NotFoundCard({ home }: { home: string }) {
  return (
    <div className="card mx-auto mt-12 max-w-xl text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="mt-2 text-muted">The link may be old, or the item may have been removed.</p>
      <Link href={home} className="btn-primary mt-6">Go home</Link>
    </div>
  );
}
