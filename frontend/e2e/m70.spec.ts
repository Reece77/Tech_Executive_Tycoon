import { expect, test, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { api, continueMonth } from './helpers.ts';

// M70 flows (formulas.md 69): (a) sign a careers partnership, see April's class, take an intern
// and offer a graduate place; (b) book a course; (c) assign a scout, set them watching a student
// and see the report's potential range narrow over three months. One save from
// tools/e2e_m70_save.py (`talent`, the practice save pt-talent: April 2012, a stage-3 company with
// an unassigned scout), played in that order.
test.describe.configure({ mode: 'serial' });

const save = `m70-talent-${Date.now()}`;
let ids: { scout: number; engineer: number } | null = null;

function ensure(): { scout: number; engineer: number } {
  if (ids) return ids;
  const saveDir = process.env.TST_E2E_SAVE_DIR;
  if (!saveDir) throw new Error('playwright.config.ts sets TST_E2E_SAVE_DIR');
  const out = execFileSync(
    'uv',
    ['run', '--project', 'backend', 'python', 'tools/e2e_m70_save.py', 'talent', saveDir, save],
    { cwd: resolve(process.cwd(), '..'), shell: process.platform === 'win32' },
  ).toString();
  ids = JSON.parse(out.trim().split('\n').pop() ?? '{}') as { scout: number; engineer: number };
  return ids;
}

type Prospect = { person_id: number; name: string; source: string };
type Talent = {
  prospects: Prospect[];
  scouts: { person_id: number; name: string }[];
  staff: { person_id: number; name: string }[];
  interns: { person_id: number }[];
};

async function talent(page: Page): Promise<Talent> {
  return api<Talent>(page.request, 'GET', `/saves/${save}/talent`);
}

async function pick(page: Page, testId: string, option: string | RegExp) {
  await page.getByTestId(testId).click();
  await page.getByRole('option', { name: option }).click();
}

function need<T>(x: T | undefined, what: string): T {
  if (x === undefined) throw new Error(`no ${what}`);
  return x;
}

function width(text: string | null): number {
  const m = /(\d+)\s*–\s*(\d+)/.exec(text ?? '');
  if (!m) return 0; // a single number: the range has closed
  return Number(m[2]) - Number(m[1]);
}

test('(a) a careers partnership, an intern and a graduate place', async ({ page }) => {
  test.setTimeout(300_000);
  ensure();
  await page.goto(`/game/${save}/recruitment/universities`);
  await expect(page.getByTestId('students-empty')).toBeVisible();
  await page.getByTestId('careers-stanford').click();
  await expect(page.getByTestId('careers-stanford')).toHaveText('Signed');
  // April's class arrives with April's month: the player acts on it in May.
  await continueMonth(page);
  await page.goto(`/game/${save}/recruitment/universities`);
  const t = await talent(page);
  const student = need(
    t.prospects.find((p) => p.source === 'student'),
    'student in the class',
  );
  const graduate = need(
    t.prospects.find((p) => p.source === 'graduate'),
    'graduate in the class',
  );
  await page.getByTestId(`take-intern-${student.person_id}`).click();
  await expect(page.getByTestId(`intern-${student.person_id}`)).toContainText(student.name);
  await page.getByTestId(`offer-place-${graduate.person_id}`).click();
  await expect(page.getByTestId(`place-${graduate.person_id}`)).toContainText('Sep 2012');
});

test('(b) book a course', async ({ page }) => {
  test.setTimeout(120_000);
  const { engineer } = ensure();
  await page.goto(`/game/${save}/recruitment/training`);
  const t = await talent(page);
  const person = need(
    t.staff.find((s) => s.person_id === engineer),
    'engineer free to train',
  );
  await pick(page, 'course-person', person.name); // the option reads 'name, role'
  await page.getByTestId('course-book').click();
  await expect(page.getByTestId('course-row')).toContainText(person.name);
});

test('(c) a scout watches a student and the range narrows', async ({ page }) => {
  test.setTimeout(420_000);
  const { scout } = ensure();
  await page.goto(`/game/${save}/recruitment/scouting`);
  const before = await talent(page);
  const name = need(
    before.scouts.find((s) => s.person_id === scout),
    'scout',
  ).name;
  await pick(page, 'scout-pick', name);
  await pick(page, 'scout-region', 'North America');
  await page.getByTestId('scout-assign').click();
  await expect(page.getByTestId('scout-row')).toContainText('North America');

  // a student of April's class who is not interning: shortlist them and set the scout watching
  await page.goto(`/game/${save}/recruitment/shortlist`);
  const t = await talent(page);
  const interns = new Set(t.interns.map((i) => i.person_id));
  const watched = need(
    t.prospects.find((p) => p.source === 'student' && !interns.has(p.person_id)),
    'student to watch',
  );
  const id = watched.person_id;
  await page.getByTestId(`prospect-shortlist-${id}`).click();
  await expect(page.getByTestId(`prospect-shortlist-${id}`)).toHaveText('Listed');
  await page.getByTestId(`prospect-open-${id}`).click();
  await expect(page.getByTestId('prospect-detail')).toContainText(watched.name);
  await pick(page, 'watch-scout', name);
  await page.getByTestId('watch').click();
  await expect(page.getByTestId('stop-watching')).toBeVisible();

  const widths: number[] = [];
  for (let month = 1; month <= 3; month++) {
    await continueMonth(page);
    await page.goto(`/game/${save}/recruitment/shortlist`);
    await page.getByTestId(`prospect-open-${id}`).click();
    const report = page.getByTestId(`compare-report-${scout}-potential`);
    await expect(report).toBeVisible();
    await expect(page.getByTestId('prospect-detail')).toContainText(`${month} months`);
    widths.push(width(await report.textContent()));
  }
  expect(widths[2], `the report narrows: ${widths.join(', ')}`).toBeLessThan(widths[0]);
  // the Scouting screen lists the report with the months watched
  await page.goto(`/game/${save}/recruitment/scouting`);
  await expect(page.getByTestId('report').first()).toContainText('3 months watched');
});
