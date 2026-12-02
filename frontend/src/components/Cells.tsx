import type { ReactNode } from 'react';
import {
  formatBpPercent,
  formatCount,
  formatMoney,
  formatMoneyShort,
  formatMoneyWhole,
  formatPercent,
  formatRatio,
} from '../lib/format';
import { Explain } from './Explain';

// M64: the shared table's cells (docs/ui/components.md). Every number goes through format.ts and
// every amount of money through formatMoney() and its short and whole forms, right-aligned in
// the numeric font. A missing value (null) shows as a dash. Display only.

const DASH = '—';

function Num({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <span className="tst-num" style={{ display: 'block', textAlign: 'right' }} data-testid={testId}>
      {children}
    </span>
  );
}

/** Money from integer cents: `cents` (default) "$1,234.56", `whole` "$1,235", `short` "$1.2k". */
export function MoneyCell({
  cents,
  form = 'whole',
  testId,
}: {
  cents: number | null | undefined;
  form?: 'cents' | 'whole' | 'short';
  testId?: string;
}) {
  if (cents === null || cents === undefined) return <Num testId={testId}>{DASH}</Num>;
  const text =
    form === 'short'
      ? formatMoneyShort(cents)
      : form === 'cents'
        ? formatMoney(cents)
        : formatMoneyWhole(cents);
  return <Num testId={testId}>{text}</Num>;
}

/** A count or measure: "1,367,560"; `digits` decimal places. */
export function NumberCell({
  value,
  digits = 0,
  suffix,
  testId,
}: {
  value: number | null | undefined;
  digits?: number;
  suffix?: string;
  testId?: string;
}) {
  if (value === null || value === undefined) return <Num testId={testId}>{DASH}</Num>;
  return (
    <Num testId={testId}>
      {formatCount(value, digits)}
      {suffix ?? ''}
    </Num>
  );
}

/** A percentage, from a share (0.153 -> "15.3%") or from basis points (1530 -> "15.30%"). */
export function PercentCell({
  share,
  bp,
  digits = 1,
  testId,
}: {
  share?: number | null;
  bp?: number | null;
  digits?: number;
  testId?: string;
}) {
  if (bp !== undefined && bp !== null) return <Num testId={testId}>{formatBpPercent(bp)}</Num>;
  if (share === undefined || share === null) return <Num testId={testId}>{DASH}</Num>;
  return <Num testId={testId}>{formatPercent(share, digits)}</Num>;
}

/** A ratio or index: "1.19×". */
export function RatioCell({
  value,
  testId,
}: {
  value: number | null | undefined;
  testId?: string;
}) {
  if (value === null || value === undefined) return <Num testId={testId}>{DASH}</Num>;
  return <Num testId={testId}>{formatRatio(value)}</Num>;
}

/** A value with its Explain button (M25): the driver breakdown of `metric` for `entity`. */
export function ExplainCell({
  children,
  metric,
  entity,
  label,
}: {
  children: ReactNode;
  metric: string;
  entity?: string | number | null;
  label?: string;
}) {
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 4,
        justifyContent: 'flex-end',
        width: '100%',
      }}
    >
      {children}
      <Explain metric={metric} entity={entity} label={label} />
    </span>
  );
}
