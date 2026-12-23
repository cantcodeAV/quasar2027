import type { Schemas } from "./api";
import { ApiError } from "./api";

export type Persona = Schemas["DemoPersona"];
export const personas: { id: Persona; name: string; about: string; home: string }[] = [
  { id: "TPO_OFFICER", name: "T&P officer", about: "Set rules, check fairness and approve what the agents propose.", home: "/tpo" },
  { id: "STUDENT", name: "Student: Rahul Sharma", about: "See why a drive is closed to you, prove a skill and open it.", home: "/student" },
  { id: "STUDENT_MINOR", name: "Student under 18: Aarav Kulkarni", about: "See what stays locked until a guardian consents.", home: "/student" },
  { id: "RECRUITER", name: "Recruiter: FinStack Systems", about: "Search verified skills without seeing who the student is.", home: "/recruiter" },
  { id: "FACULTY", name: "Faculty mentor", about: "Review student work and co-sign it.", home: "/faculty" },
  { id: "TENANT_B_ADMIN", name: "Admin of another college", about: "Confirm that none of the first college's data is visible.", home: "/tpo" },
];

/** Where each kind of account starts. */
export const homes: Record<string, string> = {
  STUDENT: "/student", TPO_OFFICER: "/tpo", COLLEGE_ADMIN: "/tpo", RECRUITER: "/recruiter", FACULTY: "/faculty",
};

export async function logIn(email: string, password: string): Promise<Schemas["UserOut"]> {
  const response = await fetch("/api/session", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await response.json().catch(() => null);
  if (response.ok) return data.user;
  // Not an ApiError: a wrong password must not count as an expired session, which would redirect.
  throw new Error(typeof data?.detail === "string" ? data.detail : "Check your email and password");
}

export async function signIn(persona: Persona): Promise<void> {
  const response = await fetch("/api/session", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ persona }),
  });
  if (response.ok) return;
  const data = await response.json().catch(() => null);
  throw new ApiError(response.status, response.status === 404 ? "Demo sign-in is turned off on this server" : (data?.detail ?? "Sign-in failed"));
}
