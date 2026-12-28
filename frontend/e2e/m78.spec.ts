import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';

// M78 flows (formulas.md 72): (a) open a spectrum bid and read its scale preview; (b) start an MVNO
// on another operator's network and sell on it; (c) a parent short of cash beside a profitable bank
// is warned and brings a dividend up. Saves: tools/e2e_m53_save.py's `telecom` (January 2018, a UK
// auction announced) and `network` (January 2020, a mobile line and no towers), and
// tools/e2e_m78_save.py's `runway` (February 2022, a chartered bank, a few weeks of cash).
test.describe.configure({ mode: 'serial' });

const stamp = Date.now();
const ANSWER = 60_000; // a screen's previews are worked out one after another

function tool(name: 'm53' | 'm78', ...args: string[]): void {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  const [mode, save, ...rest] = args;
  execFileSync(
    'uv',
    [
      'run',
      '--project',
      'backend',
      'python',
      `tools/e2e_${name}_save.py`,
      mode,
      saveDir,
      save,
      ...rest,
    ],
    { cwd: resolve(process.cwd(), '..'), stdio: 'inherit', shell: process.platform === 'win32' },
  );
}

test('(a) a spectrum bid shows its scale, time and cash first', async ({ page }) => {
  test.setTimeout(480_000);
  const save = `m78-bid-${stamp}`;
  tool('m53', 'telecom', save);
  await page.goto(`/game/${save}/products/telecom`);
  const auction = page.getByTestId('telecom-auctions').locator('[data-testid^="auction-"]').first();
  const id = (await auction.getAttribute('data-testid'))?.replace('auction-', '') ?? '';
  await page.getByTestId(`bid-blocks-${id}`).fill('2');
  const scale = `bid-scale-${id}`;
  // a preview is asked for once it is on the screen, and plays 15 years of the market
  await page.getByTestId(`${scale}-wait`).scrollIntoViewIfNeeded();
  await expect(page.getByTestId(`${scale}-verdict`)).toBeVisible({ timeout: ANSWER });
  await expect(page.getByTestId(`${scale}-scale`)).toContainText('customers');
  await expect(page.getByTestId(`${scale}-time`)).not.toBeEmpty();
  await expect(page.getByTestId(`${scale}-cash`)).toContainText('to build');
  await expect(page.getByTestId(`${scale}-have`)).toContainText('lenders would add');
  await expect(page.getByTestId(`${scale}-smaller`)).toContainText('network');
});

test('(b) start an MVNO and win customers with no spectrum', async ({ page }) => {
  test.setTimeout(480_000);
  const save = `m78-mvno-${stamp}`;
  tool('m53', 'network', save);
  await page.goto(`/game/${save}/products/telecom`);
  await page.getByTestId('mvno-region').click();
  await page.getByRole('option', { name: 'North America' }).click();
  await expect(page.getByTestId('mvno-scale-verdict')).toBeVisible({ timeout: ANSWER });
  await page.getByTestId('mvno-start').click();
  await expect(page.getByTestId('mvno-north_america')).toContainText("'s network since");
  tool('m53', 'advance', save, '3');
  await page.goto(`/game/${save}/products/telecom`);
  await expect(page.getByTestId('coverage-north_america')).toContainText("'s network");
  const row = page.getByTestId('telecom-region-row').filter({ hasText: 'North America' });
  await expect(row).not.toContainText(/(^|\D)0 of /); // it has won customers
});

test('(c) a runway warning beside a profitable bank, and its dividend', async ({ page }) => {
  test.setTimeout(600_000);
  const save = `m78-runway-${stamp}`;
  tool('m78', 'runway', save);
  await page.goto(`/game/${save}/products/bank`);
  await expect(page.getByTestId('runway-text')).toHaveAttribute('data-warned', 'true');
  const bank = page.locator('[data-testid^="unit-bank-"]').first();
  await expect(bank).toHaveAttribute('data-profitable', 'true');
  const id = (await bank.getAttribute('data-testid'))?.replace('unit-', '') ?? '';
  const cash = page.getByTestId('runway-text');
  const before = await cash.textContent();
  await page.getByTestId(`unit-stake-${id}`).click();
  await expect(cash).not.toHaveText(before ?? '');
  await page.goto(`/game/${save}/finance/debt`);
  await expect(page.getByTestId('runway-loan')).toContainText('Borrowing against them');
});
