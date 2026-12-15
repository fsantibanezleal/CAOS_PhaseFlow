import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { after, before, test } from 'node:test';
import { chromium, type Browser, type Page } from 'playwright';
import { createServer, type ViteDevServer } from 'vite';

let server: ViteDevServer;
let browser: Browser;
let page: Page;
let base: string;

before(async () => {
  execFileSync(process.execPath, ['scripts/copy-data-entry.mjs'], { stdio: 'inherit' });
  server = await createServer({ server: { host: '127.0.0.1', port: 0 } });
  await server.listen();
  base = server.resolvedUrls!.local[0];
  browser = await chromium.launch();
  page = await browser.newPage({ viewport: { width: 901, height: 1024 } });
  await page.goto(new URL('story/compare', base.endsWith('/') ? base : `${base}/`).toString(), { waitUntil: 'commit' });
  await page.locator('.pf-story-table tbody tr').first().waitFor({ state: 'visible' });
});

after(async () => {
  await browser?.close();
  await server?.close();
});

test('the seven-column story comparison gets a legible full-width panel on tablet widths', async () => {
  for (const width of [900, 820, 768]) {
    await page.setViewportSize({ width, height: 1024 });
    const panel = page.locator('.caos-story-panel');
    const dimensions = await page.evaluate(() => {
      const grid = document.querySelector('.caos-story-layout');
      const evidence = document.querySelector('.caos-story-panel');
      return {
        columns: getComputedStyle(grid!).gridTemplateColumns.match(/\d+(?:\.\d+)?px/g)?.length ?? 0,
        layoutWidth: grid!.getBoundingClientRect().width,
        panelWidth: evidence!.getBoundingClientRect().width,
      };
    });
    assert.equal(dimensions.columns, 1, `${width}px must stack the story evidence panel`);
    assert.ok(dimensions.panelWidth >= dimensions.layoutWidth * 0.95,
      `${width}px evidence panel is only ${Math.round(dimensions.panelWidth)}px wide`);
    assert.ok(await panel.locator('.pf-story-table tbody tr').count() >= 5,
      `${width}px must retain the complete schedule comparison`);
  }
  await page.setViewportSize({ width: 901, height: 1024 });
  const desktopColumns = await page.locator('.caos-story-layout').evaluate((node) =>
    getComputedStyle(node).gridTemplateColumns.match(/\d+(?:\.\d+)?px/g)?.length ?? 0);
  assert.equal(desktopColumns, 2, 'desktop keeps the side-by-side guided layout');
});
