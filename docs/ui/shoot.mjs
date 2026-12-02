// M64 sub-task 1: a screenshot of every route at 1440 x 900 (docs/ui/screens/), for the audit
// (docs/ui/audit.md). A docs tool, never part of the game or of `make e2e`.
//
// It needs the API and the Vite dev server running on a save folder that holds the practice save
// (docs/ui/audit.md, "How the screenshots were made"), and turns "Show everything" on so every
// screen is open. Detail routes (a person, a product, a plant...) take the first link of their
// kind found on the list screens.
//
// Detail routes the main save has no link for are looked for in the extra saves, by visiting
// their list screens (power plants, car lines, pharma programmes and plants).
//
//   node docs/ui/shoot.mjs <web base url> <save id> [out dir] [extra save ids, comma-separated]
//   node docs/ui/shoot.mjs http://127.0.0.1:5173 audit docs/ui/screens volt,volta,helix

import { createRequire } from 'node:module';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

const require = createRequire(new URL('../../frontend/package.json', import.meta.url));
const { chromium } = require('@playwright/test');

const [base, save, outDir = 'docs/ui/screens', extra = ''] = process.argv.slice(2);
if (!base || !save) {
  console.error('usage: node docs/ui/shoot.mjs <web base url> <save id> [out dir]');
  process.exit(2);
}

// Every route in frontend/src/App.tsx; game routes are under /game/<save>/.
const OUTER = ['/', '/new', '/achievements', '/scenarios', '/editor', '/mods', '/saves'];
const GAME = [
  'inbox', 'overview', 'press', 'people', 'people/family', 'recruitment', 'org', 'org/offices',
  'products', 'products/research', 'products/markets', 'products/infrastructure',
  'products/hardware', 'products/exploration', 'products/refineries', 'products/fabs',
  'products/power', 'products/vehicles', 'products/robotics', 'products/mobility',
  'products/space', 'products/telecom', 'products/bank', 'products/payments',
  'products/insurance', 'finance/currency', 'products/studio', 'products/streaming',
  'products/games', 'products/social', 'products/government', 'products/equipment',
  'products/medical', 'products/pharma', 'products/mines',
  'finance', 'finance/statements', 'finance/divisions', 'finance/captable',
  'finance/fundraising', 'finance/debt', 'finance/stock', 'finance/board', 'finance/meetings',
  'finance/deals', 'finance/group', 'finance/conglomerate',
  'competitors', 'competitors/rankings', 'competitors/world', 'competitors/world-news',
  'competitors/platforms', 'competitors/regulation', 'automation', 'settings', 'saves',
  'history', 'history/timeline', 'history/charts', 'history/storylines', 'history/fame',
  'guide', 'guide/offices', 'not-a-screen', 'products/markets/b2b_saas',
  'products/markets/commodities', 'products/markets/nodes',
];
// List screens whose rows link to detail routes (searched in the extra saves).
const LISTS = ['products/power', 'products/vehicles', 'products/pharma'];
// Detail routes: [file name, pattern a link's path must match].
const DETAIL = [
  ['inbox-item', /\/inbox\/\d+$/],
  ['person', /\/people\/\d+$/],
  ['product', /\/products\/\d+$/],
  ['rival', /\/competitors\/\d+$/],
  ['power-plant', /\/products\/power\/plants\/\d+$/],
  ['vehicle-car', /\/products\/vehicles\/cars\/\d+$/],
  ['pharma-programme', /\/products\/pharma\/programme\/\d+$/],
  ['pharma-plant', /\/products\/pharma\/plant\/\d+$/],
];

const slug = (path) => (path === '/' ? 'menu' : path.replace(/^\//, '').replace(/\//g, '--'));

async function settle(page) {
  await page.waitForLoadState('networkidle').catch(() => {});
  await page
    .waitForFunction(() => document.querySelectorAll('[aria-busy="true"]').length === 0, null, {
      timeout: 15_000,
    })
    .catch(() => {});
  await page.waitForTimeout(300);
}

const browser = await chromium.launch(
  process.env.PLAYWRIGHT_CHROMIUM_PATH ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH } : {},
);
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
mkdirSync(outDir, { recursive: true });
await page.request.put(`${base}/api/settings/ui/onboarding`, {
  data: { show_everything: true, guided_first_year: false, stop_on: 'major' },
});

const links = new Set();
async function shoot(url, name) {
  await page.goto(`${base}${url}`);
  await settle(page);
  // Dialogs a month can leave open (unlock toasts) are closed so the screen shows.
  await page.keyboard.press('Escape').catch(() => {});
  for (const href of await page.$$eval('a[href]', (as) => as.map((a) => a.getAttribute('href')))) {
    if (href) links.add(href.split('?')[0]);
  }
  // JPEG keeps 75 screens at about a third of PNG's size; text stays legible at quality 80.
  await page.screenshot({ path: join(outDir, `${name}.jpg`), type: 'jpeg', quality: 80 });
  console.log(`${name}\t${page.url().replace(base, '')}`);
}

for (const path of OUTER) await shoot(path, `menu--${slug(path)}`.replace('menu--menu', 'menu'));
for (const path of GAME) await shoot(`/game/${save}/${path}`, slug(path));
await shoot(`/game/${save}/over`, 'over');
// The inbox's rows are buttons, not links: its first item comes from the API.
const inbox = await (await page.request.get(`${base}/api/saves/${save}/inbox`)).json();
if (inbox.items?.length) links.add(`/game/${save}/inbox/${inbox.items[0].item_id}`);
const found = (pattern) => [...links].sort().find((h) => pattern.test(h));
for (const other of extra.split(',').filter(Boolean)) {
  if (DETAIL.every(([, pattern]) => found(pattern))) break;
  for (const path of LISTS) {
    await page.goto(`${base}/game/${other}/${path}`);
    await settle(page);
    for (const href of await page.$$eval('a[href]', (as) => as.map((a) => a.getAttribute('href')))) {
      if (href) links.add(href.split('?')[0]);
    }
  }
}
for (const [name, pattern] of DETAIL) {
  const href = found(pattern);
  if (href) await shoot(href, name);
  else console.log(`${name}\t(no link found)`);
}
await browser.close();
