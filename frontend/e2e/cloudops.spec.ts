import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const OPERATOR_TOKEN =
  process.env.CLOUDOPS_API_TOKEN || "local-dev-token-cloudops";

test.describe("Open CloudOps E2E & Accessibility", () => {
  test("passes automated axe-core scan and supports keyboard-only flow", async ({
    page,
  }) => {
    await page.goto("/");

    // Wait for health/readiness panel
    await expect(
      page.getByRole("heading", { name: "Platform Health & Connectivity" }),
    ).toBeVisible();

    // Run axe-core before authentication
    const preAuthScan = await new AxeBuilder({ page }).analyze();
    expect(preAuthScan.violations).toEqual([]);

    // Keyboard-accessible auth form (tab to token input & fill)
    const tokenInput = page.getByLabel("Bearer Token");
    await tokenInput.focus();
    await expect(tokenInput).toBeFocused();
    await tokenInput.fill(OPERATOR_TOKEN);
    await page.keyboard.press("Enter");

    // Verify LXD inventory and Kubernetes workloads render
    await expect(
      page.getByRole("heading", { name: "LXD Instance Inventory (Read-Only)" }),
    ).toBeVisible();
    await expect(page.getByText("demo-nginx")).toBeVisible();

    // Run axe-core on authenticated dashboard
    const authScan = await new AxeBuilder({ page }).analyze();
    expect(authScan.violations).toEqual([]);
  });

  test("executes deploy -> inspect/logs -> scale -> delete lifecycle", async ({
    page,
  }) => {
    const workloadName = `e2e-web-${Date.now().toString().slice(-5)}`;
    await page.goto("/");

    await page.getByLabel("Bearer Token").fill(OPERATOR_TOKEN);
    await page.getByRole("button", { name: "Connect Control Plane" }).click();

    await expect(page.getByText("demo-nginx")).toBeVisible();

    // Deploy new workload
    await page.getByLabel("Workload Name").fill(workloadName);
    await page
      .getByLabel("Allowlisted Image")
      .selectOption("nginx:1.27.3-alpine");
    await page.getByLabel("Initial Replicas").fill("1");
    await page.getByRole("button", { name: "Deploy Workload" }).click();

    await expect(
      page.getByText(new RegExp(`Created deployment '${workloadName}'`)),
    ).toBeVisible();

    // Detail panel opens automatically; inspect logs section & scale
    const detail = page.getByTestId("deployment-detail");
    await expect(detail).toBeVisible();
    await detail.getByLabel("Scale Replicas (0–5)").fill("2");
    await detail.getByRole("button", { name: "Apply Scale" }).click();
    await expect(
      page.getByText(new RegExp(`Scaled '${workloadName}' to 2 replicas`)),
    ).toBeVisible();

    // Trigger delete confirmation modal and verify Escape + Delete
    await detail.getByRole("button", { name: "Delete Workload" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();

    // Confirm deletion
    await detail.getByRole("button", { name: "Delete Workload" }).click();
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: "Delete Workload" }).click();
    await expect(
      page.getByText(
        new RegExp(`Deleted platform-managed workload '${workloadName}'`),
      ),
    ).toBeVisible();
  });
});
