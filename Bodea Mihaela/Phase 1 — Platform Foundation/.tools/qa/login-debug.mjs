// Diagnose the login step: what happens right after submitting the form?
export default async function run(page, ui) {
  await page.waitForSelector("input[name=email]");

  const responses = [];
  page.on("response", (response) => {
    if (response.url().includes("/api/")) {
      responses.push(`${response.status()} ${response.request().method()} ${new URL(response.url()).pathname}`);
    }
  });

  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click('button[type=submit]');

  // Give the app a moment to settle, then report what the DOM actually shows.
  await page.waitForTimeout(3000);

  const error = await page.textContent("[data-testid=login-error]").catch(() => null);
  const bodyText = (await page.textContent("body"))?.replace(/\s+/g, " ").slice(0, 400);
  const html = await page.evaluate(() => document.querySelector("main, .auth")?.className ?? "none");

  await page.screenshot({ path: "shot-login-debug.png", fullPage: true });

  return {
    url: page.url(),
    responses,
    loginError: error,
    rootClass: html,
    bodyText,
    hasRows: await page.locator("[data-testid=client-row]").count(),
    buttonDisabled: await page.locator("button[type=submit]").isDisabled().catch(() => "n/a"),
  };
}
