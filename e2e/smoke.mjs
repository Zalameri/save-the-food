// Browser smoke test at phone width (360 px) against the real Python server with a throw-away database.
// Run from the project folder: npm ci && npx playwright install chromium && npm run e2e   (needs Python 3.10+)
// `--screenshots` also writes docs/phone-*.png from the running app.
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import net from 'node:net';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const shots = process.argv.includes('--screenshots');
const tmp = mkdtempSync(join(tmpdir(), 'savefood-e2e-'));
const port = await new Promise((resolve) => {
  const s = net.createServer();
  s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)); });
});
const url = `http://127.0.0.1:${port}/`;
const server = spawn('python3', ['-m', 'savefood'], {
  stdio: 'inherit',
  env: { ...process.env, PORT: String(port), HOST: '127.0.0.1', SAVEFOOD_DB: join(tmp, 'e2e.db') },
});
for (let i = 0; ; i++) {
  try { if ((await fetch(url)).ok) break; } catch { /* not up yet */ }
  if (i > 50) throw new Error('server did not start');
  await new Promise((r) => setTimeout(r, 100));
}

const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH, args: ['--no-sandbox'] } : {});
const context = await browser.newContext({ viewport: { width: 360, height: 800 }, deviceScaleFactor: shots ? 2 : 1 });
const page = await context.newPage();
const errors = [];
page.on('pageerror', (e) => errors.push(e.message));
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });

let failed = false;
try {
  await page.goto(url);
  assert.equal(await page.locator('h1').innerText(), 'لا تهدرين الأكل');
  await page.locator('#empty').waitFor({ state: 'visible' });

  // 1. Demo data: urgent items first, an expired one flagged, recipes that use what expires first.
  await page.getByRole('button', { name: 'جرّبي ببيانات تجريبية' }).click();
  await page.locator('.item').first().waitFor();
  assert.ok((await page.locator('.item').count()) >= 8, 'demo items are listed');
  assert.ok((await page.locator('.item.expired').count()) >= 1, 'an expired item is marked');
  assert.ok((await page.locator('.recipe').count()) >= 1, 'recipes are suggested');
  const firstClass = await page.locator('.item').first().getAttribute('class');
  assert.match(firstClass, /expired/, 'the most urgent item is first');
  assert.ok((await page.locator('.hint.freeze').count()) >= 1, 'a freezing tip shows for food about to go off');

  // 1b. The share button builds a message with the urgent food (no navigator.share here, so it opens a WhatsApp link).
  await page.evaluate(() => { window.__opened = null; window.open = (u) => { window.__opened = u; return null; }; });
  await page.evaluate(() => { Object.defineProperty(navigator, 'share', { value: undefined, configurable: true }); });
  await page.locator('#share-btn').click();
  const opened = await page.evaluate(() => window.__opened);
  assert.ok(opened && opened.startsWith('https://wa.me/?text='), 'share opens a WhatsApp link');
  assert.ok(decodeURIComponent(opened).includes('•'), 'the shared text lists at least one food item');

  // 1b. "I cooked this" closes the recipe's ingredients as eaten and can be undone.
  const itemsBefore = await page.locator('.item').count();
  await page.locator('.recipe .cook').first().click();
  await page.waitForFunction((n) => document.querySelectorAll('.item').length < n, itemsBefore);
  await page.getByRole('button', { name: 'تراجعي' }).click();
  await page.waitForFunction((n) => document.querySelectorAll('.item').length === n, itemsBefore);

  // 2. No sideways scrolling at 360 px.
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 0, `page scrolls sideways by ${overflow}px at 360px`);
  if (shots) {
    mkdirSync('docs', { recursive: true });
    await page.locator('#list-h').scrollIntoViewIfNeeded();
    await page.evaluate(() => window.scrollBy(0, document.getElementById('list-h').getBoundingClientRect().top - 8));
    await page.screenshot({ path: 'docs/phone-list.png' });
    await page.locator('#recipes-sec').scrollIntoViewIfNeeded();
    await page.locator('#recipes-sec').screenshot({ path: 'docs/phone-recipes.png' });
  }

  // 3. Clear demo data.
  await page.locator('#clear-demo').click();
  await page.locator('#empty').waitFor({ state: 'visible' });
  assert.equal(await page.locator('.item').count(), 0);

  // 4. One tap adds a chip item with a suggested date; closing it updates the tally.
  await page.getByRole('button', { name: '+ دجاج' }).click();
  await page.locator('.item').first().waitFor();
  assert.match(await page.locator('.item .badge').first().innerText(), /يومين/);
  await page.getByRole('button', { name: 'أكلته ✓' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.item').length === 0);
  assert.match(await page.locator('#stats').innerText(), /أكلتيه/);
  assert.match(await page.locator('#week').innerText(), /آخر 7 أيام/);

  // 4b. A mis-tap on "رميته" can be undone, and an expiry date can be edited.
  await page.getByRole('button', { name: '+ لبن' }).click();
  await page.locator('.item').first().waitFor();
  await page.getByRole('button', { name: 'رميته' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.item').length === 0);
  await page.getByRole('button', { name: 'تراجعي' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.item').length === 1);
  await page.getByRole('button', { name: 'عدّلي التاريخ' }).click();
  const far = new Date(Date.now() + 20 * 864e5).toISOString().slice(0, 10);
  await page.locator('.edit-row input').fill(far);
  await page.locator('.edit-row').getByRole('button', { name: 'حفظ' }).click();
  await page.waitForFunction(() => /أسبوع|أيام|يوم/.test(document.querySelector('.item .badge').textContent) && !document.querySelector('.edit-row'));
  assert.ok((await page.locator('.item .hint').first().innerText()).includes(far), 'the new date is shown');
  await page.getByRole('button', { name: 'أكلته ✓' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.item').length === 0);

  // 5. Typing a name fills the date from the shelf-life table; a hostile name stays text.
  await page.locator('#name').fill('حليب');
  await page.locator('#name').blur();
  await page.waitForFunction(() => document.getElementById('date').value !== '');
  assert.match(await page.locator('#hint').innerText(), /5 أيام/);
  await page.getByRole('button', { name: 'إضافة', exact: true }).click();
  await page.locator('.item').first().waitFor();
  const evil = '<img src=x onerror="window.__xss=1">';
  await page.locator('#name').fill(evil);
  await page.getByRole('button', { name: 'إضافة', exact: true }).click();
  await page.waitForFunction(() => document.querySelectorAll('.item').length === 2);
  assert.ok((await page.locator('#items').innerText()).includes(evil), 'the hostile name is shown as plain text');
  assert.equal(await page.evaluate(() => window.__xss), undefined, 'no injected code ran');

  // 6. Offline: the installed shell opens without the server and says so.
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await context.setOffline(true);
  await page.reload();
  await page.locator('#summary').waitFor();
  await page.waitForFunction(() => /اتصال/.test(document.getElementById('summary').textContent));
  assert.equal(await page.locator('h1').innerText(), 'لا تهدرين الأكل');
  await context.setOffline(false);

  const real = errors.filter((e) => !/Failed to load resource|ERR_INTERNET_DISCONNECTED/.test(e));
  assert.deepEqual(real, [], `browser errors: ${real.join(' | ')}`);
  console.log('e2e smoke test passed');
} catch (e) {
  failed = true;
  console.error(e);
} finally {
  await browser.close();
  server.kill();
}
process.exit(failed ? 1 : 0);
