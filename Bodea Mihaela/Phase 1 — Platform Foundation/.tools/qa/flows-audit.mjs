// Walks the UI paths the main E2E script does not: registration, validation errors, accountant
// read-only mode, and pagination. Reports console errors / page errors / failed requests.
export default async function run(page) {
  const consoleMessages = [];
  const pageErrors = [];
  const failedRequests = [];
  page.on("console", (m) => {
    if (["error", "warning"].includes(m.type())) consoleMessages.push(`${m.type()}: ${m.text()}`);
  });
  page.on("pageerror", (e) => pageErrors.push(String(e)));
  page.on("response", (r) => {
    if (r.status() >= 400) {
      failedRequests.push(`${r.status()} ${r.request().method()} ${new URL(r.url()).pathname}`);
    }
  });

  const seen = {};
  const stamp = Date.now().toString().slice(-6);

  // ---- 1. registration: validation + success ------------------------------------------
  await page.goto("http://127.0.0.1:3000/register");
  await page.waitForSelector("input[name=email]");

  // short password must be blocked before any request
  await page.fill("input[name=full_name]", "QA User");
  await page.fill("input[name=email]", `qa${stamp}@example.com`);
  await page.fill("input[name=business_name]", `QA Studio ${stamp}`);
  await page.fill("input[name=password]", "short");
  await page.click("button[type=submit]");
  await page.waitForTimeout(600);
  seen.shortPasswordBlocked = (await page.locator("input[name=email]").count()) === 1;
  seen.stillOnRegister = new URL(page.url()).pathname;

  // now a valid password
  await page.fill("input[name=password]", "qa-password-1234");
  await page.click("button[type=submit]");
  await page.waitForURL("**/clients", { timeout: 30000 });
  seen.registeredWorkspace = await page.textContent("[data-testid=workspace-name]");
  seen.emptyState = await page.locator("td.empty").innerText();
  seen.role = await page.textContent("[data-testid=role-badge]");

  // ---- 2. duplicate email shows a 409 message -----------------------------------------
  await page.click("text=Sign out");
  await page.waitForSelector("input[name=email]");
  await page.goto("http://127.0.0.1:3000/register");
  await page.waitForSelector("input[name=email]");
  await page.fill("input[name=full_name]", "QA User");
  await page.fill("input[name=email]", `qa${stamp}@example.com`);
  await page.fill("input[name=business_name]", "Dup Studio");
  await page.fill("input[name=password]", "qa-password-1234");
  await page.click("button[type=submit]");
  await page.waitForSelector("[data-testid=register-error]", { timeout: 20000 });
  seen.duplicateEmailMessage = await page.textContent("[data-testid=register-error]");

  // ---- 3. login as the demo owner, check pagination ------------------------------------
  await page.goto("http://127.0.0.1:3000/login");
  await page.waitForSelector("input[name=email]");
  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click("button[type=submit]");
  await page.waitForURL("**/clients", { timeout: 30000 });
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });
  const before = await page.locator("[data-testid=client-row]").count();
  const loadMore = page.locator("button", { hasText: "Load more" });
  const hasLoadMore = await loadMore.count();
  if (hasLoadMore) {
    await loadMore.first().click();
    await page.waitForFunction(
      (n) => document.querySelectorAll("[data-testid=client-row]").length > n,
      before,
      { timeout: 20000 },
    );
  }
  seen.pagination = {
    before,
    hasLoadMore: hasLoadMore > 0,
    after: await page.locator("[data-testid=client-row]").count(),
  };

  // ---- 4. "include deleted" toggle ------------------------------------------------------
  const toggle = page.locator('input[type=checkbox]').first();
  if (await toggle.count()) {
    await toggle.check();
    await page.waitForTimeout(1200);
    seen.includesDeleted = await page.locator("[data-testid=client-row]").count();
    await toggle.uncheck();
    await page.waitForTimeout(800);
  }

  // ---- 5. unknown route redirects -------------------------------------------------------
  await page.goto("http://127.0.0.1:3000/does-not-exist");
  await page.waitForSelector("[data-testid=client-row]", { timeout: 20000 });
  seen.unknownRouteRedirect = new URL(page.url()).pathname;

  return {
    ...seen,
    consoleMessages,
    pageErrors,
    failedRequests,
  };
}
