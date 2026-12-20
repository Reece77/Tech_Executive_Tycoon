import type { Difficulty, SaveStart } from '../hooks/editor';
import { formatNumber } from './format';

// M71 (playtest 7 bugs 17 and 18): the editor says where a long job is and why Start waits.

/** Why "Start the game" is disabled, in the order to fix them; empty when it can start. */
export function startBlockers(s: {
  existing: boolean;
  checking: boolean;
  valid: boolean;
  refusals: number;
  company: string;
}): string[] {
  const out: string[] = [];
  if (!s.existing)
    out.push('Save the scenario first: a game keeps its own copy of the saved file.');
  if (s.checking) out.push('Checking the scenario…');
  else if (!s.valid)
    out.push(s.refusals > 0 ? 'Fix what is refused above.' : 'The scenario is not checked yet.');
  if (s.company.trim() === '') out.push('Name the company.');
  return out;
}

/** The difficulty estimate's line: where it is while it runs. */
export function estimateText(d: Difficulty): string {
  if (d.status === 'running') {
    const n = d.seeds.length;
    const at = d.seed_now === null || d.seed_now === undefined ? 0 : d.seeds.indexOf(d.seed_now);
    const where = d.month_label
      ? `${d.building ? 'building the world' : 'playing'}, ${d.month_label}`
      : 'starting';
    return `Seed ${at + 1} of ${n}: ${where}… ${d.results.length} done`;
  }
  if (d.status === 'cancelled')
    return `Cancelled after ${d.results.length} of ${d.seeds.length} seeds.`;
  if (d.status === 'failed') return `The estimate failed: ${d.error ?? ''}`;
  return `${d.difficulty ?? 'no goal'} · ${d.wins} of ${d.seeds.length} won · scores ${d.results
    .map((x) => x.score ?? '—')
    .join(', ')}`;
}

/** A new game being built: the line beside its progress bar. */
export function saveStartText(j: SaveStart): string {
  if (j.status === 'failed') return `Could not start the game: ${j.error ?? ''}`;
  if (j.status === 'done') return 'Opening the game…';
  if (j.months_total > 0)
    return `Building the world to the start: ${j.month_label ?? ''} (${j.months_done} of ${j.months_total} months)`;
  return 'Creating the save…';
}

/** A field's range from `editor.*` ("Range 1995 to 2030" for years, never "1,995"). */
export function rangeText(
  ranges: Record<string, { lo: number; hi: number }>,
  key: string,
  unit = '',
): string | undefined {
  const r = ranges[key];
  if (!r) return undefined;
  const fmt = key === 'start_years' ? (n: number) => String(n) : formatNumber;
  return `Range ${fmt(r.lo)} to ${fmt(r.hi)}${unit}`;
}

/** An option's label from the editor's lists (roles, categories), its key if none. */
export function optionLabel(options: { key: string; label: string }[], key: string): string {
  return options.find((o) => o.key === key)?.label ?? key;
}
