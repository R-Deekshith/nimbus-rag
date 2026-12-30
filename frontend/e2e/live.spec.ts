import { test, expect } from "@playwright/test";

test.describe.configure({ mode: "serial" });

test("live backend dashboard reports the copied SQLite and FAISS snapshot", async ({ page }) => {
  test.skip(process.env.NIMBUS_ENABLE_LIVE_API !== "true", "Opt in only when NIMBUS_API_TARGET points to a disposable isolated API.");
  await page.goto("/");
  await expect(page.getByText("Backend online")).toBeVisible();
  await expect(page.getByText("Documents tracked")).toBeVisible();
  await expect(page.getByText("Indexed documents", { exact: true })).toBeVisible();
  await expect(page.getByText("Knowledge chunks")).toBeVisible();
  await expect(page.getByText("Google Drive", { exact: true })).toBeVisible();
  await expect(page.getByText("llama3.2:3b").first()).toBeVisible();
});

test("real Ollama answer is rendered with its Drive PDF page citation", async ({ page }) => {
  test.skip(process.env.NIMBUS_ENABLE_LIVE_API !== "true", "Opt in only when NIMBUS_API_TARGET points to a disposable isolated API.");
  test.setTimeout(180000);
  await page.goto("/");
  const composer = page.getByRole("textbox", { name: "Ask Nimbus a question" });
  await composer.fill("What is the current refund window?");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByText(/10 days/i).first()).toBeVisible({ timeout: 150000 });
  await expect(page.getByText("Refund_Policy.pdf").first()).toBeVisible();
  await expect(page.getByText(/Page 1/).first()).toBeVisible();
});

test("real Google Drive sync updates only the isolated local snapshot and reports the result", async ({ page }) => {
  test.skip(process.env.NIMBUS_ENABLE_LIVE_API !== "true" || process.env.NIMBUS_ENABLE_LIVE_DRIVE_SYNC !== "true",
    "Requires explicit opt-in and a disposable SQLite/FAISS snapshot; never point this at production.");
  test.setTimeout(240000);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("button", { name: "Drive sync" }).click();
  await expect(page.getByRole("button", { name: "Sync Google Drive" })).toBeEnabled();
  await page.getByRole("button", { name: "Sync Google Drive" }).click();
  await expect(page.getByRole("dialog", { name: "Start Google Drive sync?" })).toBeVisible();
  await page.getByRole("button", { name: "Start sync" }).click();
  await expect(page.getByText("Synchronization response received")).toBeVisible({ timeout: 210000 });
  await expect(page.getByText(/Run .*gdrive/)).toBeVisible();
  await expect(page.getByText("Discovered", { exact: true })).toBeVisible();
});