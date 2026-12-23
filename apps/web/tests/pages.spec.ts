import { expect, signIn, test } from "./helpers";

const portals: [RegExp, string[]][] = [
  [/T&P officer/, ["/tpo", "/tpo/drives", "/tpo/drives?view=calendar", "/tpo/students", "/tpo/approvals", "/tpo/approvals?tab=appeals", "/tpo/approvals?tab=accounts", "/tpo/audit", "/tpo/reports", "DRIVE"]],
  [/Student: Rahul/, ["/student", "/student/skills", "/student/drives", "/student/drives?tab=not-yet", "/student/verify", "/student/verify?skill=SQL", "/student/mock-drive", "/student/privacy"]],
  [/Recruiter/, ["/recruiter", "/recruiter/shortlist"]],
  [/Faculty mentor/, ["/faculty"]],
  [/another college/, ["/tpo", "/tpo/students"]],
];
const shots = process.env.SHOTS; // folder for screenshots, optional

for (const [role, paths] of portals) {
  test(`pages fit at every width: ${role.source}`, async ({ page }) => {
    await signIn(page, role);
    for (let path of paths) {
      if (path === "DRIVE") {
        await page.goto("/tpo/drives");
        path = (await page.getByRole("link", { name: "FinStack Systems" }).first().getAttribute("href"))!;
      }
      await page.goto(path);
      for (const width of [1440, 768, 375]) {
        await page.setViewportSize({ width, height: 900 });
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        await expect(page.getByRole("status", { name: "Loading" })).toHaveCount(0);
        const extra = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        expect(extra, `${path} at ${width}px`).toBeLessThanOrEqual(0);
        if (shots) await page.screenshot({ path: `${shots}/${role.source.slice(0, 7)}${path.replace(/[^a-z-]+/g, "_").slice(0, 34)}-${width}.png`, fullPage: true });
      }
    }
  });
}

test("landing and login fit at every width", async ({ page }) => {
  for (const path of ["/", "/login", "/signup"]) {
    for (const width of [1440, 768, 375]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      if (shots) await page.screenshot({ path: `${shots}/public${path.replace("/", "_")}-${width}.png`, fullPage: true });
    }
  }
});

test.describe("when things fail", () => {
  test.use({ allowHttpErrors: true });

  for (const [role, paths] of portals.slice(0, 4)) {
    test(`every page explains a failed request and can retry: ${role.source}`, async ({ page }) => {
      await signIn(page, role);
      let down = true;
      await page.route(/\/api\/(?!auth\/me|session)/, (route) =>
        down ? route.fulfill({ status: 502, json: { detail: "The VeriPlace server is not responding" } }) : route.continue());
      for (const path of paths.filter((p) => p !== "DRIVE")) {
        down = true;
        await page.goto(path);
        const alert = page.locator("main").getByRole("alert").first();
        await expect(alert, path).toContainText("not responding");
        down = false;
        await alert.getByRole("button", { name: "Retry" }).click();
        await expect(page.locator("main").getByText("not responding"), path).toHaveCount(0);
      }
    });
  }

  test("API stopped: every portal says so", async ({ page }) => {
    for (const path of ["/tpo", "/student/verify", "/recruiter", "/faculty"]) {
      await page.goto(`http://localhost:3101${path}`);
      await expect(page.getByText("The VeriPlace server is not responding")).toBeVisible();
      await expect(page.getByRole("button", { name: "Retry" })).toBeVisible();
    }
    await page.goto("http://localhost:3101/login");
    await page.getByRole("button", { name: /^Continue as/ }).click();
    await expect(page.getByText("The VeriPlace server is not responding")).toBeVisible();
  });

  test("a failed save keeps what was typed", async ({ page }) => {
    await signIn(page, /T&P officer/);
    await page.goto("/tpo/drives");
    await page.getByRole("button", { name: "Create drive" }).click();
    await page.getByLabel("Company").fill("Example Labs");
    await page.getByLabel("Role").fill("Analyst");
    await page.getByLabel("Pay (LPA)").fill("8");
    await page.getByLabel("Date").fill("2027-03-01");
    await page.route("**/api/drives", (route) => route.abort());
    await page.getByRole("dialog").getByRole("button", { name: "Create drive" }).click();
    await expect(page.getByRole("dialog").getByRole("alert")).toBeVisible();
    await expect(page.getByLabel("Company")).toHaveValue("Example Labs");
  });

  test("unknown pages offer a way home", async ({ page }) => {
    await page.goto("/nothing-here");
    await expect(page.getByRole("link", { name: "Go home" })).toBeVisible();
    await signIn(page, /T&P officer/);
    for (const path of ["/tpo/nothing-here", "/tpo/drives/00000000-0000-0000-0000-000000000000", "/tpo/drives/not-an-id"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
    }
  });
});
