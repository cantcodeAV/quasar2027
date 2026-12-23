import { expect, signIn, test } from "./helpers";

test.use({ allowHttpErrors: true }); // a refused log-in is a 401 or 403

const password = "a long test passphrase";

test("T&P officer: create account, wait, get approved, log in", async ({ page }) => {
  const email = `officer${Date.now()}@college.example`;
  const logIn = async () => {
    await page.goto("/login");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: "Log in" }).click();
  };

  await page.goto("/login");
  await page.getByRole("link", { name: "Create account" }).click();
  await page.waitForURL("**/signup");
  await page.getByText("T&P officer", { exact: true }).click();
  await page.getByLabel("Employee ID").fill("EMP-42");
  await page.getByLabel("Designation").fill("Placement officer");
  await page.getByLabel("Appointment letter number").fill("TPO/2026/14");
  await page.getByLabel("Placement office phone").fill("+91 22 5550 1234");
  await page.getByLabel("College web page that names you").fill("https://college.example/placement");
  await page.getByLabel("College", { exact: true }).selectOption({ label: "VPPCOE & VA, Mumbai" });
  await page.getByLabel("Full name").fill("Asha Newcomer");
  await page.getByLabel("Email").fill("asha@gmail.com");
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByLabel("Repeat password").fill("something else");
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByText("The two passwords are different")).toBeVisible();
  await page.getByLabel("Repeat password").fill(password);
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByText(/Use your college email address/)).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.getByRole("heading", { name: "Request sent" })).toBeVisible();

  await logIn();
  await expect(page.getByText(/waiting for approval/)).toBeVisible();

  await signIn(page, /T&P officer/);
  await page.goto("/tpo/approvals?tab=accounts");
  const card = page.locator("section").filter({ hasText: email });
  await expect(card).toContainText("TPO/2026/14");
  await card.getByRole("button", { name: "Approve account" }).click();
  await page.getByRole("dialog").getByLabel("Note").fill("Called the office.");
  await page.getByRole("dialog").getByRole("button", { name: "Approve account" }).click();
  await expect(page.getByText("Asha Newcomer's account was approved")).toBeVisible();

  await logIn();
  await page.waitForURL("**/tpo");
  await page.getByRole("button", { name: "Profile" }).click();
  await expect(page.getByText("Asha Newcomer").first()).toBeVisible();
  await expect(page.getByText("Switch demo role")).toHaveCount(0);
});

test("every role is asked for different proof", async ({ page }) => {
  await page.goto("/signup");
  for (const [role, field] of [
    ["Student", "Roll number"], ["T&P officer", "Appointment letter number"], ["Faculty mentor", "Department"],
    ["Recruiter", "Company website"], ["College admin", "College AISHE code"],
  ] as const) {
    await page.getByText(role, { exact: true }).click();
    await expect(page.getByLabel(field)).toBeVisible();
    await expect(page.getByRole("button", { name: "Send request" })).toBeVisible();
  }
});

test("a wrong password says so and stays on the page", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("nobody@college.example");
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByText("The email or password is not right")).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});
