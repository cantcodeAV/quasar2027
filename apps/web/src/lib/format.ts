const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" });
const time = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" });

export const formatDate = (value: string) => day.format(new Date(value));
export const formatTime = (value: string) => time.format(new Date(value));
export const percent = (share: number) => `${Math.round(share * 100)}%`;
export const clock = (seconds: number) =>
  `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;

const special: Record<string, string> = {
  SUPER_DREAM: "Super-Dream", AST_MUTATION: "Code challenge", AST_REVIEW_FLAG: "Submission review",
  FACULTY_COSIGN: "Mentor co-sign", HITL: "Approval", INSUFFICIENT_DATA: "Insufficient data",
  NO_ONE_QUALIFIES: "No one qualifies", TPO_OFFICER: "T&P officer", CLAIMED: "Claimed",
};
/** EVIDENCE_LINKED becomes "Evidence linked". */
export const words = (code: string) =>
  special[code] ?? code.charAt(0) + code.slice(1).toLowerCase().replaceAll("_", " ");

type MockScores = { aptitude_score: number | null; machine_test_score: number | null; ai_interview_score: number | null };
const outOf = (score: number | null, max: number) => (score === null ? "Not graded" : `${score} of ${max}`);
export const mockRounds = (m: MockScores): [string, string][] => [
  ["Aptitude", outOf(m.aptitude_score, 30)],
  ["Machine test", outOf(m.machine_test_score, 20)],
  ["Interview", outOf(m.ai_interview_score, 50)],
];
