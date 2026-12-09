// End-to-end UI check against the running stack (API :8000, Vite :3000, PostgreSQL).
// node <skill>/browser.mjs http://127.0.0.1:3000/login --script ./phase1-e2e.mjs
import { join } from "node:path";

async function shot(page, name) {
  const path = join(".", `shot-${name}.png`);
  await page.screenshot({ path, fullPage: true });
  return path;
}

export default async function run(page) {
  const seen = {};
  const created = `QA Client ${Date.now().toString().slice(-6)}`;

  // ---- 1. sign in with the seeded demo account ------------------------------------------
  await page.waitForSelector("input[name=email]");
  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click("button[type=submit]");

  // Navigation is driven by the login response: wait for the URL, then for rows to paint.
  await page.waitForURL("**/clients", { timeout: 30000 });
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });
  await page.waitForLoadState("networkidle").catch(() => {});

  seen.workspace = await page.textContent("[data-testid=workspace-name]");
  seen.role = await page.textContent("[data-testid=role-badge]");
  seen.rowsAfterSeed = await page.locator("[data-testid=client-row]").count();
  seen.totalRows = seen.rowsAfterSeed;
  seen.countLabel = await page.textContent("[data-testid=client-count]");
  seen.firstRow = (await page.locator("[data-testid=client-row]").first().innerText()).replace(/\s+/g, " ");
  await shot(page, "1-clients");

  // ---- 2. create a client through the drawer --------------------------------------------
  await page.click("[data-testid=new-client]");
  await page.waitForSelector("[data-testid=client-drawer]");
  await page.fill('input[name="name"]', created);
  await page.fill('input[name="email"]', "qa@example.com");
  await page.fill('input[name="tax_id"]', "de 811 234 567");
  await page.selectOption('select[name="country_code"]', "DE");
  await page.selectOption('select[name="default_currency"]', "GBP");
  await page.fill('input[name="payment_terms_days"]', "45");
  await shot(page, "2-drawer");

  await page.click("[data-testid=client-save]");
  await page.waitForSelector("[data-testid=client-drawer]", { state: "detached", timeout: 30000 });

  const createdRow = page.locator("[data-testid=client-row]", { hasText: created }).first();
  await createdRow.waitFor({ timeout: 30000 });
  seen.createdRow = (await createdRow.innerText()).replace(/\s+/g, " ");

  // ---- 3. search narrows the table ------------------------------------------------------
  const allRows = seen.totalRows;
  await page.fill("[data-testid=client-search]", created);
  await page.waitForFunction(
    (name) => {
      const rows = Array.from(document.querySelectorAll("[data-testid=client-row]"));
      return rows.length > 0 && rows.every((row) => row.textContent?.includes(name));
    },
    created,
    { timeout: 30000 },
  );
  seen.searchRows = await page.locator("[data-testid=client-row]").count();
  seen.searchNarrowed = seen.searchRows < allRows;
  await page.fill("[data-testid=client-search]", "");
  await page.waitForFunction(
    (total) => document.querySelectorAll("[data-testid=client-row]").length >= total,
    allRows + 1,
    { timeout: 30000 },
  );

  // ---- 4. edit the created client (merge patch) ----------------------------------------
  await page
    .locator("[data-testid=client-row]", { hasText: created })
    .first()
    .locator("[data-testid=client-edit]")
    .click();
  await page.waitForSelector("[data-testid=client-drawer]");
  await page.fill('input[name="payment_terms_days"]', "60");
  await page.click("[data-testid=client-save]");
  await page.waitForSelector("[data-testid=client-drawer]", { state: "detached", timeout: 30000 });
  await page.waitForFunction(
    (name) => {
      const row = Array.from(document.querySelectorAll("[data-testid=client-row]")).find((element) =>
        element.textContent?.includes(name),
      );
      return row?.textContent?.includes("Net 60 days");
    },
    created,
    { timeout: 30000 },
  );
  seen.editPersisted = true;

  // ---- 5. business profile page --------------------------------------------------------
  await page.click('a[href="/settings"]');
  await page.waitForSelector("[data-testid=settings-save]");
  await page.waitForLoadState("networkidle").catch(() => {});
  await shot(page, "3-settings");

  await page.fill('input[name="city"]', "Timișoara");
  await page.click("[data-testid=settings-save]");
  await page.waitForSelector("[data-testid=settings-saved]", { timeout: 30000 });
  seen.settingsSaved = true;

  // ---- 6. a fresh navigation keeps the session (refresh-cookie bootstrap) --------------
  await page.goto("http://127.0.0.1:3000/clients");
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });
  seen.sessionSurvivedReload = (await page.textContent("[data-testid=workspace-name]")) === "Demo Freelance Studio";

  // ---- 7. sign out returns to /login ----------------------------------------------------
  await page.click("text=Sign out");
  await page.waitForSelector("input[name=email]", { timeout: 30000 });
  seen.signedOutUrl = new URL(page.url()).pathname;

  return { ...seen, created };
}
