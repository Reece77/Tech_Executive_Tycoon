import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { answerBlocking } from '../helpers.ts';

// M76 close-out (docs/tasks/M76-the-game-speaks-up.md, sub-task 7): card 13 of playtest 8, the
// long run, re-played through the interface. On demand, out of `make e2e`:
//
//   cd frontend && pnpm exec playwright test -c playwright.playtest.config.ts m76-replay
//
// The practice save with a full team (tools/e2e_m27a_save.py auto) is automated with Automate
// everything, then played on Holiday (24 months, Critical only) for REPLAY_MONTHS. At each stop
// the player answers what blocks, reads What next, and hands vacant areas over again; for the
// first half no deputy is agreed to, for the second half every proposed one is. Every stop, the
// areas without an owner and what was said go to <TST_E2E_SAVE_DIR>/m76-replay/card-13.json.

const MONTHS = Number(process.env.REPLAY_MONTHS ?? 180);
const SAVE = `m76-replay-${Date.now()}`;
const OUT = resolve(process.env.TST_E2E_SAVE_DIR ?? '.', 'm76-replay');

interface Row {
  date: string;
  months: string;
  reason: string;
  staff: number;
  vacant: string[];
  events: string[];
  said: string;
  agreed: boolean;
}

async function handOver(page: Page): Promise<void> {
  const all = page.getByTestId('automate-all');
  if (!(await all.isEnabled())) return;
  await all.click();
  const dialog = page.getByRole('dialog', { name: 'Automate everything' });
  const confirm = dialog.getByTestId('automate-confirm');
  await expect(confirm).toBeVisible();
  if (await confirm.isEnabled()) {
    await confirm.click();
    await expect(dialog.or(dialog.getByRole('alert')).first()).toBeHidden({ timeout: 30_000 });
  } else {
    await page.keyboard.press('Escape');
  }
}

test('card 13: the long run is no longer silent', async ({ page }) => {
  test.setTimeout(3_600_000);
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  mkdirSync(OUT, { recursive: true });
  execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', 'tools/e2e_m27a_save.py', 'auto', saveDir, SAVE],
    { cwd: resolve(process.cwd(), '..'), stdio: 'inherit' },
  );
  await page.goto(`/game/${SAVE}/automation`);
  await handOver(page);
  const rows: Row[] = [];
  const get = async (path: string) => (await page.request.get(`/api/saves/${SAVE}/${path}`)).json();
  const start = (await get('overview')).turn as number;
  let now = start;
  while (now - start < MONTHS && rows.length < 150) {
    await page.goto(`/game/${SAVE}/overview`);
    await answerBlocking(page);
    await expect(page.getByTestId('game-date')).not.toHaveText('…');
    const done = page.getByTestId('holiday-done');
    if (await done.isVisible()) await done.getByRole('button').click(); // the last holiday's
    await expect(done).toHaveCount(0);
    await page.keyboard.press('h');
    const dialog = page.getByRole('dialog', { name: 'Go on holiday' });
    await dialog.getByTestId('holiday-months').fill('24');
    await dialog.getByText('Critical only').click();
    await dialog.getByTestId('holiday-start').click();
    await expect(done).toBeVisible({ timeout: 300_000 });
    const text = (await done.textContent()) ?? '';
    const overview = await get('overview');
    now = overview.turn as number;
    const areas = (await get('automation')).areas as { label: string; vacant: string | null }[];
    const vacant = areas.filter((a) => a.vacant).map((a) => a.label);
    await page.goto(`/game/${SAVE}/overview`);
    const next = page.getByTestId('what-next');
    await expect(next).not.toContainText('Loading');
    const said = ((await next.textContent()) ?? '').slice(0, 600);
    for (const label of vacant) expect(said).toContain(label); // nothing dies silently
    const events = ((await get('events')).open as { title: string; status: string }[])
      .filter((e) => e.status === 'open')
      .map((e) => e.title);
    const agreed = now - start >= MONTHS / 2;
    rows.push({
      date: (await page.getByTestId('game-date').textContent()) ?? '',
      months: /after (\d+) month/.exec(text)?.[1] ?? '',
      reason: /because (.*?)\.While/.exec(text)?.[1] ?? text,
      staff: overview.headcount as number,
      vacant,
      events,
      said,
      agreed,
    });
    writeFileSync(resolve(OUT, 'card-13.json'), JSON.stringify(rows, null, 2));
    if (vacant.length > 0)
      await page.screenshot({ path: resolve(OUT, `stop-${rows.length}.png`), fullPage: false });
    await page.goto(`/game/${SAVE}/automation`);
    await answerBlocking(page);
    await handOver(page);
    const accept = page.getByTestId('accept-deputies');
    if (agreed && (await accept.isVisible())) await accept.click();
    if (/over/.test(text) && /game is over/.test(text)) break;
  }
  expect(rows.length).toBeGreaterThan(0);
});
