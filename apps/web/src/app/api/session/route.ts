import { cookies } from "next/headers";
import { API_URL, COOKIE, isCrossSite, unreachable } from "@/lib/server";

/** Sign in with a password or as a demo role. The token goes into an httpOnly cookie and is never shown to browser code. */
export async function POST(request: Request) {
  if (isCrossSite(request)) return new Response(null, { status: 403 });
  const body: unknown = await request.json().catch(() => null);
  const demo = typeof body === "object" && body !== null && "persona" in body;
  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/auth/${demo ? "demo-login" : "login"}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    return unreachable();
  }
  const data = await upstream.json().catch(() => ({ detail: "Unexpected server response" }));
  if (!upstream.ok) return Response.json(data, { status: upstream.status });
  (await cookies()).set(COOKIE, data.access_token, {
    httpOnly: true,
    sameSite: "lax",
    secure: new URL(request.url).protocol === "https:",
    path: "/",
    maxAge: data.expires_in,
  });
  return Response.json({ user: data.user });
}

export async function DELETE(request: Request) {
  if (isCrossSite(request)) return new Response(null, { status: 403 });
  (await cookies()).delete(COOKIE);
  return new Response(null, { status: 204 });
}
