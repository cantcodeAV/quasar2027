"use client";

import { ArrowLeft, BookOpen, Building2, CheckCircle2, GraduationCap, Search, ShieldCheck, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Logo } from "@/components/app-shell";
import { Button, Field, FormError, Notice } from "@/components/ui";
import { request, type Schemas } from "@/lib/api";
import { useAction, useApi } from "@/lib/hooks";

type Role = Schemas["AccountRequestOut"]["role"];
type Input = {
  name: string; label: string; hint?: string; type?: "text" | "date" | "number" | "url" | "tel"; placeholder?: string;
  options?: [value: string, label: string][]; min?: number; max?: number; step?: number; maxLength?: number;
};

const branches: [string, string][] = [
  ["CSE", "Computer (CSE)"], ["IT", "Information Technology"], ["EXTC", "Electronics (EXTC)"], ["MECH", "Mechanical"], ["POLYTECHNIC", "Polytechnic"],
];
const employeeId: Input = { name: "employee_id", label: "Employee ID", hint: "As printed on your college ID card.", maxLength: 60 };
const year = new Date().getFullYear();

const roles: { id: Role; name: string; about: string; icon: LucideIcon; proofTitle: string; email: string; proof: Input[] }[] = [
  {
    id: "STUDENT", name: "Student", about: "Prove your skills and see which drives are open to you.", icon: GraduationCap,
    proofTitle: "Your college record", email: "Your college address if you have one.",
    proof: [
      { name: "roll_number", label: "Roll number", hint: "The office checks this against its records.", maxLength: 60 },
      { name: "branch", label: "Branch", options: branches },
      { name: "graduation_year", label: "Graduation year", type: "number", min: year - 1, max: year + 6 },
      { name: "date_of_birth", label: "Date of birth", type: "date", hint: "Under 18, a guardian must consent first." },
      { name: "cgpa", label: "CGPA", type: "number", min: 0, max: 10, step: 0.01 },
      { name: "active_backlogs", label: "Active backlogs", type: "number", min: 0, max: 60 },
      { name: "gender", label: "Gender", options: [["FEMALE", "Female"], ["MALE", "Male"], ["OTHER", "Other"]], hint: "Used to check that rules are fair." },
      { name: "category", label: "Category", options: ["OPEN", "OBC", "SC", "ST", "EWS"].map((c) => [c, c === "OPEN" ? "Open" : c]), hint: "Used to check that rules are fair." },
    ],
  },
  {
    id: "TPO_OFFICER", name: "T&P officer", about: "Set rules, check fairness and approve requests.", icon: ShieldCheck,
    proofTitle: "Proof that you are a T&P officer", email: "Must be your college address, not a personal one.",
    proof: [
      employeeId,
      { name: "designation", label: "Designation", placeholder: "Training and placement officer", maxLength: 120 },
      { name: "appointment_letter", label: "Appointment letter number", hint: "The reference on your T&P appointment letter.", maxLength: 60 },
      { name: "office_phone", label: "Placement office phone", type: "tel", hint: "Used to call and confirm." },
      { name: "college_page", label: "College web page that names you", type: "url", placeholder: "https://" },
    ],
  },
  {
    id: "FACULTY", name: "Faculty mentor", about: "Review student work and co-sign it.", icon: BookOpen,
    proofTitle: "Proof that you teach here", email: "Must be your college address, not a personal one.",
    proof: [
      employeeId,
      { name: "department", label: "Department", options: branches },
      { name: "designation", label: "Designation", placeholder: "Assistant professor", maxLength: 120 },
      { name: "college_page", label: "Your page on the college website", type: "url", placeholder: "https://" },
    ],
  },
  {
    id: "RECRUITER", name: "Recruiter", about: "Search verified skills without seeing names.", icon: Search,
    proofTitle: "Proof that you hire for this company", email: "Must be at your company website's domain.",
    proof: [
      { name: "company_name", label: "Company name", hint: "Exactly as it appears on the drive.", maxLength: 120 },
      { name: "designation", label: "Job title", placeholder: "Campus hiring lead", maxLength: 120 },
      { name: "company_website", label: "Company website", type: "url", placeholder: "https://" },
      { name: "profile_link", label: "Professional profile", type: "url", placeholder: "https://", hint: "LinkedIn or a company page that names you." },
    ],
  },
  {
    id: "COLLEGE_ADMIN", name: "College admin", about: "Run the placement workspace for a college.", icon: Building2,
    proofTitle: "Proof that you act for the college", email: "Must be your college address, not a personal one.",
    proof: [
      employeeId,
      { name: "designation", label: "Designation", placeholder: "Registrar", maxLength: 120 },
      { name: "aishe_code", label: "College AISHE code", placeholder: "C-12345", maxLength: 8 },
      { name: "authorisation_letter", label: "Authorisation letter number", hint: "From the principal or registrar.", maxLength: 60 },
    ],
  },
];

function ProofInput({ input }: { input: Input }) {
  return (
    <Field label={input.label} hint={input.hint}>
      {(id) => input.options ? (
        <select id={id} name={input.name} required defaultValue="" className="field">
          <option value="" disabled>Choose</option>
          {input.options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      ) : (
        <input
          id={id} name={input.name} required className="field" type={input.type ?? "text"} placeholder={input.placeholder}
          min={input.min} max={input.max} step={input.step} maxLength={input.maxLength}
        />
      )}
    </Field>
  );
}

function Details({ role, onSent }: { role: (typeof roles)[number]; onSent: (message: string) => void }) {
  const colleges = useApi<Schemas["CollegeOut"][]>("/auth/colleges");
  const { busy, error, run } = useAction();
  const [mismatch, setMismatch] = useState(false);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "");
    const different = text("password") !== text("repeat");
    setMismatch(different);
    if (different) return;
    const proof = Object.fromEntries(role.proof.map((p) => [p.name, p.type === "number" ? Number(text(p.name)) : text(p.name)]));
    void run(async () => {
      const out = await request<Schemas["Message"]>("/auth/register", {
        body: {
          college_id: text("college_id"), full_name: text("full_name"), email: text("email"), password: text("password"),
          proof: { role: role.id, ...proof },
        },
      });
      onSent(out.message);
    });
  };

  return (
    <form onSubmit={submit} className="mt-8 space-y-8">
      <fieldset>
        <legend className="mb-4 text-base font-semibold text-ink">{role.proofTitle}</legend>
        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2 [&>div]:mt-0">
          {role.proof.map((p) => <ProofInput key={p.name} input={p} />)}
        </div>
      </fieldset>
      <fieldset className="border-t border-line pt-6">
        <legend className="float-left mb-4 w-full text-base font-semibold text-ink">Your account</legend>
        <div className="clear-both grid gap-x-5 gap-y-4 sm:grid-cols-2 [&>div]:mt-0">
          <Field label={role.id === "RECRUITER" ? "College you hire from" : "College"} hint={colleges.error?.message}>
            {(id) => (
              <select id={id} name="college_id" required defaultValue="" className="field">
                <option value="" disabled>{colleges.loading ? "Loading" : "Choose"}</option>
                {colleges.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            )}
          </Field>
          <Field label="Full name">
            {(id) => <input id={id} name="full_name" required minLength={2} maxLength={120} autoComplete="name" className="field" />}
          </Field>
          <div className="sm:col-span-2">
            <Field label="Email" hint={role.email}>
              {(id) => <input id={id} name="email" type="email" required maxLength={254} autoComplete="email" className="field" />}
            </Field>
          </div>
          <Field label="Password" hint="At least 10 characters.">
            {(id) => <input id={id} name="password" type="password" required minLength={10} maxLength={128} autoComplete="new-password" className="field" />}
          </Field>
          <Field label="Repeat password">
            {(id) => <input id={id} name="repeat" type="password" required maxLength={128} autoComplete="new-password" className="field" />}
          </Field>
        </div>
      </fieldset>
      <div>
        <FormError message={mismatch ? "The two passwords are different" : error} />
        <Button primary busy={busy} type="submit" className="mt-3 w-full py-2.5">Send request</Button>
        <p className="mt-3 text-xs text-muted">
          The placement office of the college you choose sees these details and decides. You can log in once it approves.
        </p>
      </div>
    </form>
  );
}

export default function SignUp() {
  const [chosen, setChosen] = useState<Role>();
  const [sent, setSent] = useState<string>();
  const role = roles.find((r) => r.id === chosen);
  const done = useRef<HTMLHeadingElement>(null);
  useEffect(() => { if (sent) done.current?.focus(); }, [sent]);

  return (
    <div className="min-h-dvh bg-canvas">
      <div className="mx-auto max-w-3xl px-6 py-8">
        <header className="flex items-center justify-between">
          <Link href="/" aria-label="VeriPlace home"><Logo /></Link>
          <Link href="/login" className="btn-plain"><ArrowLeft aria-hidden className="size-4" /> Log in</Link>
        </header>
        <main className="card mt-8 sm:p-8">
          {sent ? (
            <div className="py-6 text-center">
              <CheckCircle2 aria-hidden className="mx-auto size-8 text-pass" />
              <h1 ref={done} tabIndex={-1} className="mt-3 text-2xl font-semibold text-ink outline-none">Request sent</h1>
              <p className="mx-auto mt-2 max-w-[52ch] text-muted">{sent}. Log in with your email and password after it approves you.</p>
              <Link href="/login" className="btn-primary mt-6">Go to log in</Link>
            </div>
          ) : (
            <>
              <h1 className="text-2xl font-semibold tracking-tight text-ink">Create an account</h1>
              <p className="mt-1 text-muted">Choose who you are. Each role proves it in a different way.</p>
              <fieldset className="mt-6">
                <legend className="sr-only">I am a</legend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {roles.map(({ id, name, about, icon: Icon }) => (
                    <label
                      key={id}
                      className={`flex cursor-pointer items-start gap-3 rounded-xl border px-4 py-3 transition-colors focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-brand ${
                        chosen === id ? "border-brand bg-brand-soft/60 ring-1 ring-brand/25" : "border-line bg-card hover:border-edge hover:bg-canvas"
                      }`}
                    >
                      <input type="radio" name="role" value={id} checked={chosen === id} onChange={() => setChosen(id)} className="sr-only" />
                      <Icon aria-hidden className={`mt-0.5 size-4 shrink-0 ${chosen === id ? "text-brand" : "text-muted"}`} />
                      <span className="min-w-0">
                        <span className="block text-sm font-medium text-ink">{name}</span>
                        <span className="block text-xs text-muted">{about}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
              {role ? <Details key={role.id} role={role} onSent={setSent} /> : <div className="mt-6"><Notice>Pick a role to see what you need to give.</Notice></div>}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
