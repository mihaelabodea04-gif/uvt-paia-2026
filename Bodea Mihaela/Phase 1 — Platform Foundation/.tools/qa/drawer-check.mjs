// Viewport-only capture of the drawer (position:fixed overlays are clipped by fullPage screenshots,
// which makes the page appear to bleed through — this checks what a user actually sees).
export default async function run(page) {
  await page.waitForSelector("input[name=email]");
  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click("button[type=submit]");
  await page.waitForURL("**/clients", { timeout: 30000 });
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });

  await page.click("[data-testid=new-client]");
  await page.waitForSelector("[data-testid=client-drawer]");
  await page.waitForTimeout(400);

  // No scrolling: what does the drawer look like the moment it opens?
  await page.screenshot({ path: "shot-4-drawer-viewport.png", fullPage: false });

  const geometry = await page.evaluate(() => {
    const drawer = document.querySelector("[data-testid=client-drawer]");
    const backdrop = document.querySelector(".drawer-backdrop");
    const body = document.querySelector(".drawer__body");
    const firstField = body?.querySelector("input");
    const rect = drawer?.getBoundingClientRect();
    const bodyRect = body?.getBoundingClientRect();
    return {
      drawerTop: Math.round(rect?.top ?? -1),
      drawerHeight: Math.round(rect?.height ?? -1),
      viewportHeight: window.innerHeight,
      backdropCoversViewport: Math.round(backdrop?.getBoundingClientRect().height ?? -1) === window.innerHeight,
      bodyScrollable: body ? body.scrollHeight > body.clientHeight : null,
      bodyScrollTop: body?.scrollTop ?? null,
      firstFieldVisible: firstField ? firstField.getBoundingClientRect().top >= (bodyRect?.top ?? 0) : null,
      footerVisible: document.querySelector(".drawer__footer")?.getBoundingClientRect().bottom <= window.innerHeight,
    };
  });

  return geometry;
}
