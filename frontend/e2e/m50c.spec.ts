import { expect, test } from '@playwright/test';
import { continueMonth } from './helpers.ts';

// M50c (formulas.md 60.8-60.11): a campaign begun in January 1995 from the new-game screen
// ("The web arrives, 1995"), advanced into 1996. The venture climate starts the boom at
// x 1.00 (NASDAQ's January 1995 level), and the campaign's standard end is December 2024.
test('start a 1995 game and advance into 1996', async ({ page }) => {
  test.setTimeout(300_000); // thirteen months played through the UI
  const company = `Dialtone ${Date.now()}`;
  await page.goto('/new');
  await page.getByTestId('company-name-input').fill(company);
  const year = page.getByTestId('start-year');
  await expect(year.locator('option[value="1995"]')).toHaveText(
    'January 1995: The web arrives, 1995',
  );
  await year.selectOption('1995');
  for (const key of ['ai', 'enterprise']) await page.getByTestId(`interest-${key}`).click();
  const start = page.getByTestId('start-game');
  await expect(start).toBeEnabled();
  await start.click();
  await expect(page).toHaveURL(/\/game\/[^/]+\/inbox$/);
  const save = new URL(page.url()).pathname.split('/')[2];
  await expect(page.getByTestId('game-date')).toHaveText('Jan 1995');

  await page.goto(`/game/${save}/finance/debt`);
  await expect(page.getByTestId('macro-climate-value')).toHaveText('x 1.00');
  for (let month = 0; month < 13; month++) await continueMonth(page);
  await expect(page.getByTestId('game-date')).toHaveText('Feb 1996');

  const campaign = await (await page.request.get(`/api/saves/${save}/campaign`)).json();
  expect(campaign.end_label).toBe('Dec 2024'); // 360 months from January 1995
});
