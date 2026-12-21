/// <reference types="node" />
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { formatMillions, formatQuantity, formatRatio } from './format';
import { whatNextHref } from './guides';
import { estimateText, optionLabel, rangeText, saveStartText, startBlockers } from './editor';
import { eventsHeaderText } from './inbox';
import { ALIASES, pathIsOpen, tabsOf, DESTINATIONS } from './nav';
import { conceptOptions, matchOptions } from './palette';
import { GUIDES } from './guides';
import { clearRecent, pushRecent, readRecent } from './recent';
import { continueEnabled, offerHref, type Offer } from './offers';
import { startButtonLabel, startYearOf } from './newgame';
import { guidanceResultText } from './public';
import type { LeadAction, Service } from '../hooks/media';
import {
  engagementNote,
  noServiceText,
  overruleText,
  reputationText,
  titleQualityText,
} from './media';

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

describe('guidance results (sub-task 5, P21)', () => {
  it('says no guidance was given rather than Miss', () => {
    expect(guidanceResultText('miss', false)).toMatch(/^No guidance given/);
    expect(guidanceResultText('miss', false)).not.toMatch(/^Miss/);
    expect(guidanceResultText('miss', true)).toMatch(/miss/i);
  });
});

describe('media (sub-task 5, P23 and P24)', () => {
  const overrule: LeadAction = {
    key: 'overrule',
    morale_min: 1.5,
    morale_typical: 15,
    morale_max: 30,
    reach_pct: 3,
    walk_below: 60,
  };
  it('says what an overrule costs before it is confirmed', () => {
    const text = overruleText(overrule, { name: 'Ana Ruiz', morale: 76 });
    expect(text).toContain("Ana Ruiz's morale (now 76) falls by 1.5 to 30 points");
    expect(text).toContain('about 15 for an average ego');
    expect(text).toContain('below 60 they may walk');
    expect(text).toContain('3% more of its audience');
  });
  it('formats quality and reputation, never a raw float', () => {
    expect(titleQualityText(1.2345)).toBe('1.23× a typical title');
    expect(reputationText(0)).toBe('none yet');
    expect(reputationText(0.42)).toBe('0.4');
  });
  it('explains an engagement of 0 when no title is on the service', () => {
    const s = { category: 'streaming', own_titles: 0, licensed_titles: 1 } as Service;
    expect(engagementNote(s)).toContain('1 of your released titles is licensed out');
    expect(engagementNote({ ...s, own_titles: 1 })).toBeNull();
    expect(noServiceText('series')).toContain('licensed out');
  });
});

describe('search (sub-task 6, playtest 7 card 2)', () => {
  const options = conceptOptions();
  it.each(['currency', 'hedge', 'supplier', 'negotiation'])('finds the concept "%s"', (q) => {
    expect(matchOptions(options, q).length).toBeGreaterThan(0);
  });
  it('finds every Guide entry by its title', () => {
    for (const [key, g] of Object.entries(GUIDES)) {
      const hit = matchOptions(options, g.title).map((o) => o.path);
      expect(hit).toContain(`guide/${key}`);
    }
  });
  it('resolves /rivals', () => {
    expect(ALIASES.rivals).toBe('competitors');
    expect(ALIASES['rivals/:rivalId']).toBe('competitors/:rivalId');
  });
});

describe('palette recents (sub-task 6, review 12 A54)', () => {
  it("clears a save's recents", () => {
    const store = new Map<string, string>();
    Object.defineProperty(globalThis, 'window', {
      value: {
        localStorage: {
          getItem: (k: string) => store.get(k) ?? null,
          setItem: (k: string, v: string) => store.set(k, v),
          removeItem: (k: string) => store.delete(k),
        },
      },
      configurable: true,
    });
    pushRecent('dev', { label: 'Ana', path: 'people/1', kind: 'person' });
    expect(readRecent('dev')).toHaveLength(1);
    clearRecent('dev');
    expect(readRecent('dev')).toHaveLength(0);
  });
});

describe('labels and text (sub-task 6, review 12 A56, playtest 7 bug 27)', () => {
  const src = (f: string) => readFileSync(join(__dirname, '..', f), 'utf8');
  it('formats quantities, millions and ratios in format.ts', () => {
    expect(formatQuantity(1250)).toBe('1,250');
    expect(formatQuantity(12.5)).toBe('12.5');
    expect(formatQuantity(0.07)).toBe('0.07');
    expect(formatMillions(1.234)).toBe('1.2M');
    expect(formatMillions(null)).toBe('—');
    expect(formatRatio(1.5)).toBe('1.50×');
  });
  it('keeps the spaces in "Hold a one-to-one with"', () => {
    expect(src('components/OneToOnePanel.tsx')).toMatch(
      /<span>\s*Hold a <Term term="talk.one_to_one">one-to-one<\/Term> with \{firstName\}\s*<\/span>/,
    );
  });
  it('separates the generations ("Oct 2001 · 4G", never "Oct 20014G")', () => {
    expect(src('screens/TelecomScreen.tsx')).toContain("{i > 0 ? ' · ' : ''}");
  });
  it('says "somewhere from X to Y", never "between X to Y"', () => {
    const text = src('components/NegotiationPanel.tsx');
    expect(text).toContain('is somewhere from');
    expect(text).not.toContain('lies between');
  });
});

describe('the editor (playtest 7 card 12)', () => {
  it('prints years without a thousands separator', () => {
    const ranges = { start_years: { lo: 1995, hi: 2030 }, cash_dollars: { lo: 0, hi: 5e9 } };
    expect(rangeText(ranges, 'start_years')).toBe('Range 1995 to 2030');
    expect(rangeText(ranges, 'cash_dollars', ' dollars')).toBe('Range 0 to 5,000,000,000 dollars');
    expect(rangeText(ranges, 'missing')).toBeUndefined();
  });

  it('names roles and categories, never their keys', () => {
    const roles = [{ key: 'hardware_engineer', label: 'Hardware engineer' }];
    expect(optionLabel(roles, 'hardware_engineer')).toBe('Hardware engineer');
    expect(optionLabel(roles, 'unknown_key')).toBe('unknown_key');
  });
});

describe('Continue waits for the open offers (P1)', () => {
  const ready = {
    loaded: true,
    offersKnown: true,
    advancing: false,
    ended: false,
    blocked: false,
    away: false,
  };
  it('is enabled once the game and its offers have loaded', () => {
    expect(continueEnabled(ready)).toBe(true);
  });
  it('waits while the offers are unknown, so a lapse is always asked about first', () => {
    expect(continueEnabled({ ...ready, offersKnown: false })).toBe(false);
  });
  it('keeps the earlier rules', () => {
    for (const key of ['advancing', 'ended', 'blocked', 'away'] as const) {
      expect(continueEnabled({ ...ready, [key]: true })).toBe(false);
    }
    expect(continueEnabled({ ...ready, loaded: false })).toBe(false);
  });
});
