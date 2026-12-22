"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ApiError, request } from "./api";

/** Send the user to sign in, remembering where they were. */
export function useLoginRedirect() {
  const router = useRouter();
  const pathname = usePathname();
  return useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) {
        router.replace(`/login?next=${encodeURIComponent(pathname)}`);
      }
    },
    [router, pathname],
  );
}

export type ApiState<T> = {
  data: T | undefined;
  error: ApiError | undefined;
  loading: boolean;
  reload: () => void;
  setData: (data: T) => void;
};

/** Load a path. A newer request always wins; pass null to wait. */
export function useApi<T>(path: string | null, body?: unknown): ApiState<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<ApiError>();
  const [loading, setLoading] = useState(path !== null);
  const [attempt, setAttempt] = useState(0);
  const redirect = useLoginRedirect();
  const payload = body === undefined ? undefined : JSON.stringify(body);

  useEffect(() => {
    if (path === null) return;
    const controller = new AbortController();
    setLoading(true);
    request<T>(path, {
      signal: controller.signal,
      body: payload === undefined ? undefined : JSON.parse(payload),
    })
      .then((result) => {
        if (controller.signal.aborted) return;
        setData(result);
        setError(undefined);
        setLoading(false);
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return;
        redirect(reason);
        setError(reason instanceof ApiError ? reason : new ApiError(0, "Something went wrong"));
        setLoading(false);
      });
    return () => controller.abort();
  }, [path, payload, attempt, redirect]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  return { data, error, loading, reload, setData };
}

/** Run one write at a time and keep its error for display. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const redirect = useLoginRedirect();
  const run = useCallback(
    async <T,>(work: () => Promise<T>): Promise<T | undefined> => {
      setBusy(true);
      setError(undefined);
      try {
        return await work();
      } catch (reason) {
        redirect(reason);
        setError(reason instanceof Error ? reason.message : "Something went wrong");
        return undefined;
      } finally {
        setBusy(false);
      }
    },
    [redirect],
  );
  return { busy, error, run, clear: useCallback(() => setError(undefined), []) };
}

/** Filter and tab state that lives in the URL, so Back and shared links work. */
export function useQuery<K extends string>(defaults: Record<K, string>) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const values = { ...defaults };
  for (const key of Object.keys(defaults) as K[]) values[key] = params.get(key) ?? defaults[key];
  const set = (changes: Partial<Record<K, string>>, push = false) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes) as [K, string][]) {
      if (value === defaults[key]) next.delete(key);
      else next.set(key, value);
    }
    const url = next.size ? `${pathname}?${next}` : pathname;
    if (push) router.push(url, { scroll: false });
    else router.replace(url, { scroll: false });
  };
  return [values, set] as const;
}

export function useDebounced<T>(value: T, ms = 300): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return settled;
}

/** Seconds left until a server deadline, corrected for a wrong device clock. */
export function useCountdown(deadline?: string, serverNow?: string): number | null {
  const [left, setLeft] = useState<number | null>(null);
  useEffect(() => {
    if (!deadline || !serverNow) return setLeft(null);
    const end = Date.now() + (Date.parse(deadline) - Date.parse(serverNow));
    const tick = () => setLeft(Math.max(0, Math.ceil((end - Date.now()) / 1000)));
    tick();
    const timer = setInterval(tick, 500);
    return () => clearInterval(timer);
  }, [deadline, serverNow]);
  return left;
}
