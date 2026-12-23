import { test as base, expect, type Page } from "@playwright/test";

/** Every test fails if the page logs an error or throws. */
export const test = base.extend<{ allowHttpErrors: boolean; noErrors: void }>({
  allowHttpErrors: [false, { option: true }],
  noErrors: [
    async ({ page, allowHttpErrors }, use) => {
      const errors: string[] = [];
      page.on("pageerror", (e) => errors.push(String(e)));
      page.on("console", (m) => {
        if (m.type() !== "error") return;
        if (allowHttpErrors && m.text().startsWith("Failed to load resource")) return;
        errors.push(`${m.text()} (${m.location().url})`);
      });
      await use();
      expect(errors, "console errors").toEqual([]);
    },
    { auto: true },
  ],
});
export { expect };

export async function signIn(page: Page, role: RegExp) {
  await page.goto("/login");
  await page.getByRole("listitem").getByRole("button", { name: role }).click();
  await page.getByRole("button", { name: /^Continue as/ }).click();
  await page.waitForURL((url) => url.pathname !== "/login");
}
