import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { continueMonth, setupGame } from './helpers.ts';

// M66 flows (docs/tasks/M66-screen-consolidation.md): (a) the top bar on one row at 1440 x 900;
// (b) an event's links, written into the save with the paths from before M66, followed through
// the live redirects; (c) old bookmarks land on the map's paths with their query strings, and
// unknown paths show the in-game not-found; (d) Recruitment's Negotiate opens the contract talk.
test.describe.configure({ mode: 'serial' });

const stamp = Date.now();

function tool(file: string, mode: string, save: string): string {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  return execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', `tools/${file}`, mode, saveDir, save],
    { cwd: resolve(process.cwd(), '..'), shell: process.platform === 'win32' },
  ).toString();
}

test('(a) the top bar is one row at 1440 x 900', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await setupGame(page, { company: `One Row ${stamp}` });
  const bar = page.getByTestId('top-bar');
  await expect(page.getByTestId('top-cash')).not.toHaveText('…');
  const box = await bar.boundingBox();
  expect(box?.height ?? 999).toBeLessThan(72); // 205 px before M66 (docs/ui/audit.md)
  // date, cash, search, Continue and the menu all sit on the bar's one row
  const row = box ? box.y + box.height / 2 : 0;
  for (const id of ['game-date', 'top-cash', 'palette-open', 'continue', 'top-menu']) {
    const b = await page.getByTestId(id).boundingBox();
    expect(b, id).not.toBeNull();
    expect(Math.abs((b?.y ?? 0) + (b?.height ?? 0) / 2 - row), id).toBeLessThan(16);
  }
  // the menu holds Saves; Search opens the palette
  await page.getByTestId('top-menu').click();
  await page.getByTestId('saves-button').click();
  await expect(page).toHaveURL(/\/saves$/);
  await page.getByTestId('palette-open').click();
  await expect(page.getByRole('dialog')).toBeVisible();
});

test("(b) an event's links from before M66 land through the redirects", async ({ page }) => {
  test.setTimeout(240_000);
  const save = `m66-links-${stamp}`;
  tool('e2e_m19_save.py', 'crash', save);
  await page.goto(`/game/${save}/inbox`);
  const modal = page.getByTestId('critical-modal');
  await expect(modal).toContainText('Your mine is losing money on every tonne');
  const links = modal.getByTestId('event-link');
  // the save holds the old paths: the API sends them as they were written
  const hrefs = await links.evaluateAll((els) => els.map((e) => e.getAttribute('href') ?? ''));
  expect(hrefs.some((h) => /\/products\/mines\?mine=\d+$/.test(h))).toBe(true);
  expect(hrefs.some((h) => /\/products\/mines$/.test(h))).toBe(true);
  await modal.getByTestId('set-aside').click();
  await expect(modal).toBeHidden();
  const banner = page.getByTestId('set-aside-banner');
  // 1: the mine, with its query string
  await banner.getByRole('link', { name: /mine #\d+/ }).click();
  await expect(page).toHaveURL(/\/resources\/mines\?mine=\d+$/);
  await expect(page.getByTestId('mine-status')).toBeVisible();
  // 2: the Mines screen
  await banner.getByRole('link', { name: 'Mines', exact: true }).click();
  await expect(page).toHaveURL(/\/resources\/mines$/);
  await expect(page.getByTestId('breadcrumbs')).toContainText('Resources');
  // 3: the statements (a path that did not move) still opens
  await banner.getByRole('link', { name: 'Cash and statements' }).click();
  await expect(page).toHaveURL(/\/finance\/statements$/);
  await expect(page.getByTestId('finance-tab-statements')).toHaveAttribute('aria-selected', 'true');
});

test('(c) old bookmarks land on the map, keeping their query strings', async ({ page }) => {
  await setupGame(page, { company: `Bookmarks ${stamp}` });
  const save = new URL(page.url()).pathname.split('/')[2];
  const cases: [string, RegExp][] = [
    ['finance/captable', /\/capital\/captable$/],
    ['finance/fundraising?from=bookmark', /\/capital\/fundraising\?from=bookmark$/],
    ['finance/meetings', /\/board\/meetings$/],
    ['competitors/world-news?company=1', /\/competitors\/news\?company=1$/],
    ['products/markets/b2b_saas', /\/markets\/b2b_saas$/],
  ];
  for (const [old, now] of cases) {
    await page.goto(`/game/${save}/${old}`);
    await expect(page, old).toHaveURL(now);
    await expect(page.getByRole('heading', { level: 1 }).first(), old).toBeVisible();
  }
  // Review 11 #14: a path no screen serves, at any depth, and a detail page whose id is not a
  // number, show the in-game not-found page (the top bar stays) instead of the main menu or a spinner.
  for (const unknown of ['not-a-screen', 'not/a/screen', 'competitors/abc', 'people/x7']) {
    await page.goto(`/game/${save}/${unknown}`);
    await expect(page.getByTestId('not-found'), unknown).toBeVisible();
    await expect(page.getByTestId('top-bar'), unknown).toBeVisible();
    expect(new URL(page.url()).pathname, unknown).toBe(`/game/${save}/${unknown}`);
  }
});

test("(d) Recruitment's Negotiate opens a hire's contract talk (review 11 #15)", async ({
  page,
}) => {
  test.setTimeout(120_000);
  await setupGame(page, { company: `Talks ${stamp}` });
  const current = await (await page.request.get('/api/settings/llm')).json();
  const llm = await page.request.put('/api/settings/llm', {
    data: {
      adapter: current.adapter,
      monthly_budget_cents: current.budget_cents,
      model_events: current.model_events,
      model_story: current.model_story,
      conversation_mode: 'template',
    },
  });
  expect(llm.ok()).toBeTruthy();
  const save = new URL(page.url()).pathname.split('/')[2];
  await page.goto(`/game/${save}/recruitment`);
  await page.getByTestId('open-search').click();
  await expect(page.getByTestId('search-row')).toContainText('pending');
  await continueMonth(page);
  const row = page.getByTestId('candidate-row').first();
  await row.getByTestId('interview').click();
  await expect(row.getByTestId('offer')).toBeEnabled();
  await row.getByTestId('offer').click();
  const panel = page.getByRole('complementary', { name: 'Make an offer' });
  await panel.getByTestId('open-negotiation-contract').click();
  await expect(page.getByTestId('negotiation-subject')).toContainText('(hire)');
  await expect(page.getByTestId('negotiation-status')).toContainText('open');
});
