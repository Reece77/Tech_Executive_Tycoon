import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { answerBlocking, continueMonth } from './helpers.ts';

// M76 flows (formulas.md 70): (a) name a deputy, the delegate resigns, the deputy steps up; then
// the deputy resigns with nobody named, and the area waits in Needs you until it is switched off;
// (b) a Holiday (the dialog's longest, two years) stops for a fall in headcount. Saves: tools/e2e_m76_save.py.
test.describe.configure({ mode: 'serial' });

const stamp = Date.now();
const DEPUTY = `m76-deputy-${stamp}`;
const FALL = `m76-fall-${stamp}`;

function fixture(kind: 'deputy' | 'fall' | 'resign', save: string) {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', 'tools/e2e_m76_save.py', kind, saveDir, save],
    { cwd: resolve(process.cwd(), '..'), stdio: 'inherit', shell: process.platform === 'win32' },
  );
}

test('(a) a named deputy steps up when the delegate resigns', async ({ page }) => {
  test.setTimeout(180_000); // three saves made or edited and two months
  fixture('deputy', DEPUTY);
  await page.goto(`/game/${DEPUTY}/automation`);
  const hiring = page.getByTestId('area-row').filter({ hasText: 'Hiring' });
  const owner = page.getByTestId('owner-hiring');
  const deputy = page.getByTestId('deputy-hiring');
  const leaver = await owner.inputValue();
  await deputy.click();
  const option = page.getByRole('option').filter({ hasText: 'Recruiter' }).first();
  const chosen = (await option.textContent()) ?? '';
  const name = chosen.split(' (')[0];
  expect(leaver).not.toContain(name);
  await option.click();
  await expect(deputy).toHaveValue(new RegExp(name));
  await expect(hiring.getByTestId('owner-morale-hiring')).toBeVisible();

  fixture('resign', DEPUTY);
  await continueMonth(page);
  await page.goto(`/game/${DEPUTY}/automation`);
  await expect(owner).toHaveValue(new RegExp(name));
  await expect(hiring).toContainText('Automated');
  await page.goto(`/game/${DEPUTY}/inbox`);
  await expect(page.getByText(`${name} now runs Hiring`).first()).toBeVisible();

  // Nobody is named for the new owner: the area waits for the player, and is never silent.
  fixture('resign', DEPUTY);
  await continueMonth(page);
  await page.goto(`/game/${DEPUTY}/overview`);
  await expect(page.getByTestId('what-next')).toContainText('Hiring');
  await page.goto(`/game/${DEPUTY}/automation`);
  await expect(page.getByTestId('vacant-hiring')).toContainText(`${name} left in`);
  await expect(page.getByTestId('digest-unowned')).toContainText('Hiring');
  await answerBlocking(page); // a critical event's modal would cover the button
  await page.getByTestId('switch-off-hiring').click();
  await expect(page.getByTestId('vacant-hiring')).toHaveCount(0);
});

test('(b) a long Holiday stops for a falling headcount', async ({ page }) => {
  test.setTimeout(240_000);
  fixture('fall', FALL);
  await page.goto(`/game/${FALL}/inbox`);
  await answerBlocking(page);
  await expect(page.getByTestId('game-date')).not.toHaveText('…');
  await page.keyboard.press('h');
  const dialog = page.getByRole('dialog', { name: 'Go on holiday' });
  await dialog.getByTestId('holiday-months').fill('24');
  await dialog.getByText('Critical only').click(); // as playtest 8's long run did
  await dialog.getByTestId('holiday-start').click();
  const done = page.getByTestId('holiday-done');
  await expect(done).toBeVisible({ timeout: 120_000 });
  await expect(done).toContainText('headcount has fallen from');
  await done.getByTestId('holiday-summary-link').click();
  await expect(page.getByTestId('working-pane')).toContainText('headcount has fallen from');
});
