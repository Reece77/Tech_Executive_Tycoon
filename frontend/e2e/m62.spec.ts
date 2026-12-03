import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { api } from './helpers.ts';

// M62 flows (formulas.md 67): (a) the Rival Intelligence screen shows each strategic rival's
// analysts' guess, its stance toward you and its moves; (b) a price war in the news after the
// player undercuts a cost leader. The save comes from tools/e2e_m62_save.py (Rook in January
// 2026, selling a copy of the largest cost leader's product at 80% of its price).
test.describe.configure({ mode: 'serial' });

const stamp = Date.now();
const save = `m62-undercut-${stamp}`;

function tool(...args: string[]): void {
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  const [mode, name, ...rest] = args;
  execFileSync(
    'uv',
    [
      'run',
      '--project',
      'backend',
      'python',
      'tools/e2e_m62_save.py',
      mode,
      saveDir,
      name,
      ...rest,
    ],
    { cwd: resolve(process.cwd(), '..'), stdio: 'inherit', shell: process.platform === 'win32' },
  );
}

type Intel = {
  rivals: { company_id: number; name: string; stance_events: string[]; guess: string | null }[];
};

test('(a) the Rival Intelligence screen shows the analysts’ guesses', async ({ page }) => {
  test.setTimeout(600_000);
  tool('undercut', save);
  await page.goto(`/game/${save}/competitors`);
  await page.getByTestId('intelligence-link').click();
  await expect(page.getByTestId('intelligence-page')).toBeVisible();
  await expect(page.getByTestId('intel-row').first()).toBeVisible();
  await expect(page.getByTestId('intel-guess').first()).toContainText('confidence');
  await page.getByTestId('intel-open').first().click();
  await expect(page.getByTestId('intel-panel')).toContainText('Stance to you');
  await expect(page.getByTestId('intel-panel')).toContainText('Recent moves');
});

test('(b) a price war in the news after undercutting a cost leader', async ({ page, request }) => {
  test.setTimeout(900_000);
  tool('advance', save, '12');
  const intel = await api<Intel>(request, 'GET', `/saves/${save}/intelligence`);
  const rival = intel.rivals.find((r) => r.stance_events.some((e) => e.includes('price war')));
  if (!rival) throw new Error('no rival started a price war against the player');
  await page.goto(`/game/${save}/competitors/${rival.company_id}`);
  await expect(page.getByText(/started a price war on/).first()).toBeVisible();
  await page.goto(`/game/${save}/competitors/intelligence`);
  await page.getByRole('textbox').first().fill(rival.name);
  await page
    .getByTestId('intel-row')
    .filter({ hasText: rival.name })
    .getByTestId('intel-open')
    .click();
  await expect(page.getByTestId('intel-panel')).toContainText('a price war (theirs)');
});
