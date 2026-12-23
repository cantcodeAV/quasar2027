import type { components } from "./api-types";

export type Schemas = components["schemas"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

function messageFrom(detail: unknown): string {
  if (typeof detail === "string") return detail;
  const first = Array.isArray(detail) ? detail[0] : null; // FastAPI validation errors
  if (first && typeof first.msg === "string") {
    const last = first.loc?.at(-1);
    const field = last === "body" ? "" : String(last ?? "").replaceAll("_", " "); // "body" is the whole form
    return `${field ? `${field}: ` : ""}${first.msg.replace(/^Value error, /, "")}`;
  }
  return "Something went wrong on the server";
}

export async function request<T>(
  path: string,
  init: { method?: "GET" | "POST" | "PUT" | "DELETE"; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: init.method ?? (init.body === undefined ? "GET" : "POST"),
      headers: init.body === undefined ? undefined : { "content-type": "application/json" },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      signal: init.signal,
    });
  } catch (error) {
    if (init.signal?.aborted) throw error;
    throw new ApiError(0, "Could not reach VeriPlace. Check your connection");
  }
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, messageFrom(data?.detail));
  return data as T;
}
