// Full-flow QA that captures console output, page errors and failed requests.
// Any console.error / uncaught exception / 4xx-5xx that is NOT an expected auth probe is a finding.
export default async function run(page) {
  const consoleMessages = [];
  const pageErrors = [];
  const failedRequests = [];

  page.on("console", (message) => {
    if (["error", "warning"].includes(message.type())) {
      consoleMessages.push(`${message.type()}: ${message.text()}`);
    }
  });
  page.on("pageerror", (error) => pageErrors.push(String(error)));
  page.on("response", (response) => {
    if (response.status() >= 400) {
      failedRequests.push(`${response.status()} ${response.request().method()} ${new URL(response.url()).pathname}`);
    }
  });

  const created = `QA Probe ${Date.now().toString().slice(-5)}`;

  // 1. anonymous landing -> login page
  await page.waitForSelector("input[name=email]");

  // 2. sign in
  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click("button[type=submit]");
  await page.waitForURL("**/clients", { timeout: 30000 });
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });

  // 3. create a client
  await page.click("[data-testid=new-client]");
  await page.waitForSelector("[data-testid=client-drawer]");
  await page.fill('input[name="name"]', created);
  await page.fill('input[name="email"]', "probe@example.com");
  await page.click("[data-testid=client-save]");
  await page.waitForSelector("[data-testid=client-drawer]", { state: "detached", timeout: 30000 });

  // 4. delete it again (does the row disappear?)
  const row = page.locator("[data-testid=client-row]", { hasText: created }).first();
  await row.waitFor({ timeout: 30000 });
  await row.locator("[data-testid=client-delete]").click();
  await page.waitForSelector("[data-testid=confirm-delete]");
  await page.click("[data-testid=confirm-delete]");
  await page.waitForTimeout(1500);

  const rowStillVisible = await page
    .locator("[data-testid=client-row]", { hasText: created })
    .count();

  // 5. validation: submit an invalid client (bad currency via API-shaped payload is not possible in
  //    the UI, so probe an empty name instead)
  await page.click("[data-testid=new-client]");
  await page.waitForSelector("[data-testid=client-drawer]");
  const saveDisabledWithEmptyName = await page.locator("[data-testid=client-save]").isDisabled();
  await page.keyboard.press("Escape");
  await page.waitForSelector("[data-testid=client-drawer]", { state: "detached", timeout: 10000 });

  // 6. settings page round trip
  await page.click('a[href="/settings"]');
  await page.waitForSelector("[data-testid=settings-save]");
  await page.waitForTimeout(800);

  // 7. sign out
  await page.click("text=Sign out");
  await page.waitForSelector("input[name=email]", { timeout: 30000 });

  return {
    created,
    rowStillVisibleAfterDelete: rowStillVisible,
    saveDisabledWithEmptyName,
    consoleMessages,
    pageErrors,
    failedRequests,
  };
}
