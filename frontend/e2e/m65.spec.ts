import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { answerBlocking, clickContinue, closeCards, continueMonth, offerToAll } from './helpers.ts';

// M65: onboarding and the tutorial. (a) The tutorial's first chapter played from the new-game
// screen to its verdict through the interface: a job post, interviews and offers on
// Recruitment, a product created, staffed, priced and launched on Products, a little marketing,
// and Continue until the coach says the chapter is complete. (b) A guided game shows Telecom's
// first-unlock card once, with its guide, and Guides replays it. (c) Expert shows no card.

test.use({ actionTimeout: 30_000 }); // a blocked click fails with its reason, not the test's limit

const stamp = Date.now();
const MAX_MONTHS = 24; // the chapter's deadline: January 2010 to December 2011

function tool(...args: string[]): void {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', 'tools/e2e_m65_save.py', args[0], saveDir, args[1]],
    { cwd: resolve(process.cwd(), '..'), shell: process.platform === 'win32' },
  );
}

/** Continue a month; the month the chapter is decided ends the game on its result page. */
async function advance(page: Page): Promise<'playing' | 'over'> {
  await answerBlocking(page);
  // M71 (P1): an offer lapsing this month is asked about first (helpers.clickContinue)
  await expect(page.getByTestId('continue')).toBeEnabled();
  const response = await clickContinue(page);
  expect(response.ok(), `Continue was refused: ${response.status()}`).toBe(true);
  const played = (await response.json()) as { date_label: string };
  const result = page.getByTestId('scenario-result');
  await expect(
    page.getByTestId('game-date').filter({ hasText: played.date_label }).or(result),
  ).toBeVisible({ timeout: 30_000 });
  return (await result.count()) > 0 ? 'over' : 'playing';
}

async function stepDone(page: Page, key: string): Promise<boolean> {
  return (await page.getByTestId(`coach-step-${key}`).getAttribute('data-done')) === 'true';
}

/** Recruitment: a software engineer's job post. */
async function openSearch(page: Page, save: string) {
  await page.goto(`/game/${save}/recruitment`);
  await page.getByTestId('search-role').click();
  await page.getByRole('option', { name: 'Software engineer', exact: true }).click();
  await page.getByTestId('open-search').click();
  await expect(page.getByTestId('search-row').first()).toBeVisible();
}

/** Offers (after an interview) to everyone the newest search found, at a little over their
 * ask; a new job post once every search has run dry. */
async function recruit(page: Page, save: string) {
  await page.goto(`/game/${save}/recruitment`);
  const rows = page.getByTestId('search-row');
  await expect(rows.first()).toBeVisible(); // the list has loaded (one search at least)
  const open = rows.filter({ hasText: /pending|candidate/ });
  if ((await open.count()) === 0) {
    await openSearch(page, save);
    return;
  }
  await open.last().getByTestId('select-search').click();
  await offerToAll(page, 1.05);
}

test('(a) chapter 1 from the new-game screen to its verdict', async ({ page }) => {
  test.setTimeout(900_000);
  // A guided player reads each first-unlock card as it comes (chapter 1 opens Platforms when the
  // product launches) and closes it: whenever a card covers what the flow clicks next.
  await closeCards(page);
  await page.goto('/new');
  await page.getByTestId('way-tutorial').click();
  await expect(page.getByTestId('chapter-found_and_ship')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('chapter-rival_war')).toBeEnabled(); // M71: each plays alone
  await page.getByTestId('tutorial-company-name').fill(`Tutor ${stamp}`);
  await page.getByTestId('tutorial-start-button').click();
  await expect(page).toHaveURL(/\/game\/[^/]+/, { timeout: 60_000 });
  const save = new URL(page.url()).pathname.split('/')[2];

  await page.goto(`/game/${save}/overview`);
  const coach = page.getByTestId('coach');
  await expect(coach).toContainText('Chapter 1: Found and ship');
  await expect(page.getByTestId('coach-line')).toContainText('Recruitment');
  await expect(page.getByTestId('getting-started')).toHaveCount(0); // the coach replaces it
  expect(await stepDone(page, 'hire_two')).toBe(false);

  // A product: B2B SaaS for small businesses, the founder's unit on it, at the market's price.
  await page.goto(`/game/${save}/products`);
  await page.getByTestId('new-product').click();
  await page.getByTestId('new-product-name').fill('Ledgerly');
  await page.getByTestId('segment-smb').check();
  await page.getByTestId('create-product').click();
  await expect(page.getByTestId('product-name')).toHaveText('Ledgerly');
  const productUrl = page.url();
  await page.getByTestId('assign-unit').click();
  await page.getByTestId('assign-confirm').click();
  await expect(page.getByTestId('assigned-unit')).toBeVisible();
  await page.getByTestId('price-input-smb').fill('50');
  await page.getByTestId('set-price').click();
  await expect(page.getByTestId('price-preview')).toBeHidden();

  await openSearch(page, save);
  await continueMonth(page);

  let state: 'playing' | 'over' = 'playing';
  for (let month = 1; month < MAX_MONTHS && state === 'playing'; month++) {
    // M67r-B (review 11, PR #133's flake): a critical event the month raised opens its dialog
    // over every screen until it is answered; answer it before the flow clicks anything
    await answerBlocking(page);
    await page.goto(`/game/${save}/overview`);
    await expect(coach).toBeVisible();
    if (!(await stepDone(page, 'hire_two'))) await recruit(page, save);
    await page.goto(productUrl);
    const status = page.getByTestId('product-status');
    await expect(status).not.toHaveText('');
    if ((await status.textContent())?.startsWith('In development')) {
      if (await page.getByTestId('launch').isEnabled()) {
        await page.getByTestId('launch').click();
        // The launch opens the Platforms card. expect(status) would run closeCards' handler inside
        // its own 5 s, so on a slow runner the status was never read again (M73, nightly
        // 52080282174): poll the text, which no handler interrupts.
        await expect.poll(() => status.textContent()).toMatch(/^Live/);
      }
    }
    if ((await status.textContent())?.startsWith('Live')) {
      const budget = page.getByTestId('marketing-budget');
      if ((await budget.inputValue()).replace(/[^0-9]/g, '') !== '10000') {
        await budget.fill('10000');
        await page.getByTestId('save-marketing').click();
        await expect(page.getByTestId('save-marketing')).toBeDisabled();
      }
    }
    state = await advance(page);
  }

  // the result page carries the chapter's verdict, its achievement and the way on
  expect(state).toBe('over');
  await expect(page.getByTestId('scenario-result')).toHaveAttribute('data-result', 'success');
  await expect(page.getByTestId('coach-result')).toHaveAttribute('data-result', 'success');
  await expect(page.getByTestId('coach-result')).toContainText('Shipped');
  for (const key of ['hire_two', 'ship', 'customers']) expect(await stepDone(page, key)).toBe(true);
  // the next chapter is open on the new-game screen
  await page.getByTestId('coach-next').click();
  await expect(page).toHaveURL(/\/new\?way=tutorial$/);
  await expect(page.getByTestId('chapter-series_a')).toBeEnabled();
  await expect(page.getByTestId('chapter-found_and_ship')).toContainText('Completed · Shipped');
});

test('(b) a guided game shows the Telecom card once, and Guides replays it', async ({ page }) => {
  test.setTimeout(180_000);
  const save = `m65-telecom-${stamp}`;
  tool('telecom', save);
  // a tool's save has no chosen level, and shows no card until the player chooses Guided
  await page.goto(`/game/${save}/overview`);
  await expect(page.getByTestId('game-date')).toHaveText('Jan 2018');
  await expect(page.getByTestId('card-telecom')).toHaveCount(0);
  await page.goto(`/game/${save}/settings`);
  const level = page.getByTestId('settings-help-level');
  await Promise.all([
    page.waitForResponse(
      (r) => r.request().method() === 'PUT' && r.url().endsWith('/help-level') && r.ok(),
    ),
    level.getByText('Expert', { exact: true }).click(),
  ]);
  await Promise.all([
    page.waitForResponse(
      (r) => r.request().method() === 'PUT' && r.url().endsWith('/help-level') && r.ok(),
    ),
    level.getByText('Guided', { exact: true }).click(),
  ]);
  await page.goto(`/game/${save}/overview`);
  const card = page.getByRole('dialog', { name: 'Telecom is open' });
  await expect(card).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId('card-telecom')).toContainText('Spectrum licences');
  await expect(page.getByTestId('card-telecom')).toContainText('A first step');
  await expect(page.getByTestId('card-guide')).toHaveAttribute(
    'href',
    `/game/${save}/guide/telecom`,
  );
  await page.getByTestId('card-close').click();
  await expect(card).toBeHidden();
  await page.reload();
  await expect(page.getByTestId('game-date')).not.toHaveText('…');
  await expect(card).toHaveCount(0); // shown once
  await page.goto(`/game/${save}/guide/telecom`);
  await page.getByTestId('card-replay-telecom').click();
  await expect(page.getByTestId('card-telecom')).toBeVisible();
});

test('(c) expert shows no card, and Settings switches the help level', async ({ page }) => {
  test.setTimeout(180_000);
  const save = `m65-expert-${stamp}`;
  tool('telecom', save);
  await page.request.put(`/api/saves/${save}/help-level`, { data: { level: 'expert' } });
  await page.goto(`/game/${save}/overview`);
  await expect(page.getByTestId('game-date')).not.toHaveText('…');
  await expect(page.getByTestId('card-telecom')).toHaveCount(0);
  await page.goto(`/game/${save}/settings`);
  const level = page.getByTestId('settings-help-level');
  await expect(level).toBeVisible();
  await Promise.all([
    page.waitForResponse(
      (r) => r.request().method() === 'PUT' && r.url().endsWith('/help-level') && r.ok(),
    ),
    level.getByText('Guided', { exact: true }).click(),
  ]);
  await page.goto(`/game/${save}/overview`);
  await expect(page.getByRole('dialog', { name: 'Telecom is open' })).toBeVisible({
    timeout: 30_000,
  });
});
