// M71 (playtest 7): components, rendered to static markup (no DOM library, ADR-0001).
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { stepPath } from '../lib/tutorial';
import { CashChart } from './CashChart';

describe('the tutorial (sub-task 3)', () => {
  it("says the save's month, not January 2010 (P13)", () => {
    const html = renderToStaticMarkup(<CashChart history={[]} month="January 2013" />);
    expect(html).toContain('Press Continue to play January 2013.');
    expect(html).not.toContain('2010');
  });

  it('sends each step where it is done', () => {
    expect(stepPath({ screen: 'finance', path: 'capital/fundraising' })).toBe(
      'capital/fundraising',
    );
    expect(stepPath({ screen: 'recruitment', path: null })).toBe('recruitment');
    expect(stepPath({ screen: 'markets' })).toBe('markets');
  });
});
