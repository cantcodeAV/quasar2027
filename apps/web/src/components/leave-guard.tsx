"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, Dialog } from "./ui";

/** Ask before a link, reload or tab close leaves a timed step. */
export function LeaveGuard({ active, children }: { active: boolean; children: React.ReactNode }) {
  const router = useRouter();
  const [target, setTarget] = useState<string>();
  useEffect(() => {
    if (!active) return;
    const unload = (event: BeforeUnloadEvent) => event.preventDefault();
    const click = (event: MouseEvent) => {
      const link = (event.target as Element).closest?.("a[href]") as HTMLAnchorElement | null;
      if (!link || link.target === "_blank" || link.origin !== location.origin || event.ctrlKey || event.metaKey || link.hash) return;
      event.preventDefault();
      event.stopPropagation();
      setTarget(link.pathname + link.search);
    };
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", click, true);
    return () => {
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", click, true);
    };
  }, [active]);
  return (
    <Dialog open={!!target} onClose={() => setTarget(undefined)} title="Leave this page?">
      <p className="text-muted">{children}</p>
      <div className="mt-6 flex justify-end gap-3">
        <Button onClick={() => { const to = target!; setTarget(undefined); router.push(to); }}>Leave</Button>
        <Button primary onClick={() => setTarget(undefined)}>Stay</Button>
      </div>
    </Dialog>
  );
}
