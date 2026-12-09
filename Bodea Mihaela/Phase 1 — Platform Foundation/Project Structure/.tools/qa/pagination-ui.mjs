// Pagination UI test: with >25 clients, page 1 shows 25 and "Load more" appends the rest
// without duplicating rows.
export default async function run(page) {
  const errors = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });

  await page.waitForSelector("input[name=email]");
  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click("button[type=submit]");
  await page.waitForURL("**/clients", { timeout: 30000 });
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });
  await page.waitForLoadState("networkidle").catch(() => { });

  const firstPage = await page.locator("[data-testid=client-row]").count();
  const loadMore = page.locator("button", { hasText: "Load more" });
  const hasLoadMore = (await loadMore.count()) > 0;

  let afterLoadMore = firstPage;
  let duplicateIds = 0;
  if (hasLoadMore) {
    const idsBefore = await page.$$eval("[data-testid=client-row]", (rows) =>
      rows.map((row) => row.textContent?.trim().slice(0, 40)),
    );
    await loadMore.first().click();
    await page.waitForFunction(
      (n) => document.querySelectorAll("[data-testid=client-row]").length > n,
      firstPage,
      { timeout: 20000 },
    );
    afterLoadMore = await page.locator("[data-testid=client-row]").count();
    const idsAfter = await page.$$eval("[data-testid=client-row]", (rows) =>
      rows.map((row) => row.textContent?.trim().slice(0, 40)),
    );
    const seen = new Set(idsBefore);
    duplicateIds = idsAfter.filter((id) => seen.has(id)).length;
  }

  return {
    firstPage,
    hasLoadMore,
    afterLoadMore,
    duplicateIds,
    countLabel: await page.textContent("[data-testid=client-count]"),
    consoleErrors: errors,
  };
}
