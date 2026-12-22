"use client";

import { Download } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { Button, FormError } from "./ui";

/** Download through fetch, so a failure shows a message instead of a broken page. */
export function DownloadButton({ path, filename, children, primary }: { path: string; filename: string; children: React.ReactNode; primary?: boolean }) {
  const { busy, error, run } = useAction();
  return (
    <div>
      <Button primary={primary} busy={busy} onClick={() => run(async () => {
        const response = await fetch(`/api${path}`).catch(() => { throw new ApiError(0, "Could not reach VeriPlace"); });
        if (!response.ok) throw new ApiError(response.status, "The file could not be created. Try again");
        const url = URL.createObjectURL(await response.blob());
        Object.assign(document.createElement("a"), { href: url, download: filename }).click();
        setTimeout(() => URL.revokeObjectURL(url), 10_000);
      })}>
        {!busy && <Download aria-hidden className="size-4" />}{children}
      </Button>
      <FormError message={error} />
    </div>
  );
}
