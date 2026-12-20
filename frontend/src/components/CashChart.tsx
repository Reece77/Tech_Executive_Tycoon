import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { Overview } from '../hooks/api';
import { formatMoneyShort, formatMoneyWhole } from '../lib/format';

export function CashChart({
  history,
  month,
}: {
  history: Overview['history'];
  month: string; // the save's month (M71, P13: not always January 2010)
}) {
  if (history.length === 0) {
    return (
      <p className="tst-muted" style={{ margin: 0, fontSize: 14, minHeight: 120 }}>
        No month has closed yet. Press Continue to play {month}.
      </p>
    );
  }
  const last = history[history.length - 1];
  return (
    <div
      role="img"
      aria-label={`Cash and revenue at month end, ${history[0].date_label} to ${last.date_label}; now ${formatMoneyWhole(last.cash_cents)} cash and ${formatMoneyWhole(last.mrr_cents)} revenue`}
    >
      <ResponsiveContainer width="100%" height={240}>
        <LineChart data={history} margin={{ top: 16, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid stroke="var(--tst-rule)" vertical={false} />
          <XAxis
            dataKey="date_label"
            stroke="var(--tst-muted)"
            fontSize={11}
            fontFamily="var(--tst-font-mono)"
            tickFormatter={(label: string) => label.split(' ')[0]}
          />
          <YAxis
            stroke="var(--tst-muted)"
            fontSize={11}
            fontFamily="var(--tst-font-mono)"
            tickFormatter={(v: number) => formatMoneyShort(v)}
            width={64}
          />
          <Tooltip
            formatter={(v) => formatMoneyWhole(Number(v))}
            contentStyle={{
              background: 'var(--tst-panel)',
              border: '1px solid var(--tst-border)',
              fontFamily: 'var(--tst-font-mono)',
            }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line
            type="linear"
            dataKey="mrr_cents"
            name="Revenue (MRR)"
            stroke="var(--tst-good)"
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
          <Line
            type="linear"
            dataKey="cash_cents"
            name="Cash"
            stroke="var(--tst-accent)"
            strokeWidth={2.5}
            dot={{ r: 3.5, fill: 'var(--tst-accent)' }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
