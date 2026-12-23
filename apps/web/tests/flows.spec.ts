import { expect, signIn, test } from "./helpers";

test("officer: overview, drive, simulator, publish, audit", async ({ page }) => {
  await signIn(page, /T&P officer/);
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Drives" }).click();
  await page.getByRole("link", { name: "CloudNova" }).first().click();

  const qualified = page.getByTestId("qualified");
  await expect(qualified).toHaveText("30");
  await expect(page.getByTestId("fairness")).toContainText("Fail");
  await page.getByRole("slider").fill("6");
  await expect(qualified).not.toHaveText("30");
  await expect(page.getByRole("button", { name: "Publish rule" })).toBeEnabled();

  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page.getByText("Draft saved")).toBeVisible();
  await page.reload();
  await expect(page.getByRole("slider")).toHaveValue("6"); // the draft came back
  await expect(page.getByRole("button", { name: "Publish rule" })).toBeEnabled();

  await page.getByRole("button", { name: "Publish rule" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText(/\d+ students qualify/);
  const reason = dialog.getByLabel("Why publish without a fairness pass?");
  if (await reason.count()) await reason.fill("The role needs Docker in the first week.");
  await dialog.getByRole("button", { name: "Publish rule" }).click();
  await expect(page.getByText(/students were notified/)).toBeVisible();

  await page.getByRole("link", { name: "See it in the audit trail" }).click();
  await expect(page.getByRole("row", { name: /published/i }).first()).toBeVisible();
  await page.getByRole("button", { name: "Verify chain" }).click();
  await expect(page.getByText("Chain is intact")).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "CloudNova" })).toBeVisible();
});

test("student: closed drive, verify SQL, drive opens", async ({ page }) => {
  await signIn(page, /Rahul Sharma/);
  await expect(page.getByRole("heading", { name: "Rahul Sharma" })).toBeVisible();
  await page.goto("/student/drives?tab=not-yet");
  const finstack = page.locator("section").filter({ has: page.getByRole("heading", { name: "FinStack Systems" }) });
  await finstack.getByRole("link", { name: "Verify SQL" }).click();
  await page.getByRole("button", { name: "Start or resume" }).click();

  const task = (await page.getByText("Tables: customers").textContent())!;
  const pick = (pattern: RegExp) => pattern.exec(task)![1]!;
  const query = [
    "SELECT c.name, SUM(o.amount) AS total",
    "FROM customers c JOIN orders o ON o.customer_id = c.id",
    `WHERE c.city = '${pick(/is in (\w+)\./)}' AND o.status = 'PAID'`,
    "GROUP BY c.id, c.name",
    `HAVING COUNT(o.amount) >= ${pick(/at least (\d+) such/)} AND SUM(o.amount) >= ${pick(/total is at least (\d+)/)}`,
    "ORDER BY total DESC, c.id;",
  ].join("\n");

  // The untouched starter must not pass.
  await page.getByRole("button", { name: "Submit" }).click();
  await expect(page.getByText(/of 4 hidden tests passed/)).toBeVisible();
  await expect(page.getByText("4 submissions left")).toBeVisible();

  await page.getByRole("textbox", { name: "SQL code" }).click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText(query);
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();

  // Leaving asks first, and the saved code is still there afterwards.
  await page.getByRole("link", { name: "Skills" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Leave" }).click();
  await page.waitForURL("**/student/skills");
  await page.goto("/student/verify?skill=SQL");
  await page.getByRole("button", { name: "Start or resume" }).click();
  await expect(page.locator(".cm-content")).toContainText("HAVING COUNT");

  await page.getByRole("button", { name: "Run" }).click();
  await expect(page.getByText("Example: passed")).toBeVisible();
  await page.getByRole("button", { name: "Submit" }).click();
  await expect(page.getByRole("heading", { name: "Explain your code" })).toBeVisible();
  await page.getByRole("textbox").fill("It is needed.");
  await page.getByRole("button", { name: "Send answer" }).click();
  await expect(page.getByText(/Say a little more/)).toBeVisible();
  const card = page.locator("section").filter({ has: page.getByRole("heading", { name: "Explain your code" }) });
  const line = await card.locator("pre").first().textContent();
  await page.getByRole("textbox").fill(`The line ${line} decides what is in the result, so without it the report would show wrong rows or a wrong sequence.`);
  await page.getByRole("button", { name: "Send answer" }).click();
  await expect(page.getByRole("heading", { name: "SQL is verified" })).toBeVisible();

  await page.getByRole("link", { name: "View proof" }).click();
  await page.getByRole("button", { name: "Check signature" }).click();
  await expect(page.getByText("The signature is valid")).toBeVisible();
  await page.goto("/student/drives");
  await expect(page.getByRole("heading", { name: "FinStack Systems" })).toBeVisible();
});

test("recruiter: search, candidate, shortlist, feedback", async ({ page }) => {
  await signIn(page, /Recruiter/);
  await page.getByRole("button", { name: "SQL", exact: true }).click();
  await expect(page).toHaveURL(/skills=SQL/);
  const card = page.getByRole("listitem").filter({ has: page.getByRole("button", { name: "Shortlist" }) }).first();
  await expect(card).toContainText("SQL verified by");
  // Not everyone found meets the published rule, so work down the list as a recruiter would.
  let added = false;
  const names = await page.getByRole("button", { name: /^Candidate / }).allTextContents();
  for (const name of names.slice(0, 12)) {
    await page.getByRole("button", { name }).click();
    const drawer = page.getByRole("dialog");
    await drawer.getByRole("button", { name: "Shortlist" }).click();
    await expect(drawer.getByText(/Added to your shortlist|does not meet/)).toBeVisible();
    added = (await drawer.getByText("Added to your shortlist").count()) > 0;
    if (added) break;
    await drawer.getByRole("button", { name: "Close" }).click();
    await expect(drawer).toBeHidden();
  }
  expect(added).toBe(true);
  await page.getByRole("link", { name: "Open shortlist" }).click();
  await expect(page.getByRole("heading", { name: /^Candidate / }).first()).toBeVisible();
  await page.getByRole("switch", { name: "Blind mode" }).click();
  await expect(page.getByRole("link", { name: /@.*\.example/ }).first()).toBeVisible();
  await page.getByRole("button", { name: "Give feedback" }).first().click();
  await page.getByLabel("Outcome").selectOption("OFFERED");
  await page.getByRole("button", { name: "Send feedback" }).click();
  await expect(page.getByText("Feedback saved")).toBeVisible();
  await expect(page.getByText("Offered", { exact: true }).first()).toBeVisible();
});

test("under-18 student stays locked and is never tracked", async ({ page, context }) => {
  const scripts: string[] = [];
  page.on("request", (r) => { if (r.url().includes("typing")) scripts.push(r.url()); });
  await signIn(page, /under 18/);
  await expect(page.getByText("A parent or guardian needs to give consent first")).toBeVisible();
  await page.goto("/student/privacy");
  for (const control of await page.getByRole("switch").all()) await expect(control).toBeDisabled();
  const direct = await context.request.post("/api/verify/ast/start", { data: { skill: "SQL" } });
  expect(direct.status()).toBe(403);
  expect(scripts).toEqual([]);
});

test("student sends work, faculty co-signs it, student is told", async ({ page }) => {
  await signIn(page, /Rahul Sharma/);
  await page.goto("/student/verify?skill=CAD%20Modelling");
  await page.getByLabel("Link to your work").fill("https://example.com/bracket-drawing");
  await page.getByLabel("What you did").fill("Drew a mounting bracket and checked its tolerances.");
  await page.getByRole("button", { name: "Send to mentor" }).click();
  await expect(page.getByText("Sent to your mentor for co-sign")).toBeVisible();

  await signIn(page, /Faculty mentor/);
  await page.getByRole("button", { name: "Co-sign" }).click();
  await page.getByRole("dialog").getByLabel("Note").fill("Checked the drawing in the lab.");
  await page.getByRole("dialog").getByRole("button", { name: "Co-sign" }).click();
  await expect(page.getByText("CAD Modelling verified")).toBeVisible();

  await signIn(page, /Rahul Sharma/);
  await page.getByRole("button", { name: /Notifications/ }).click();
  await expect(page.getByRole("link", { name: /CAD/ })).toBeVisible();
});

test("session: the token stays out of the page and roles stay apart", async ({ page, context }) => {
  await signIn(page, /Rahul Sharma/);
  const cookie = (await context.cookies()).find((c) => c.name === "veriplace_session")!;
  expect(cookie.httpOnly).toBe(true);
  expect(await page.evaluate(() => document.cookie)).not.toContain("veriplace_session");
  const crossSite = await context.request.post("/api/notifications/read", { headers: { "sec-fetch-site": "cross-site" } });
  expect(crossSite.status()).toBe(403);
  await page.goto("/tpo");
  await expect(page.getByRole("heading", { name: "No access" })).toBeVisible();
});

test.describe("signed out", () => {
  test.use({ allowHttpErrors: true });
  test("goes to login and comes back to the same page", async ({ page }) => {
    await page.goto("/tpo/audit");
    await page.waitForURL("**/login?next=%2Ftpo%2Faudit");
    await page.getByRole("listitem").getByRole("button", { name: /T&P officer/ }).click();
    await page.getByRole("button", { name: /^Continue as/ }).click();
    await page.waitForURL("**/tpo/audit");
  });
});
