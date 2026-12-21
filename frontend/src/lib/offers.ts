import type { components } from '../api/schema';

export type Offer = components['schemas']['OpenOfferOut'];

/** Where an offer is answered (M71): money on Capital › Fundraising, a person's page, Deals. */
export function offerHref(saveId: string, offer: Offer): string {
  const base = `/game/${saveId}`;
  switch (offer.link_kind) {
    case 'person':
      return offer.link_id ? `${base}/people/${offer.link_id}` : `${base}/people`;
    case 'deals':
      return `${base}/group/deals`;
    default:
      return `${base}/capital/fundraising`;
  }
}

/** What Continue waits on (M71, P1): the game loaded, no month playing, nothing blocking, no
 * holiday, and the open offers known, so an offer lapsing at this Continue is always asked
 * about first (before they load, a quick Continue played the month without asking). */
export function continueEnabled(s: {
  loaded: boolean;
  offersKnown: boolean;
  advancing: boolean;
  ended: boolean;
  blocked: boolean;
  away: boolean;
}): boolean {
  return s.loaded && s.offersKnown && !s.advancing && !s.ended && !s.blocked && !s.away;
}
