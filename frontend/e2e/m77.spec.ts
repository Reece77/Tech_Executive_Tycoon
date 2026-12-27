import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { continueMonth } from './helpers.ts';

// M77 flows (formulas.md 71): (a) read the year's expectations, get a board warning before the
// IPO's line and see its reason, then ask for an IPO window; (b) playtest 8's refusal at 46
// confidence, now with its reason; (c) add a release clause in a renewal and see the rival that
// approached them meet it. Saves come from tools/e2e_m77_save.py.
const STAMP = Date.now();

function fixture(...args: string[]): string {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  const [mode, ...rest] = args;
  return execFileSync(
    'uv',
    [
      'run',
      '--project',
      'backend',
      'python',
      'tools/e2e_m77_save.py',
      mode ?? '',
      saveDir,
      ...rest,
    ],
    { cwd: resolve(process.cwd(), '..'), shell: process.platform === 'win32' },
  ).toString();
}

test("(a) the year's expectations, a warning before the IPO line and its reason", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const save = `m77-warn-${STAMP}`;
  fixture('board', save, '57');
  await page.goto(`/game/${save}/board`);
  const year = page.getByTestId('board-year');
  await expect(year).toContainText('What the board expects of 2010');
  await expect(year.getByTestId('expectation-growth')).toContainText('Behind');
  await expect(year.getByTestId('expectation-growth')).toContainText('What would change its mind');
  await continueMonth(page);
  await page.goto(`/game/${save}/inbox`);
  const warning = page.getByText(/your board is wavering/i).first();
  await expect(warning).toBeVisible();
  await warning.click();
  await expect(page.getByText(/it expects growth of at least 120% a year/i).first()).toBeVisible();
  await page.goto(`/game/${save}/board`);
  await expect(page.getByTestId('board-line-ipo')).toContainText('needs 50 confidence');
  await page.getByTestId('ask-ipo').click();
  await expect(page.getByTestId('ask-ipo-answer')).toContainText('confidence is');
});

test('(b) a refused IPO names what the board expected and what it needs', async ({ page }) => {
  test.setTimeout(120_000);
  const save = `m77-refuse-${STAMP}`;
  fixture('board', save, '46');
  await page.goto(`/game/${save}/finance/fundraising`);
  const panel = page.getByTestId('ipo-panel');
  const reason = 'below 50 confidence, and it is at 46: it expects growth of at least 120% a year';
  await expect(panel.getByTestId('ipo-board-caution')).toContainText(reason);
  await panel.getByTestId('bank-option-morgan_stanley').click();
  await panel.getByTestId('hire-banks').click();
  await expect(panel.getByTestId('ipo-error')).toContainText(reason);
  await expect(panel.getByTestId('ipo-error')).toContainText('What would change its mind');
});

test('(c) a release clause in a renewal, met by the rival that approached them', async ({
  page,
}) => {
  test.setTimeout(180_000);
  const save = `m77-contract-${STAMP}`;
  const out = fixture('contract', save).trim().split('\n').pop() ?? '{}';
  const { person, rival } = JSON.parse(out) as { person: number; rival: string };
  await page.goto(`/game/${save}/people/${person}`);
  await expect(page.getByTestId('renewal-due')).toBeVisible();
  await expect(page.getByTestId('clause-choices')).toContainText('A non-compete is void');
  await page.getByTestId('clause-release_pct').click();
  await page.getByRole('option', { name: '100% of salary' }).click();
  await page
    .getByTestId('career-contract')
    .getByRole('button', { name: /Renew contract/ })
    .click();
  await expect(page.getByTestId('negotiation-status')).toContainText('open');
  const [skipped] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/skip') && r.request().method() === 'POST'),
    page.getByTestId('negotiation-skip').click(),
  ]);
  expect(skipped.ok(), await skipped.text()).toBeTruthy();
  await page.goto(`/game/${save}/people/${person}`);
  await expect(page.getByTestId('agreed-clauses')).toContainText('a rival must pay');
  await continueMonth(page); // the month the approach was made
  await continueMonth(page); // the rival decides on the fee, and they answer
  await page.goto(`/game/${save}/inbox`);
  await expect(page.getByText(`${rival} paid`).first()).toBeVisible();
});
