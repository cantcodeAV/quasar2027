import { cookies } from "next/headers";
import { API_URL, COOKIE, isCrossSite, unreachable } from "@/lib/server";

// The only sign-in routes that return no token.
const openAuth = ["me", "colleges", "register"];

type Context = { params: Promise<{ path: string[] }> };

/** Forward a browser call to the API, adding the token from the httpOnly cookie. */
async function forward(request: Request, { params }: Context) {
  const { path } = await params;
  // Sign-in must go through /api/session, which keeps the token out of the page.
  if (path[0] === "auth" && !openAuth.includes(path[1] ?? "")) {
    return Response.json({ detail: "Not found" }, { status: 404 });
  }
  const write = request.method !== "GET";
  if (write && isCrossSite(request)) return new Response(null, { status: 403 });
  const token = (await cookies()).get(COOKIE)?.value;
  const headers = new Headers();
  if (token) headers.set("authorization", `Bearer ${token}`);
  if (write) headers.set("content-type", "application/json");
  const target = `${API_URL}/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body: write ? await request.text() : undefined,
      cache: "no-store",
    });
    const out = new Headers({ "cache-control": "no-store" });
    for (const name of ["content-type", "content-disposition"]) {
      const value = upstream.headers.get(name);
      if (value) out.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers: out });
  } catch {
    return unreachable();
  }
}

export { forward as GET, forward as POST, forward as PUT };
