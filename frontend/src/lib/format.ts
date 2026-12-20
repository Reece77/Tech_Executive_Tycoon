// Display formatting only. Money arrives from the API as integer cents.

const groupFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });

/** 4800000 -> "$48,000.00"; -150 -> "-$1.50". Integer math, so no float rounding. */
export function formatMoney(cents: number): string {
  if (!Number.isSafeInteger(cents)) {
    throw new RangeError(`formatMoney expects integer cents, got ${cents}`);
  }
  const sign = cents < 0 ? '-' : '';
  const abs = Math.abs(cents);
  const dollars = Math.trunc(abs / 100);
  const rest = abs % 100;
  return `${sign}$${groupFormat.format(dollars)}.${String(rest).padStart(2, '0')}`;
}

/** Compact form for chart axes: 4800000 -> "$48k", 150000000 -> "$1.5M", 191000000000 ->
 * "$1.9B". */
export function formatMoneyShort(cents: number): string {
  const sign = cents < 0 ? '-' : '';
  const dollars = Math.abs(cents) / 100;
  if (dollars >= 1_000_000_000) return `${sign}$${trim(dollars / 1_000_000_000)}B`;
  if (dollars >= 1_000_000) return `${sign}$${trim(dollars / 1_000_000)}M`;
  if (dollars >= 1_000) return `${sign}$${trim(dollars / 1_000)}k`;
  return `${sign}$${trim(dollars)}`;
}

function trim(value: number): string {
  return value.toFixed(1).replace(/\.0$/, '');
}

/** Runway in months from the API; null means profitable: this month's revenue covers
 * its projected costs (formulas.md 14.1). */
export function formatRunway(months: number | null): string {
  if (months === null) return 'Profitable';
  return `${months} month${months === 1 ? '' : 's'}`;
}

/** Whole dollars for tiles and tables: 25140000 -> "$251,400" (half-cent rounding is display only). */
export function formatMoneyWhole(cents: number): string {
  if (!Number.isSafeInteger(cents)) {
    throw new RangeError(`formatMoneyWhole expects integer cents, got ${cents}`);
  }
  const sign = cents < 0 ? '-' : '';
  const dollars = Math.round(Math.abs(cents) / 100);
  return `${sign}$${groupFormat.format(dollars)}`;
}

/** Typed dollars to integer cents by string math: "$1,000.5" -> 100050; invalid -> 0. */
export function parseDollars(text: string): number {
  const digits = text.replace(/[$,\s]/g, '');
  if (!/^\d+(\.\d{1,2})?$/.test(digits)) return 0;
  const [whole, frac = ''] = digits.split('.');
  return Number(whole) * 100 + Number(frac.padEnd(2, '0'));
}

/** Basis points as a percentage, by integer math: 50 -> "0.50%", 1000 -> "10.00%". */
export function formatBpPercent(bp: number): string {
  const sign = bp < 0 ? '-' : '';
  const abs = Math.abs(Math.trunc(bp));
  return `${sign}${Math.trunc(abs / 100)}.${String(abs % 100).padStart(2, '0')}%`;
}

/** A ratio from the API: 1.0438 -> "1.04×". */
export function formatRatio(ratio: number): string {
  return `${ratio.toFixed(2)}×`;
}

/** 1 -> "1 month", 4 -> "4 months". */
export function formatMonths(months: number): string {
  return `${months} month${months === 1 ? '' : 's'}`;
}

/** Morale and other 0-100 floats are shown as whole numbers. */
export function formatWhole(value: number): string {
  return String(Math.round(value));
}

/** "senior" -> "Senior", "job_post" -> "Job post". */
export function humanize(key: string): string {
  const text = key.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** "38.2 MB", "640 KB": a file size (M7b saves). */
export function formatBytes(bytes: number): string {
  if (bytes >= 1_000_000) return `${(bytes / 1_000_000).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1000))} KB`;
}

/** A wall-clock time from the API (ISO, UTC) in the player's locale: "30 Oct 2026, 14:02". */
export function formatWhen(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/** The company score's parts in a line (M15b, 30.1). */
export function scoreNote(s: {
  value_points: number;
  growth_points: number;
  profit_points: number;
  leadership_points: number;
  reputation_points: number;
  last_december: number | null;
}): string {
  const parts = [
    `value ${Math.round(s.value_points)}`,
    `growth ${Math.round(s.growth_points)}`,
    `profit ${Math.round(s.profit_points)}`,
    `leading ${Math.round(s.leadership_points)}`,
    `reputation ${Math.round(s.reputation_points)}`,
  ].join(', ');
  return s.last_december == null ? parts : `${parts}; last December ${s.last_december}`;
}

/** M64: a count with thousands separators, fixed to the en-US grouping so every screen reads
 * the same ("1,367,560"); `digits` decimal places (default none). */
export function formatCount(value: number, digits = 0): string {
  return value.toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

/** M66: a small cost in cents that may hold fractions (the AI's spend): 3.5 -> "3.50¢", 250 -> "$2.50". */
export function formatFineCents(cents: number): string {
  return cents >= 100 ? `$${formatCount(cents / 100, 2)}` : `${formatCount(cents, 2)}¢`;
}

/** M66: a plain number with as many decimals as it has (up to 3): 1500 -> "1,500", 0.05 -> "0.05". */
export function formatNumber(value: number): string {
  return value.toLocaleString('en-US', { maximumFractionDigits: 3 });
}

/** M64: a share as a percentage: 0.153 -> "15.3%" (`digits` places, default 1). */
export function formatPercent(share: number, digits = 1): string {
  return `${(share * 100).toFixed(digits)}%`;
}

/** M66: a change with its sign: 3 -> "+3", -1.25 -> "-1.3" (`digits` places), 0 -> "0". */
export function formatSigned(value: number, digits = 0): string {
  const text = formatCount(Math.abs(value), digits);
  if (Number(text.replace(/,/g, '')) === 0) return formatCount(0, digits);
  return `${value < 0 ? '-' : '+'}${text}`;
}

/** M66: a value the API already gives in percent: 15.3 -> "15.3%" (`digits` places). */
export function formatPercentValue(value: number, digits = 1): string {
  return `${formatCount(value, digits)}%`;
}

/** M66: a change in a share with its sign: 0.012 -> "+1.2%", -0.05 -> "-5.0%". */
export function formatSignedPercent(share: number, digits = 1): string {
  return `${formatSigned(share * 100, digits)}%`;
}

/** M66 (from lib/org.ts's `pct`): a signed percentage the API computed, already in percent:
 * 5 -> "+5%", -5.25 -> "−5.3%" (a true minus sign, one place, ".0" dropped). Display only. */
export function formatSignedPct(value: number): string {
  const text = formatCount(Math.abs(value), 1).replace(/\.0$/, '');
  return `${value < 0 ? '−' : '+'}${text}%`;
}

/** M71 (review 12 A56): a quantity or a unit price that may be small: whole at 100 and above,
 * otherwise up to two decimal places without trailing zeros (12.5, 0.07, 1,250). */
export function formatQuantity(value: number): string {
  if (value >= 100) return formatCount(value);
  return formatCount(value, 2).replace(/\.?0+$/, '');
}

/** M71 (review 12 A56): millions from the API, one decimal: 1.234 -> "1.2M"; none -> "—". */
export function formatMillions(value: number | null | undefined): string {
  return value === null || value === undefined ? '—' : `${formatCount(value, 1)}M`;
}
