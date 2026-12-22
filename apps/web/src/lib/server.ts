import "server-only";

export const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000/api/v1";
export const COOKIE = "veriplace_session";

/** Refuse writes that another website's page asked the browser to send. */
export function isCrossSite(request: Request): boolean {
  const site = request.headers.get("sec-fetch-site");
  return site !== null && site !== "same-origin" && site !== "none";
}

export const unreachable = () =>
  Response.json({ detail: "The VeriPlace server is not responding" }, { status: 502 });
