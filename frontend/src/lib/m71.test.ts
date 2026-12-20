import { describe, expect, it } from 'vitest';
import { whatNextHref } from './guides';
import { estimateText, saveStartText, startBlockers } from './editor';
import { eventsHeaderText } from './inbox';
import { pathIsOpen, tabsOf, DESTINATIONS } from './nav';
import { offerHref, type Offer } from './offers';
import { startButtonLabel, startYearOf } from './newgame';

// M71 (playtest 7): the game tells you what matters.

describe('offers (sub-task 1, P1)', () => {
  const offer: Offer = {
    kind: 'bridge',
    text: 'A bridge offer from your investors',
    deadline_label: 'it lapses when you press Continue',
    lapses_now: true,
    link_kind: 'fundraising',
    link_id: 1,
  };
  it('links each offer to where it is answered', () => {
    expect(offerHref('s', offer)).toBe('/game/s/capital/fundraising');
    expect(offerHref('s', { ...offer, kind: 'approach', link_kind: 'person', link_id: 7 })).toBe(
      '/game/s/people/7',
    );
    expect(offerHref('s', { ...offer, kind: 'deal', link_kind: 'deals', link_id: null })).toBe(
      '/game/s/group/deals',
    );
  });
  it("sends What next's blocked deal to Deals", () => {
    const item = { key: 'offer', text: 't', link_kind: 'deals', link_id: null, link_key: null };
    expect(whatNextHref('s', item)).toBe('/game/s/group/deals');
    expect(whatNextHref('s', { ...item, link_kind: 'fundraising' })).toBe(
      '/game/s/capital/fundraising',
    );
  });
});

describe('the Events header states the rule Continue applies (sub-task 2, P25)', () => {
  it('never says majors take their first choice when they block', () => {
    // Interruptions at major (the default): one major blocks, one minor goes at Continue
    expect(eventsHeaderText(2, 1)).toBe(
      '2 events to answer. 1 must be answered before Continue; the others take their first choice at it.',
    );
    expect(eventsHeaderText(1, 1)).toBe('1 event to answer. It must be answered before Continue.');
    // Interruptions at critical only: nothing blocks
    expect(eventsHeaderText(2, 0)).toBe(
      '2 events to answer. Each takes its first choice at Continue.',
    );
    expect(eventsHeaderText(0, 0)).toBe('No events to answer this month.');
  });
});

describe('Currency (sub-task 5, P16)', () => {
  it('is a tab of Accounts and open before any foreign revenue', () => {
    // P16: "Accounts (tabs: Statements, Divisions)"; Ctrl K "Currency" found nothing
    expect(pathIsOpen('finance/currency', new Set())).toBe(true);
    const accounts = DESTINATIONS.find((d) => d.key === 'accounts');
    expect(accounts && tabsOf(accounts).map((t) => t.label)).toContain('Currency');
  });
});

describe('the start button (sub-task 5, P10)', () => {
  const hist = [{ key: 'cash_out_before_the_crash', year: 1998 }];
  it('names the start year of the game it makes', () => {
    // P10: "Start in January 2010" for a 2000 start or the dot-com scenario
    expect(startButtonLabel(startYearOf({ kind: 'campaign' }, 2000, hist))).toBe(
      'Start in January 2000',
    );
    const scenario = { kind: 'historical' as const, key: 'cash_out_before_the_crash' };
    expect(startButtonLabel(startYearOf(scenario, 2010, hist))).toBe('Start in January 1998');
  });
});

describe('the editor (sub-task 5, P17 and P18)', () => {
  it('says why Start the game waits', () => {
    // P17: "fill Company name: Start stays disabled" with no reason
    const ok = { existing: true, checking: false, valid: true, refusals: 0, company: 'Volt' };
    expect(startBlockers(ok)).toEqual([]);
    expect(startBlockers({ ...ok, checking: true })).toEqual(['Checking the scenario…']);
    expect(startBlockers({ ...ok, valid: false, refusals: 2, company: ' ' })).toEqual([
      'Fix what is refused above.',
      'Name the company.',
    ]);
  });
  it('shows where the estimate is, and that it was cancelled', () => {
    const base = {
      job_id: 'j',
      seeds: [1, 2, 3],
      results: [],
      wins: 0,
      difficulty: null,
      error: null,
    };
    expect(
      estimateText({
        ...base,
        status: 'running',
        seed_now: 2,
        month_label: 'Mar 2014',
        building: true,
      }),
    ).toBe('Seed 2 of 3: building the world, Mar 2014… 0 done');
    expect(estimateText({ ...base, status: 'cancelled', building: false })).toBe(
      'Cancelled after 0 of 3 seeds.',
    );
  });
  it('shows the world months of a new game', () => {
    const job = {
      job_id: 'j',
      status: 'running' as const,
      months_done: 24,
      months_total: 72,
      month_label: 'Jan 2012',
    };
    expect(saveStartText(job)).toBe('Building the world to the start: Jan 2012 (24 of 72 months)');
  });
});
