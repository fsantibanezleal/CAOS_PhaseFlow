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
  server = await createServer({ cacheDir: process.env.PHASEFLOW_VITE_CACHE_DIR, server: { host: '127.0.0.1', port: 0 } });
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

test('Spanish phone story callouts remain inside the measured scene on every direct step', async () => {
  await page.evaluate(() => {
    localStorage.setItem('caos.lang', 'es');
    localStorage.setItem('caos.theme', 'light');
  });
  await page.setViewportSize({ width: 390, height: 844 });

  for (const step of ['deposit', 'method', 'constraints', 'compare']) {
    await page.goto(new URL(`story/${step}`, base.endsWith('/') ? base : `${base}/`).toString(), { waitUntil: 'commit' });
    await page.waitForFunction(() => document.querySelector('.pf-story-stage, .pf-story-aggregate')?.getAttribute('data-state') === 'ready');
    await page.locator('[data-caos-callout]').nth(2).waitFor({ state: 'visible' });
    await page.waitForFunction(() => document.documentElement.lang === 'es');

    // Sample after React, ResizeObserver and font layout have each had time to update. This catches
    // a card that briefly reuses a previous step's measured height or band before settling.
    for (let sample = 0; sample < 12; sample += 1) {
      const facts = await page.evaluate(() => {
        const stage = document.querySelector<HTMLElement>('[data-story] [data-stage]')?.getBoundingClientRect();
        const productStage = document.querySelector<HTMLElement>('.pf-story-stage, .pf-story-aggregate')?.getBoundingClientRect();
        const calls = [...document.querySelectorAll<HTMLElement>('[data-caos-callout]')].map((element) => {
          const rect = element.getBoundingClientRect();
          return { id: element.dataset.caosCallout, left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom };
        });
        return {
          lang: document.documentElement.lang,
          theme: document.documentElement.dataset.theme,
          stage: stage && { left: stage.left, right: stage.right, top: stage.top, bottom: stage.bottom },
          productStage: productStage && { left: productStage.left, right: productStage.right, top: productStage.top, bottom: productStage.bottom },
          calls,
        };
      });
      assert.equal(facts.calls.length, 3, `${step} sample ${sample}: all three primary callouts must render`);
      assert.ok(facts.stage, `${step} sample ${sample}: the scene must be measurable`);
      assert.equal(facts.lang, 'es', `${step} sample ${sample}: Spanish labels must be rendered`);
      assert.equal(facts.theme, 'light', `${step} sample ${sample}: light-theme layout must be measured`);
      for (const call of facts.calls) {
        assert.ok(call.left >= facts.stage!.left - 1 && call.right <= facts.stage!.right + 1
          && call.top >= facts.stage!.top - 1 && call.bottom <= facts.stage!.bottom + 1,
        `${step} sample ${sample}: ${call.id} escaped the scene: ${JSON.stringify({ call, stage: facts.stage })}`);
        assert.ok(call.left >= facts.productStage!.left - 1 && call.right <= facts.productStage!.right + 1
          && call.top >= facts.productStage!.top - 1 && call.bottom <= facts.productStage!.bottom + 1,
        `${step} sample ${sample}: ${call.id} escaped the product scene: ${JSON.stringify({ call, stage: facts.productStage })}`);
      }
      for (let i = 0; i < facts.calls.length; i += 1) for (let j = i + 1; j < facts.calls.length; j += 1) {
        const a = facts.calls[i]!, b = facts.calls[j]!;
        assert.ok(a.left >= b.right || a.right <= b.left || a.top >= b.bottom || a.bottom <= b.top,
          `${step} sample ${sample}: ${a.id} overlaps ${b.id}`);
      }
      await page.waitForTimeout(40);
    }
  }
  await page.setViewportSize({ width: 901, height: 1024 });
});

test('story callouts stay hidden until content, locale, card size, and stage size have settled', async () => {
  await page.evaluate(() => {
    localStorage.setItem('caos.lang', 'en');
    localStorage.setItem('caos.theme', 'light');
  });
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto(new URL('story/deposit?case=newman1-published', base.endsWith('/') ? base : `${base}/`).toString(), { waitUntil: 'commit' });
  await page.waitForFunction(() => {
    const stage = document.querySelector('.pf-story-aggregate');
    const overlay = stage?.querySelector('.pf-story-callout-settle');
    return stage?.getAttribute('data-state') === 'ready' && overlay && getComputedStyle(overlay).visibility === 'visible';
  });
  await page.evaluate(() => { document.documentElement.style.fontSize = '24px'; });
  await page.waitForFunction(() => document.querySelector('.pf-story-aggregate')?.getAttribute('data-state') === 'loading');
  assert.equal(await page.locator('.pf-story-aggregate .pf-story-callout-settle').evaluate((node) => getComputedStyle(node).visibility), 'hidden',
    'font-driven card reflow hides old positions before replacement measurements');
  await page.waitForFunction(() => document.querySelector('.pf-story-aggregate')?.getAttribute('data-state') === 'ready');
  assert.equal(await page.locator('.pf-story-aggregate .pf-story-callout-settle').evaluate((node) => getComputedStyle(node).visibility), 'visible');

  await page.evaluate(() => { document.documentElement.style.fontSize = ''; });
  await page.waitForFunction(() => document.querySelector('.pf-story-aggregate')?.getAttribute('data-state') === 'loading');
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.locator('.pf-story-aggregate .pf-story-callout-settle').evaluate((node) => getComputedStyle(node).visibility), 'hidden',
    'the replacement callouts remain masked through a stage-width change');
  await page.waitForFunction(() => document.querySelector('.pf-story-aggregate')?.getAttribute('data-state') === 'ready');
  assert.equal(await page.locator('.pf-story-aggregate .pf-story-callout-settle').evaluate((node) => getComputedStyle(node).visibility), 'visible');
  await page.setViewportSize({ width: 901, height: 1024 });
});

test('published aggregate story reserves its annotation band above the chart', async () => {
  for (const width of [390, 1280]) for (const lang of ['en', 'es']) for (const theme of ['light', 'dark']) {
    await page.evaluate(({ lang: nextLang, theme: nextTheme }) => {
      localStorage.setItem('caos.lang', nextLang);
      localStorage.setItem('caos.theme', nextTheme);
    }, { lang, theme });
    await page.setViewportSize({ width, height: width < 500 ? 844 : 800 });
    await page.goto(new URL('story/deposit?case=newman1-published', base.endsWith('/') ? base : `${base}/`).toString(), { waitUntil: 'commit' });
    await page.locator('.pf-story-aggregate .pf-story-drawing .pf-chart').waitFor({ state: 'visible' });
    await page.waitForFunction(() => document.querySelector('.pf-story-aggregate')?.getAttribute('data-state') === 'ready');
    await page.waitForTimeout(60);
    const dimensions = await page.evaluate(() => {
      const cards = [...document.querySelectorAll<HTMLElement>('.pf-story-aggregate [data-caos-callout]')];
      const plot = document.querySelector<HTMLElement>('.pf-story-aggregate .pf-story-drawing .pf-chart');
      const plotArea = document.querySelector<HTMLElement>('.pf-story-aggregate .pf-story-drawing .pf-chart .u-wrap');
      const cardRects = cards.map((card) => card.getBoundingClientRect());
      const chart = plot?.getBoundingClientRect();
      const plotBounds = plotArea?.getBoundingClientRect();
      const stage = document.querySelector<HTMLElement>('.caos-story-stage')?.getBoundingClientRect();
      const viewport = document.querySelector<HTMLElement>('.caos-scene3d-viewport')?.getBoundingClientRect();
      const tonnage = document.querySelector<HTMLElement>('[data-caos-callout="period-tonnes"]');
      return {
        cardCount: cards.length,
        cardBottom: Math.max(...cardRects.map((rect) => rect.bottom)),
        chartTop: chart?.top ?? Number.NaN,
        chartBottom: chart?.bottom ?? Number.NaN,
        chartHeight: chart?.height ?? 0,
        plotHeight: plotBounds?.height ?? 0,
        chartOverflow: Boolean(plot && plot.scrollHeight > plot.clientHeight + 2),
        stageBottom: stage?.bottom ?? Number.NaN,
        viewport: viewport ? { left: viewport.left, top: viewport.top, right: viewport.right, bottom: viewport.bottom } : null,
        linkedChartData: {
          scene: document.querySelectorAll('.pf-story-aggregate-controls [data-linked-view="scene"][data-linked-id]').length,
          panel: document.querySelectorAll('.pf-story-panel [data-linked-view="panel"][data-linked-id]').length,
        },
        tonnage: { value: tonnage?.dataset.calloutValue ?? '', unit: tonnage?.dataset.calloutUnit ?? '' },
        overlayCount: document.querySelectorAll('.caos-story-stage .caos-scene3d-status, .caos-story-stage .caos-scene3d-legend, .caos-story-stage .pf-story-cursor, .caos-story-stage .pf-story-links').length,
      };
    });
    assert.equal(dimensions.cardCount, 3, `${width}px ${lang}/${theme}: published evidence cards render`);
    assert.ok(dimensions.chartTop >= dimensions.cardBottom - 1,
      `${width}px ${lang}/${theme}: chart must begin after the annotation band: ${JSON.stringify(dimensions)}`);
    assert.ok(dimensions.chartBottom <= dimensions.stageBottom + 1,
      `${width}px ${lang}/${theme}: the complete chart must remain inside the story stage: ${JSON.stringify(dimensions)}`);
    assert.ok(dimensions.viewport && dimensions.chartTop >= dimensions.viewport.top - 1
      && dimensions.chartBottom <= dimensions.viewport.bottom + 1,
    `${width}px ${lang}/${theme}: the complete chart control must fit inside the shell's clipping viewport: ${JSON.stringify(dimensions)}`);
    assert.deepEqual(dimensions.linkedChartData, { scene: 3, panel: 3 },
      `${width}px ${lang}/${theme}: aggregate results expose three linked chart-data controls paired to panel evidence`);
    assert.ok(dimensions.tonnage.value && !/\s(?:Mt|kt|t)$/.test(dimensions.tonnage.value),
      `${width}px ${lang}/${theme}: the callout value omits the unit so the shell can render it once: ${JSON.stringify(dimensions.tonnage)}`);
    assert.ok(['Mt', 'kt', 't'].includes(dimensions.tonnage.unit),
      `${width}px ${lang}/${theme}: the callout unit uses the tonnage display scale: ${JSON.stringify(dimensions.tonnage)}`);
    assert.ok(dimensions.plotHeight >= 150, `${width}px ${lang}/${theme}: the plot remains usefully sized`);
    assert.equal(dimensions.chartOverflow, false, `${width}px ${lang}/${theme}: chart labels stay inside the plot`);
    assert.equal(dimensions.overlayCount, 0, `${width}px ${lang}/${theme}: frame captions and cursor badges do not cover the aggregate chart`);
  }
  await page.setViewportSize({ width: 901, height: 1024 });
});
