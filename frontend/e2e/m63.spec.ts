import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { continueMonth } from './helpers.ts';

// M63 flows (formulas.md 68): (a) a contract talk at renewal, from the person's Career panel;
// (b) a raise promised in a one-to-one for their stated wish, kept by a raise, with its morale
// reason. The save comes from tools/e2e_m63_save.py (`people`: a new company with two
// engineers, one up for renewal and one who has said they want better pay). The API server runs
// conversations on the mock adapter (playwright.config.ts); the talks play in template mode.
test.describe.configure({ mode: 'serial' });

const save = `m63-people-${Date.now()}`;
let people: { renewal: number; wish: number } | null = null;

function ensure(): { renewal: number; wish: number } {
  if (people) return people;
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  const out = execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', 'tools/e2e_m63_save.py', 'people', saveDir, save],
    { cwd: resolve(process.cwd(), '..'), shell: process.platform === 'win32' },
  ).toString();
  people = JSON.parse(out.trim().split('\n').pop() ?? '{}') as { renewal: number; wish: number };
  return people;
}

async function templateMode(page: Page) {
  const current = await (await page.request.get('/api/settings/llm')).json();
  const res = await page.request.put('/api/settings/llm', {
    data: {
      adapter: current.adapter,
      monthly_budget_cents: current.budget_cents,
      model_events: current.model_events,
      model_story: current.model_story,
      conversation_mode: 'template',
    },
  });
  expect(res.ok()).toBeTruthy();
}

test('(a) a contract talk at renewal', async ({ page }) => {
  test.setTimeout(300_000);
  const { renewal } = ensure();
  await page.goto(`/game/${save}/overview`);
  await templateMode(page);
  await page.goto(`/game/${save}/people/${renewal}`);
  await expect(page.getByTestId('career-panel')).toBeVisible();
  await expect(page.getByTestId('renewal-due')).toBeVisible();
  await page.getByTestId('open-negotiation-contract').click();
  await expect(page.getByTestId('negotiation-subject')).toContainText('renewal');
  await expect(page.getByTestId('negotiation-status')).toContainText('open');
  const [skipped] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/skip') && r.request().method() === 'POST'),
    page.getByTestId('negotiation-skip').click(),
  ]);
  expect(skipped.ok(), await skipped.text()).toBeTruthy();
  await expect(page.getByTestId('negotiation-status')).toContainText('Skipped');
  await page.goto(`/game/${save}/people/${renewal}`);
  await expect(page.getByTestId('career-contract')).toContainText('Runs to');
  await expect(page.getByTestId('renewal-due')).toHaveCount(0);
});

test('(b) a promise kept and its morale reason', async ({ page }) => {
  test.setTimeout(300_000);
  const { wish } = ensure();
  await page.goto(`/game/${save}/overview`);
  await templateMode(page);
  await page.goto(`/game/${save}/people/${wish}`);
  await expect(page.getByTestId('career-stated')).toContainText('better pay');
  await page.getByTestId('one-to-one-open').click();
  await expect(page.getByTestId('talk-room')).toBeVisible();
  await expect(page.getByTestId('talk-mode')).toContainText('Template mode');
  while (await page.getByTestId('talk-send').isVisible()) {
    const before = await page.getByTestId('talk-answer').count();
    const promise = page.getByTestId('talk-move-promise');
    await ((await promise.isEnabled()) ? promise : page.getByTestId('talk-move-listen')).click();
    await page.getByTestId('talk-send').click();
    await expect(page.getByTestId('talk-answer')).toHaveCount(before + 1);
  }
  await page.goto(`/game/${save}/people/${wish}`);
  const promise = page.getByTestId('career-promise');
  await expect(promise).toHaveCount(1);
  await expect(promise).toContainText('open');
  await expect(promise).toContainText('raise');
  // Keep it: a raise to the promised salary or more ($132,000 on $120,000).
  await page.getByTestId('give-raise').click();
  await page.getByTestId('raise-salary').fill('135000');
  await page.getByTestId('confirm-raise').click();
  await expect(page.getByTestId('raise-dialog')).toHaveCount(0);
  await continueMonth(page);
  await page.goto(`/game/${save}/people/${wish}`);
  await expect(page.getByTestId('career-promise')).toContainText('kept');
  await expect(page.getByTestId('reasons-year')).toContainText('a promise kept');
});
