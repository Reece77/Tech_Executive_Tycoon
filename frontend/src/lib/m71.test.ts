import { describe, expect, it } from 'vitest';
import { whatNextHref } from './guides';
import { offerHref, type Offer } from './offers';

// M71 (playtest 7): the game tells you what matters.

describe('offers (sub-task 1, P1)', () => {
  const offer: Offer = {
    kind: 'bridge',
    text: 'A bridge offer from your investors',
    deadline_label: 'it lapses when you press Continue',
    lapses_now: true,
    link_kind: 'finance',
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
  });
});
