// M78 (formulas.md 72): the scale preview and the runway panel, rendered to static markup (no DOM
// library, ADR-0001) from the API's figures.
import { MantineProvider } from '@mantine/core';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import type { OwnedUnit, Runway, ScaleOrder, ScalePreview } from '../hooks/scaleview';
import { RunwayPanel } from './RunwayPanel';
import { ScalePreviewPanel } from './ScalePreview';

const SAVE = 's1';
const ORDER: ScaleOrder = { kind: 'mvno', region: 'north_america', host_id: 9 };

const PREVIEW: ScalePreview = {
  title: 'A line on a host network',
  verdict: 'beyond',
  text: 'This would need 4x your cash.',
  scale_text: '40,000 subscribers',
  limit_text: '4,000,000 subscribers',
  expected_text: null,
  months: null,
  capex_cents: 200_000_000,
  losses_cents: 300_000_000,
  need_cents: 500_000_000,
  cash_cents: 125_000_000,
  credit_cents: 0,
  assumptions: ['Prices stay as they are.'],
  smaller: [{ key: 'mvno', label: 'Rent a network', text: 'No spectrum or towers.' }],
};

const BANK: OwnedUnit = {
  kind: 'bank',
  id: 3,
  name: 'Fin Bank',
  profitable: true,
  month_profit_cents: 500_000_000,
  public_value_cents: 90_000_000_000,
  share: 1,
  dividend_cents: 0,
  dividend_paid_cents: 0,
  dividend_approval: null,
  dividend_problem: 'The bank needs its capital.',
  stake_max: 0.49,
  stake_price_cents: 30_000_000_000,
  stake_problem: null,
  sale_cents: 90_000_000_000,
  sale_problem: null,
};

function render(node: React.ReactElement, seed: (client: QueryClient) => void): string {
  const client = new QueryClient();
  seed(client);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MantineProvider>{node}</MantineProvider>
    </QueryClientProvider>,
  );
}

const preview = (p: ScalePreview) =>
  render(<ScalePreviewPanel saveId={SAVE} order={ORDER} />, (c) =>
    c.setQueryData(['saves', SAVE, 'scale-preview', JSON.stringify(ORDER)], p),
  );

const runway = (r: Partial<Runway>) =>
  render(<RunwayPanel saveId={SAVE} />, (c) =>
    c.setQueryData(['saves', SAVE, 'runway'], {
      cash_cents: 1_000_000_000,
      months: 2.4,
      warned_months: [6, 3],
      units: [BANK],
      loan_max_cents: 36_000_000_000,
      loan_problem: null,
      energy: 4,
      ...r,
    } satisfies Runway),
  );

describe('the scale preview', () => {
  it('says the scale, the time, the cash and the verdict', () => {
    const html = preview(PREVIEW);
    expect(html).toContain('data-verdict="beyond"');
    expect(html).toContain('This would need 4x your cash.');
    expect(html).toContain('40,000 subscribers, of 4,000,000 subscribers');
    expect(html).toContain('not within the years this looks at');
    expect(html).toContain('$5M: $2M to build and $3M of losses until then');
    expect(html).toContain('Prices stay as they are.');
  });

  it('offers the smaller ways in only where there are some', () => {
    expect(preview(PREVIEW)).toContain('Rent a network');
    expect(preview({ ...PREVIEW, smaller: [] })).not.toContain('Smaller ways in');
  });

  it('shows nothing until the order is complete', () => {
    expect(render(<ScalePreviewPanel saveId={SAVE} order={null} />, () => undefined)).not.toContain(
      'scale-preview',
    );
  });
});

describe('the runway panel', () => {
  it('warns a parent and offers what its bank can do', () => {
    const html = runway({});
    expect(html).toContain('data-warned="true"');
    expect(html).toContain('about 2.4 months');
    expect(html).toContain('data-profitable="true"');
    expect(html).toContain('data-testid="unit-stake-bank-3"');
    expect(html).toContain('data-testid="unit-sell-bank-3"');
    expect(html).toContain('The bank needs its capital.');
    expect(html).toContain('up to $360M more');
  });

  it('is quiet with cash to spare, and absent with no business to call on', () => {
    expect(runway({ months: null, warned_months: [] })).toContain('data-warned="false"');
    expect(runway({ units: [] })).not.toContain('runway-panel');
  });
});
