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
