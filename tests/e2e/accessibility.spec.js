import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("workspace has no WCAG 2.1 A/AA or 2.2 AA axe violations", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("main")).toHaveCount(1);
  await expect(page.getByRole("main")).toBeVisible();
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(results.violations).toEqual([]);
});

test("skip link is the first tab stop and moves focus to main", async ({ page }) => {
  await page.goto("/");
  const skip = page.getByRole("link", { name: "Skip to main content" });
  await page.keyboard.press("Tab");
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
});

test("workspace controls expose accessible names", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("group", { name: "Upload original image file" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Add multipage documents to batch queue" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose batch documents" })).toBeVisible();
  const uploaderHeaders = page.locator(".q-uploader__header");
  await expect(uploaderHeaders).toHaveCount(3);
  for (const header of await uploaderHeaders.all()) {
    await expect(header).toBeHidden();
  }
  await page.getByText("Persistent project and revision history").click();
  await expect(page.getByRole("group", { name: "Load tactile project archive" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose project archive" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose image file" })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Initial instructions" })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Refinement instructions" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Generate new SVG (LLM)" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Run SlimSAM Conversion" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Refine current SVG" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Download SVG" })).toBeDisabled();
});

test("upload picker can be activated from the keyboard", async ({ page }) => {
  await page.goto("/");
  const picker = page.getByRole("button", { name: "Choose image file" }).first();
  const fileChooser = page.waitForEvent("filechooser");
  await picker.focus();
  await page.keyboard.press("Enter");
  await fileChooser;
});
