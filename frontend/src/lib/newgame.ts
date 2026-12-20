import type { ModeChoice } from '../components/ModePicker';

/** M71 (playtest 7 bug 10): the year a new game starts in, for the start button. Every start
 * begins in January of its year (the engine's rule); a historical scenario starts in its own
 * year, a Sandbox in its chosen one, a campaign in the start year picked. */
export function startYearOf(
  mode: ModeChoice,
  campaignYear: number,
  historical: readonly { key: string; year: number }[],
): number {
  if (mode.kind === 'historical')
    return historical.find((h) => h.key === mode.key)?.year ?? campaignYear;
  if (mode.kind === 'sandbox') return mode.sandbox.start_year;
  return campaignYear;
}

export function startButtonLabel(year: number): string {
  return `Start in January ${year}`;
}
