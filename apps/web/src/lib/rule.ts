/** Converts between the simulator form and the JSON-Logic rule the server evaluates. */
export const BRANCHES = ["CSE", "IT", "EXTC", "MECH", "POLYTECHNIC"];
export const TIERS = ["NONE", "STANDARD", "DREAM", "SUPER_DREAM"] as const;
export type Tier = (typeof TIERS)[number];

export type RuleForm = {
  cgpa: number;
  backlogs: number | null; // null means no limit
  branches: string[]; // empty means every branch
  skills: string[];
  maxOffers: number;
  upgradeFrom: Tier[];
  multiplier: number;
  extra: Record<string, unknown>[]; // clauses this form cannot edit, kept as they are
};

type Clause = Record<string, unknown[]>;
const isVar = (value: unknown, name: string) =>
  typeof value === "object" && value !== null && (value as { var?: string }).var === name;

export function toRule(form: RuleForm): Record<string, unknown> {
  const and: Record<string, unknown>[] = [{ ">=": [{ var: "cgpa" }, form.cgpa] }];
  if (form.backlogs !== null) and.push({ "<=": [{ var: "active_backlogs" }, form.backlogs] });
  if (form.branches.length) and.push({ in: [{ var: "branch" }, form.branches] });
  for (const skill of form.skills) and.push({ in: [skill, { var: "verified_skills" }] });
  return { and: [...and, ...form.extra] };
}

export function toForm(rule?: Record<string, unknown>, policy?: Record<string, unknown>): RuleForm {
  const form: RuleForm = {
    cgpa: 0, backlogs: null, branches: [], skills: [], extra: [],
    maxOffers: Number(policy?.max_total_offers ?? 2),
    upgradeFrom: (policy?.allow_upgrade_from_tiers as Tier[] | undefined) ?? ["NONE"],
    multiplier: Number(policy?.min_ctc_upgrade_multiplier ?? 1.5),
  };
  if (!rule) return form;
  const clauses = Array.isArray(rule.and) ? (rule.and as Clause[]) : [rule as Clause];
  for (const clause of clauses) {
    const [a, b] = clause[">="] ?? clause["<="] ?? clause.in ?? [];
    if (clause[">="] && isVar(a, "cgpa")) form.cgpa = Number(b);
    else if (clause["<="] && isVar(a, "active_backlogs")) form.backlogs = Number(b);
    else if (clause.in && isVar(a, "branch")) form.branches = b as string[];
    else if (clause.in && isVar(b, "verified_skills")) form.skills.push(String(a));
    else form.extra.push(clause);
  }
  return form;
}
