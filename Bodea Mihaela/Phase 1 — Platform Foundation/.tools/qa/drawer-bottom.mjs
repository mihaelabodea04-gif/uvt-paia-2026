// Bottom-of-scroll check: sticky footer must sit below the last field, not on top of it.
export default async function run(page) {
  await page.waitForSelector("input[name=email]");
  await page.fill("input[name=email]", "demo@freelancer.example");
  await page.fill("input[name=password]", "demo-password-2026");
  await page.click("button[type=submit]");
  await page.waitForURL("**/clients", { timeout: 30000 });
  await page.waitForSelector("[data-testid=client-row]", { timeout: 30000 });

  await page.click("[data-testid=new-client]");
  await page.waitForSelector("[data-testid=client-drawer]");

  await page.evaluate(() => {
    const body = document.querySelector(".drawer__body");
    if (body) body.scrollTop = body.scrollHeight;
  });
  await page.waitForTimeout(300);
  await page.screenshot({ path: "shot-5-drawer-bottom.png", fullPage: false });

  return page.evaluate(() => {
    const footer = document.querySelector(".drawer__footer")?.getBoundingClientRect();
    const notes = document.querySelector(".drawer__body textarea")?.getBoundingClientRect();
    return {
      footerTop: Math.round(footer?.top ?? -1),
      notesBottom: Math.round(notes?.bottom ?? -1),
      footerCoversNotes: footer && notes ? footer.top < notes.bottom - 2 : null,
      saveButtonInView: Boolean(document.querySelector("[data-testid=client-save]")?.getBoundingClientRect().bottom <= window.innerHeight),
    };
  });
}
