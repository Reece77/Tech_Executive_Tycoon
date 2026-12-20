import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { answerBlocking } from '../helpers.ts';

// M71 close-out (docs/tasks/M71-the-game-tells-you-what-matters.md, sub-task 7): cards 1, 8, 9,
// 10, 12 and 13 of playtest 7 (docs/playtests/playtest-7-claude.md) re-played through the
// interface after the fixes. On demand, out of `make e2e`:
//
//   cd frontend && pnpm exec playwright test -c playwright.playtest.config.ts m71-replay
//
// Each card replays the playtest's steps on the practice saves the fixture tools build and
// checks what the card found wrong; what it reads is written to <TST_E2E_SAVE_DIR>/m71-replay/
// <card>.json for the brief's verdicts (Playwright clears test-results/ at each run).
test.describe.configure({ mode: 'serial' });

const stamp = Date.now();
const OUT = resolve(process.env.TST_E2E_SAVE_DIR ?? '.', 'm71-replay');

function tool(script: string, ...args: string[]): void {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  const [mode, save, ...rest] = args;
  execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', `tools/${script}`, mode, saveDir, save, ...rest],
    { cwd: resolve(process.cwd(), '..'), stdio: 'inherit', shell: process.platform === 'win32' },
  );
}

function record(card: string, notes: Record<string, unknown>): void {
  mkdirSync(OUT, { recursive: true });
  writeFileSync(resolve(OUT, `${card}.json`), JSON.stringify(notes, null, 2));
}

/** Presses Until needed until it stops for `reason`, answering what blocks Continue first as
 * the other flows do (helpers.answerBlocking: each event's first choice, proposals and pitches
 * declined); returns every stop it read. */
async function untilStopsFor(page: Page, reason: RegExp, presses: number): Promise<string[]> {
  const seen: string[] = [];
  for (let i = 0; i < presses; i += 1) {
    await answerBlocking(page);
    await expect(page.getByTestId('continue-until')).toBeEnabled({ timeout: 60_000 });
    await page.getByTestId('continue-until').click();
    const stopped = page.getByTestId('continue-until-stopped');
    await expect(stopped).toBeVisible({ timeout: 120_000 });
    const text = (await stopped.textContent()) ?? '';
    seen.push(text);
    if (reason.test(text)) return seen;
    await stopped.getByRole('button').first().click(); // close the notice
  }
  return seen;
}

test('card 1: the tutorial (chapter 3 alone, the coach where you act)', async ({ page }) => {
  test.setTimeout(300_000);
  await page.goto('/new');
  await page.getByTestId('way-tutorial').click();
  // the card says each chapter can be played alone
  await expect(page.getByTestId('chapter-rival_war')).toBeEnabled();
  await page.getByTestId('chapter-rival_war').click();
  await page.getByTestId('tutorial-company-name').fill(`Replay ${stamp}`);
  await page.getByTestId('tutorial-start-button').click();
  await expect(page).toHaveURL(/\/game\/[^/]+/, { timeout: 120_000 });
  const save = new URL(page.url()).pathname.split('/')[2];
  // the coach on the screen the game opens on, and where you act
  await page.goto(`/game/${save}/inbox`);
  await expect(page.getByTestId('coach-strip')).toBeVisible();
  const inboxCoach = await page.getByTestId('coach-strip').textContent();
  await page.goto(`/game/${save}/products`);
  await expect(page.getByTestId('coach-strip')).toBeVisible();
  await page.goto(`/game/${save}/overview`);
  const coach = page.getByTestId('coach');
  await expect(coach).toContainText('Chapter 3: ');
  await expect(coach).not.toContainText('Chapter 3: 3.');
  const date = (await page.getByTestId('game-date').textContent()) ?? '';
  await expect(page.locator('main')).not.toContainText('play January 2010');
  // the rival acts visibly: the chapter's price war is in Competitors' news from the start
  await page.goto(`/game/${save}/competitors`);
  const news = page.getByTestId('news-line').filter({ hasText: /price war/ });
  await expect(news.first()).toBeVisible();
  const war = await news.first().textContent();
  record('01-tutorial', { save, date, inboxCoach, war });
});

test('card 8: telecom (labels, MHz held, an idle network stops Until needed)', async ({ page }) => {
  test.setTimeout(900_000);
  const save = `m71-telecom-${stamp}`;
  tool('e2e_m53_save.py', 'network', save);
  await page.goto(`/game/${save}/products/telecom`);
  const generations = (await page.getByTestId('telecom-generations').textContent()) ?? '';
  expect(generations).toContain(' · ');
  expect(generations).not.toMatch(/\d{4}\dG/); // "Oct 20014G"
  const coverage = (await page.getByTestId('coverage-north_america').textContent()) ?? '';
  expect(coverage).not.toMatch(/MHz held/); // the coverage cell itself; the spectrum column holds it
  const regions = (await page.getByTestId('telecom-regions').textContent()) ?? '';
  expect(regions).toMatch(/\d+ MHz held/);
  const bans = (await page.getByTestId('telecom-bans').textContent()) ?? '';
  expect(bans).not.toMatch(/[a-z]+_[a-z]+/); // no raw area keys
  // fibre in North America with no fixed line: homes passed, nobody subscribing
  const fixed = page.getByTestId('telecom-fixed');
  await fixed.getByLabel('Region').click();
  await page.getByRole('option', { name: 'North America' }).click();
  await fixed.getByRole('button', { name: /Build fibre/ }).click();
  await expect(fixed).toContainText('Fibre in North America', { timeout: 30_000 });
  tool('e2e_m53_save.py', 'advance', save, '12'); // the fibre's build
  await page.goto(`/game/${save}/products/telecom`);
  await expect(page.getByTestId('game-date')).not.toHaveText('…');
  const stops = await untilStopsFor(page, /has no subscribers/, 8);
  expect(stops.at(-1)).toMatch(/North America has no subscribers.*idle \d+ months/);
  await page.goto(`/game/${save}/overview`);
  await expect(page.getByTestId('what-next')).toContainText('has no subscribers');
  record('08-telecom', { save, generations, regions, bans, stops });
});

test('card 9: bank (partner bank while applying, Currency reachable)', async ({ page }) => {
  test.setTimeout(600_000);
  const save = `m71-bank-${stamp}`;
  tool('e2e_m54_save.py', 'bank', save);
  await page.goto(`/game/${save}/products/bank`);
  await page.getByTestId('bank-charter').click();
  await expect(page.getByTestId('bank-status-north_america')).toContainText('decides in');
  // "Use a partner bank while one is decided"
  await page.getByTestId('bank-partner').click();
  await expect(page.getByTestId('bank-start').getByRole('alert')).toHaveCount(0);
  const status = (await page.getByTestId('bank-status-north_america').textContent()) ?? '';
  // Currency with no foreign revenue yet: in the menu, and found by search
  await page.goto(`/game/${save}/finance/currency`);
  await expect(page.locator('main')).not.toContainText('opens when');
  await page.getByTestId('palette-open').click();
  await page.getByTestId('palette-input').fill('hedge');
  await expect(page.getByTestId('palette-option').first()).toContainText('Currency');
  await page.keyboard.press('Escape');
  record('09-bank', { save, status });
});

test('card 10: media (overrule confirmed, no-service note, formatted quality)', async ({
  page,
}) => {
  test.setTimeout(900_000);
  const save = `m71-media-${stamp}`;
  tool('e2e_m55_save.py', 'media', save);
  await page.goto(`/game/${save}/products/studio`);
  await page.getByTestId('studio-offers').locator('[data-testid^="sign-"]').first().click();
  await expect(page.getByTestId('lead-row')).toHaveCount(1);
  const lead = (await page.getByTestId('lead-row').textContent()) ?? '';
  expect(lead).not.toContain('0.00');
  await page.getByTestId('greenlight-name').fill('Harbour Lights');
  // no service yet: the form says the title will be licensed out
  await expect(page.getByTestId('greenlight-no-service')).toBeVisible();
  await page.getByTestId('greenlight-lead').click();
  await page.getByRole('option').first().click();
  await page.getByTestId('greenlight-submit').click();
  await expect(page.getByTestId('slate-row').first()).toContainText('Harbour Lights');
  await page.getByTestId('slate-row').first().locator('[data-testid^="overrule-"]').click();
  const effect = (await page.getByTestId('overrule-effect').textContent()) ?? '';
  expect(effect).toContain('morale');
  await page.getByTestId('overrule-confirm-button').click();
  tool('e2e_m55_save.py', 'advance', save, '15');
  await page.goto(`/game/${save}/products/studio`);
  const released = (await page.getByTestId('released-row').first().textContent()) ?? '';
  expect(released).toMatch(/× a typical title/);
  record('10-media', { save, lead, effect, released });
});

test('card 12: the editor (estimate cancels, Start says why, start with progress)', async ({
  page,
}) => {
  test.setTimeout(600_000);
  const slug = `ev-replay-${stamp}`;
  await page.goto('/');
  await page.getByTestId('scenario-editor-link').click();
  await page.getByTestId('editor-start').selectOption('ev_maker');
  await page.getByTestId('editor-open-button').click();
  await expect(page.getByTestId('editor-label')).toHaveValue('The EV maker');
  const editor = (await page.locator('body').textContent()) ?? '';
  expect(editor).not.toMatch(/hardware_engineer|software_engineer/); // roles by name
  expect(editor).not.toContain('Range 1,9'); // years without a separator
  const cash = page.getByTestId('editor-cash');
  const before = Number((await cash.inputValue()).replace(/[^0-9]/g, ''));
  await cash.fill(String(before * 2));
  await page.getByTestId('editor-save-as-name').fill(slug);
  await page.getByTestId('editor-save-as').click();
  await expect(page.getByTestId('editor-message')).toHaveText(`Saved as ${slug}`);
  await page.getByTestId('editor-difficulty-button').click();
  await expect(page.getByTestId('editor-difficulty')).toContainText('Seed 1 of 3', {
    timeout: 30_000,
  });
  await page.getByTestId('editor-difficulty-cancel').click();
  await expect(page.getByTestId('editor-difficulty')).toContainText('Cancelled', {
    timeout: 60_000,
  });
  await page.getByTestId('editor-game-company').fill('');
  await expect(page.getByTestId('editor-start-blockers')).toContainText('Name the company');
  await page.getByTestId('editor-game-company').fill(`Claude Volts ${stamp}`);
  const button = (await page.getByTestId('editor-start-game-button').textContent()) ?? '';
  const started = Date.now();
  await page.getByTestId('editor-start-game-button').click();
  await expect(page.getByTestId('editor-start-progress')).toBeVisible();
  await expect(page).toHaveURL(/\/game\/[^/]+\/inbox$/, { timeout: 420_000 });
  const seconds = Math.round((Date.now() - started) / 1000);
  await expect(page.getByTestId('game-date')).toHaveText('Jan 2016');
  record('12-editor', { slug, button, seconds });
});

test('card 13: the long run (Holiday says why it stopped)', async ({ page }) => {
  test.setTimeout(900_000);
  const save = `m71-long-${stamp}`;
  tool('e2e_m54_save.py', 'bank', save);
  await page.goto(`/game/${save}/overview`);
  await expect(page.getByTestId('game-date')).not.toHaveText('…');
  const whatNext = (await page.getByTestId('what-next').textContent()) ?? '';
  await page.keyboard.press('h');
  const dialog = page.getByRole('dialog', { name: 'Go on holiday' });
  await dialog.getByTestId('holiday-months').fill('24');
  await dialog.getByText('Critical only').click();
  await dialog.getByTestId('holiday-start').click();
  const done = page.getByTestId('holiday-done');
  await expect(done).toBeVisible({ timeout: 600_000 });
  const reason = (await done.textContent()) ?? '';
  await page.goto(`/game/${save}/overview`);
  const after = (await page.getByTestId('what-next').textContent()) ?? '';
  record('13-long-run', { save, whatNext, reason, after });
});
