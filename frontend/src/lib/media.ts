// M71 (playtest 7 bugs 23 and 24): media's words. Figures come from the API; nothing is
// computed here but the wording.
import type { LeadAction, Service } from '../hooks/media';
import { formatCount, formatNumber } from './format';

/** The overrule confirmation: what the lead loses, over every ego (the lead's own is hidden). */
export function overruleText(
  a: LeadAction,
  lead: { name: string; morale: number | null } | undefined,
): string {
  const who = lead?.name ?? 'The lead';
  const now = lead?.morale !== null && lead?.morale !== undefined ? ` (now ${lead.morale})` : '';
  return (
    `You take the commercial cut over ${who}'s: the title reaches ${formatNumber(a.reach_pct)}% ` +
    `more of its audience. ${who}'s morale${now} falls by ${formatNumber(a.morale_min)} to ` +
    `${formatCount(a.morale_max, 0)} points, about ${formatCount(a.morale_typical, 0)} for an ` +
    `average ego; below ${formatCount(a.walk_below, 0)} they may walk to a rival, and a lead's ` +
    `morale lowers the title's quality.`
  );
}

/** A released title's quality multiplier: 1.00x is a typical title. */
export function titleQualityText(q: number | null | undefined): string {
  return q === null || q === undefined ? '—' : `${formatCount(q, 2)}× a typical title`;
}

/** A lead's reputation (0 until a hit): it raises their fee. */
export function reputationText(r: number): string {
  return r === 0 ? 'none yet' : formatCount(r, 1);
}

/** Why a video service's engagement reads what it does. */
export function engagementNote(s: Service): string | null {
  if (s.category !== 'streaming' || s.own_titles > 0) return null;
  const licensed =
    s.licensed_titles > 0
      ? ` ${s.licensed_titles} of your released titles ${s.licensed_titles === 1 ? 'is' : 'are'} licensed out and ${s.licensed_titles === 1 ? "doesn't" : "don't"} feed it.`
      : '';
  return (
    `No title of yours is on this service yet, so its engagement stays near 0.${licensed} ` +
    'Green-light a series or film "On your own service" to feed it.'
  );
}

/** The green-light form's window when the studio has no video service. */
export function noServiceText(kind: string): string {
  return `You have no streaming service of your own: this ${kind} will be licensed out and won't feed one.`;
}
