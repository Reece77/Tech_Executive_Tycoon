// A parent short of cash beside the businesses it owns (M78, formulas.md 72.5): the cash it has
// left, and what each unit can do for it: a dividend (with the regulator's approval it takes), a
// stake sold or the whole unit. Shown on Finance > Debt and the Bank screen. Figures are the API's.
import { Alert, Button, Group, NumberInput } from '@mantine/core';
import { useState } from 'react';
import { formatCount, formatMoneyShort, formatPercent } from '../lib/format';
import {
  useRunway,
  useSellBankStake,
  useSellUnit,
  useUnitDividend,
  type OwnedUnit,
} from '../hooks/scaleview';
import { Panel } from './ScreenState';
import { Term } from './Term';

const WORD: Record<OwnedUnit['kind'], string> = {
  bank: 'bank',
  insurer: 'insurer',
  subsidiary: 'subsidiary',
};

function UnitRow({ saveId, u }: { saveId: string; u: OwnedUnit }) {
  const id = `${u.kind}-${u.id}`;
  const dividend = useUnitDividend(saveId);
  const stake = useSellBankStake(saveId);
  const sell = useSellUnit(saveId);
  const [paid, setPaid] = useState<number | string>(Math.floor(u.dividend_paid_cents / 100));
  const [part, setPart] = useState<number | string>(Math.floor(u.stake_max * 100));
  const [sure, setSure] = useState(false);
  const problem = dividend.error ?? stake.error ?? sell.error;
  return (
    <li data-testid={`unit-${id}`} data-profitable={u.profitable} style={{ marginBottom: 10 }}>
      <strong>{u.name}</strong> ({WORD[u.kind]}, {formatPercent(u.share, 0)} yours):{' '}
      <span className={u.profitable ? 'tst-scale-good' : 'tst-scale-bad'}>
        {formatMoneyShort(u.month_profit_cents)} a month
      </span>
      , worth about {formatMoneyShort(u.public_value_cents)}
      <Group gap="xs" align="end" mt={4}>
        <NumberInput
          label="Dividend it pays ($)"
          size="xs"
          min={0}
          max={Math.floor(u.dividend_paid_cents / 100)}
          value={paid}
          onChange={setPaid}
          disabled={u.dividend_problem !== null}
          data-testid={`unit-dividend-amount-${id}`}
        />
        <Button
          size="compact-sm"
          disabled={u.dividend_problem !== null || Number(paid) <= 0 || dividend.isPending}
          data-testid={`unit-dividend-${id}`}
          onClick={() =>
            dividend.mutate({ kind: u.kind, id: u.id, amount_cents: Number(paid) * 100 })
          }
        >
          Take a dividend
        </Button>
        <span className="tst-muted" style={{ fontSize: 13 }}>
          {u.dividend_problem ??
            `up to ${formatMoneyShort(u.dividend_cents)} to you${u.dividend_approval ? `, once ${u.dividend_approval} approves` : ''}`}
        </span>
      </Group>
      {u.kind === 'bank' && u.stake_problem === null && (
        <Group gap="xs" align="end" mt={4}>
          <NumberInput
            label="Stake to sell (%)"
            size="xs"
            min={1}
            max={Math.floor(u.stake_max * 100)}
            value={part}
            onChange={setPart}
            data-testid={`unit-stake-amount-${id}`}
          />
          <Button
            size="compact-sm"
            variant="default"
            disabled={Number(part) <= 0 || stake.isPending}
            data-testid={`unit-stake-${id}`}
            onClick={() => stake.mutate({ bank_id: u.id, stake: Number(part) / 100 })}
          >
            Sell a stake
          </Button>
          <span className="tst-muted" style={{ fontSize: 13 }}>
            up to {formatPercent(u.stake_max, 0)} for about {formatMoneyShort(u.stake_price_cents)},
            and you keep control
          </span>
        </Group>
      )}
      {u.stake_problem !== null && (
        <div className="tst-muted" style={{ fontSize: 13 }}>
          Selling a stake: {u.stake_problem}
        </div>
      )}
      {u.sale_problem === null ? (
        <Group gap="xs" mt={4}>
          <Button
            size="compact-sm"
            variant="default"
            color="red"
            disabled={sell.isPending}
            data-testid={`unit-sell-${id}`}
            onClick={() => (sure ? sell.mutate({ kind: u.kind, id: u.id }) : setSure(true))}
          >
            {sure ? `Yes, sell ${u.name}` : `Sell it all for ${formatMoneyShort(u.sale_cents)}`}
          </Button>
          {sure && (
            <Button size="compact-sm" variant="subtle" onClick={() => setSure(false)}>
              Keep it
            </Button>
          )}
        </Group>
      ) : (
        <div className="tst-muted" style={{ fontSize: 13 }}>
          Selling it: {u.sale_problem}
        </div>
      )}
      {problem && <Alert color="red">{problem.message}</Alert>}
    </li>
  );
}

export function RunwayPanel({ saveId }: { saveId: string }) {
  const q = useRunway(saveId);
  const r = q.data;
  if (!r || r.units.length === 0) return null;
  const warned = r.warned_months.length > 0;
  return (
    <Panel title="Your cash and the businesses you own" testId="runway-panel">
      <p style={{ margin: '0 0 8px' }} data-testid="runway-text" data-warned={warned}>
        <Term term="scale.parent_runway">Your own cash</Term>: {formatMoneyShort(r.cash_cents)}
        {r.months === null
          ? ', and it is not running down.'
          : `, about ${formatCount(r.months, 1)} months at today's burn.`}{' '}
        {warned
          ? 'A business you own can keep the company alive: its profit is not in your cash until you act.'
          : ''}
      </p>
      <ul style={{ margin: 0, paddingLeft: 18 }}>
        {r.units.map((u) => (
          <UnitRow key={`${u.kind}-${u.id}`} saveId={saveId} u={u} />
        ))}
      </ul>
      <p className="tst-muted" style={{ fontSize: 13, margin: 0 }} data-testid="runway-loan">
        Borrowing against them:{' '}
        {r.loan_problem ?? `up to ${formatMoneyShort(r.loan_max_cents)} more on Finance › Debt`}.
        Each step takes {r.energy} energy.
      </p>
    </Panel>
  );
}
