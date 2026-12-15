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

test('the story comparison table stays legible beside the scene on tablet widths', async () => {
  for (const width of [900, 820, 768]) {
    await page.setViewportSize({ width, height: 1024 });
    const panel = page.locator('.caos-story-panel');
    const dimensions = await page.evaluate(() => {
      const grid = document.querySelector('.caos-story-layout');
      const evidence = document.querySelector('.caos-story-panel');
      return {
        columns: getComputedStyle(grid!).gridTemplateColumns.match(/\d+(?:\.\d+)?px/g)?.length ?? 0,
        panelWidth: evidence!.getBoundingClientRect().width,
        tableDisplay: getComputedStyle(evidence!.querySelector('.pf-story-table')!).display,
        rowDisplay: getComputedStyle(evidence!.querySelector('.pf-story-table tbody tr')!).display,
        chartPointerReachable: (() => {
          const chart = document.querySelector('.pf-chart');
          if (!chart) return false;
          const box = chart.getBoundingClientRect();
          const element = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
          return element === chart || chart.contains(element);
        })(),
      };
    });
    assert.equal(dimensions.columns, 2, `${width}px keeps the scene in the shell-owned viewport`);
    assert.ok(dimensions.panelWidth >= 240, `${width}px evidence panel is too narrow`);
    assert.equal(dimensions.tableDisplay, 'block', `${width}px table converts to its responsive row layout`);
    assert.equal(dimensions.rowDisplay, 'grid', `${width}px schedules display as readable cards`);
    assert.equal(dimensions.chartPointerReachable, true, `${width}px chart remains reachable beside the panel`);
    assert.ok(await panel.locator('.pf-story-table tbody tr').count() >= 5,
      `${width}px must retain the complete schedule comparison`);
    assert.ok(await panel.locator('.pf-story-table td[data-label="Matching bound"]').count() >= 5,
      `${width}px cards must label the bound values`);
  }
  await page.setViewportSize({ width: 901, height: 1024 });
  const desktopColumns = await page.locator('.caos-story-layout').evaluate((node) =>
    getComputedStyle(node).gridTemplateColumns.match(/\d+(?:\.\d+)?px/g)?.length ?? 0);
  assert.equal(desktopColumns, 2, 'desktop keeps the side-by-side guided layout');
});
