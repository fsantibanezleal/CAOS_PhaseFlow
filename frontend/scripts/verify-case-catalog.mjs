// Verify the public Introduction presents every committed case and that each card opens its own App state.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { chromium } from 'playwright';
import { createServer } from 'vite';

const baseOverride = process.env.PHASEFLOW_BASE;
const cases = [
  'ctrl-abundant', 'ctrl-degenerate', 'kd-declared', 'newman1-published', 'regime-high-discount',
  'regime-mill-bound', 'regime-mining-bound', 'twin-core-halo', 'twin-layered', 'twin-porphyry-l',
  'twin-porphyry-s', 'twin-vein', 'zuck-small-declared',
];
const sizes = [[1440, 900], [390, 844]];
let server;
let browser;

try {
  let base = baseOverride;
  if (!base) {
    execFileSync(process.execPath, ['scripts/copy-data-entry.mjs'], { stdio: 'inherit' });
    server = await createServer({ server: { host: '127.0.0.1', port: 0 } });
    await server.listen();
    base = server.resolvedUrls.local[0];
  }
  browser = await chromium.launch();
  for (const colorScheme of ['light', 'dark']) {
    for (const locale of ['en', 'es']) {
      for (const [width, height] of sizes) {
        const context = await browser.newContext({ viewport: { width, height }, colorScheme });
        await context.addInitScript((language) => localStorage.setItem('caos.lang', language), locale);
        const page = await context.newPage();
        const errors = [];
        page.on('pageerror', (error) => errors.push(String(error)));
        await page.goto(new URL('introduction', base.endsWith('/') ? base : `${base}/`).toString(),
          { waitUntil: 'networkidle', timeout: 60000 });
        await page.getByTestId('case-catalog-grid').waitFor({ state: 'visible', timeout: 30000 });
        assert.equal(await page.locator('html').getAttribute('lang'), locale, `${locale}: shell locale is set before rendering`);
        assert.equal(await page.locator('#pf-case-catalog-title').innerText(),
          locale === 'es' ? 'Explora los casos y su evidencia' : 'Explore the case evidence', `${locale}: translated catalog title`);
        assert.deepEqual(await page.locator('[data-case-filter]').allInnerTexts(), locale === 'es'
          ? ['Todos los casos (13)', 'Datos reales (3)', 'Sintéticos (10)']
          : ['All cases (13)', 'Real data (3)', 'Synthetic (10)'], `${locale}: filter copy`);
        const cards = page.locator('[data-testid="case-catalog-grid"] [data-case-id]');
        assert.equal(await cards.count(), 13, `${locale} ${colorScheme} ${width}: full case inventory`);
        const ids = await cards.evaluateAll((nodes) => nodes.map((node) => node.getAttribute('data-case-id')));
        assert.deepEqual(new Set(ids), new Set(cases), `${locale} ${colorScheme}: case identities`);
        assert.ok(await page.getByTestId('case-catalog-count').innerText().then((text) => /13/.test(text)), 'catalog total is visible');

        await page.locator('[data-case-filter="real"]').click();
        assert.equal(await cards.count(), 3, `${locale}: real-data filter`);
        assert.equal(await page.getByTestId('case-catalog-visible-count').innerText().then((text) => parseInt(text.replace(/\D/g, ''), 10)), 3);
        await page.locator('[data-case-filter="synthetic"]').focus();
        await page.keyboard.press('Enter');
        assert.equal(await cards.count(), 10, `${locale}: synthetic filter is keyboard-operable`);
        await page.locator('[data-case-filter="all"]').click();

        const dimensions = await page.evaluate(() => ({ viewport: innerWidth, page: document.documentElement.scrollWidth }));
        assert.ok(dimensions.page <= dimensions.viewport + 1,
          `${locale} ${colorScheme} ${width}: catalog overflows page width ${dimensions.page}/${dimensions.viewport}`);
        assert.deepEqual(errors, [], `${locale} ${colorScheme} ${width}: browser errors`);
        await context.close();
      }
    }
  }

  // Exercise every direct case link once, including aggregate-only cases, against the matching selector state.
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: 'light' });
  const page = await context.newPage();
  await page.goto(new URL('introduction', base.endsWith('/') ? base : `${base}/`).toString(),
    { waitUntil: 'networkidle', timeout: 60000 });
  await page.getByTestId('case-catalog-grid').waitFor({ state: 'visible', timeout: 30000 });
  for (const id of cases) {
    const link = page.locator(`[data-case-id="${id}"] .pf-case-card-link`);
    const href = await link.getAttribute('href');
    assert.equal(href, `/app?case=${encodeURIComponent(id)}`, `${id}: exact direct case route`);
    await page.goto(new URL(href, base).toString(), { waitUntil: 'networkidle', timeout: 60000 });
    const selector = page.getByRole('combobox', { name: /Case selector|Selector de casos/ });
    await selector.waitFor({ state: 'visible', timeout: 30000 });
    assert.equal(await selector.inputValue(), id, `${id}: route and selector must agree`);
    await page.goto(new URL('introduction', base.endsWith('/') ? base : `${base}/`).toString(),
      { waitUntil: 'networkidle', timeout: 60000 });
    await page.getByTestId('case-catalog-grid').waitFor({ state: 'visible', timeout: 30000 });
  }
  await context.close();

  for (const locale of ['en', 'es']) {
    const failedContext = await browser.newContext({ viewport: { width: 390, height: 844 } });
    await failedContext.addInitScript((language) => localStorage.setItem('caos.lang', language), locale);
    const failedPage = await failedContext.newPage();
    await failedPage.route('**/data/manifests/index.json*', (route) => route.fulfill({
      status: 503, contentType: 'application/json', body: '{"error":"catalog unavailable"}',
    }));
    await failedPage.goto(new URL('introduction', base.endsWith('/') ? base : `${base}/`).toString(),
      { waitUntil: 'networkidle', timeout: 60000 });
    const error = failedPage.getByRole('alert');
    await error.waitFor({ state: 'visible', timeout: 30000 });
    assert.equal(await failedPage.locator('html').getAttribute('lang'), locale);
    assert.match(await error.innerText(), locale === 'es' ? /no se pudo cargar el catálogo/i : /case catalog could not be loaded/i);
    assert.equal(await error.getByRole('link', { name: locale === 'es' ? /abrir la aplicación/i : /open the app/i }).getAttribute('href'), '/app');
    assert.equal(await failedPage.getByTestId('case-catalog-grid').count(), 0, 'a failed inventory must not appear empty or fabricated');
    await failedContext.close();
  }
  console.log('PASS public case catalog: 13 manifest-backed cards, EN/ES, light/dark, desktop/phone, filters, and all direct case routes');
} finally {
  await browser?.close();
  await server?.close();
}
