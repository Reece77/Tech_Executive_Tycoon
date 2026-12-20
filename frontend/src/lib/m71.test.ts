import { describe, expect, it } from 'vitest';
import { whatNextHref } from './guides';
import { eventsHeaderText } from './inbox';
import { offerHref, type Offer } from './offers';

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
