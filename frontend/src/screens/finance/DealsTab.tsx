// Finance > Deals (M14, formulas.md 28): open offers and antitrust reviews (with a remedy or
// walking away), closed acquisitions with integration progress (people kept, let go and
// departed), and kept brands with their directive. Every value comes from the API.
import { Button, SegmentedControl } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useMemo } from 'react';
import { Link } from 'react-router';
import { MoneyCell } from '../../components/Cells';
import { DataTable } from '../../components/DataTable';
import { EmptyState, LoadError, Loading, Panel } from '../../components/ScreenState';
import { useMna, useMnaAction, type Mna, type MnaDeal } from '../../hooks/api';
import { useGameTable } from '../../hooks/useGameTable';
import { formatMoneyWhole, formatPercent, humanize } from '../../lib/format';
import { type GameTableFeatures } from '../../lib/table';

type Acquisition = Mna['acquisitions'][number];
type Brand = Mna['subsidiaries'][number];
const acqHelper = createColumnHelper<GameTableFeatures, Acquisition>();
const brandHelper = createColumnHelper<GameTableFeatures, Brand>();

export function DealsTab({ saveId }: { saveId: string }) {
  const mna = useMna(saveId);
  if (mna.error)
    return (
      <LoadError
        title="Could not load deals"
        error={mna.error}
        onRetry={() => void mna.refetch()}
      />
    );
  if (!mna.data) return <Loading />;
  const open = mna.data.deals.filter((d) => ['accepted', 'review', 'blocked'].includes(d.status));
  const past = mna.data.deals.filter((d) => !open.includes(d));
  return (
    <>
      <Panel title="Open deals">
        {open.length === 0 ? (
          <EmptyState title="No deal under way" testId="no-open-deals">
            Open a company from Competitors to see its value and make an offer.
          </EmptyState>
        ) : (
          open.map((d) => (
            <OpenDeal
              key={d.deal_id}
              saveId={saveId}
              d={d}
              allowed={
                mna.data.targets.find((t) => t.company_id === d.target_id)?.integrate_allowed ??
                true
              }
            />
          ))
        )}
      </Panel>
      <Panel title="Acquisitions">
        {mna.data.acquisitions.length === 0 ? (
          <EmptyState title="Nothing bought yet" testId="no-acquisitions">
            A deal that closes lands here with its integration progress.
          </EmptyState>
        ) : (
          <Acquisitions rows={mna.data.acquisitions} />
        )}
      </Panel>
      <Panel title="Brands">
        {mna.data.subsidiaries.length === 0 ? (
          <EmptyState title="No kept brands yet" testId="no-brands">
            Keep an acquisition as a brand: it keeps its own books, and its results consolidate into
            Statements.
          </EmptyState>
        ) : (
          <Brands saveId={saveId} />
        )}
      </Panel>
      {past.length > 0 && (
        <Panel title="Past deals">
          {past.map((d) => (
            <p key={d.deal_id} style={{ margin: '0 0 4px' }}>
              {d.target_name}: {formatMoneyWhole(d.price_cents)}, {humanize(d.status)}
            </p>
          ))}
        </Panel>
      )}
    </>
  );
}

function OpenDeal({ saveId, d, allowed }: { saveId: string; d: MnaDeal; allowed: boolean }) {
  const act = useMnaAction(saveId);
  const share = formatPercent(d.combined_share, 0);
  return (
    <div data-testid="open-deal" style={{ marginBottom: 12 }}>
      <p style={{ margin: '0 0 4px' }}>
        <Link to={`/game/${saveId}/competitors/${d.target_id}`}>{d.target_name}</Link> for{' '}
        {formatMoneyWhole(d.price_cents)} ({formatPercent(d.cash_share, 0)} cash):{' '}
        <strong data-testid="open-deal-status">{humanize(d.status)}</strong>
        {d.status === 'review' && d.review_end_turn != null
          ? `, review of a ${share} combined share in ${d.market}`
          : ''}
        {d.status === 'blocked' ? `, blocked at a ${share} combined share in ${d.market}` : ''}
        {d.status === 'accepted' ? ', closes at the end of this month' : ''}
      </p>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <SegmentedControl
          size="xs"
          value={d.mode ?? 'integrate'}
          onChange={(v) =>
            act.mutate({ kind: 'mode', dealId: d.deal_id, mode: v as 'brand' | 'integrate' })
          }
          data={[
            { value: 'integrate', label: 'Integrate', disabled: !allowed },
            { value: 'brand', label: 'Keep as a brand' },
          ]}
        />
        {!allowed && (
          <span className="tst-muted" style={{ fontSize: 12 }}>
            Too big to integrate: it stays a brand.
          </span>
        )}
        {d.status === 'blocked' && d.remedy_product && (
          <Button
            size="xs"
            data-testid="accept-remedy"
            onClick={() => act.mutate({ kind: 'remedy', dealId: d.deal_id })}
          >
            Accept the remedy: divest {d.remedy_product}
          </Button>
        )}
        {d.status === 'blocked' && d.own_remedy_product && (
          <Button
            size="xs"
            variant="light"
            data-testid="accept-own-remedy"
            onClick={() => act.mutate({ kind: 'remedy', dealId: d.deal_id, own: true })}
          >
            Or divest your own {d.own_remedy_product}
          </Button>
        )}
        <Button
          size="xs"
          variant="subtle"
          color="red"
          onClick={() => act.mutate({ kind: 'abandon', dealId: d.deal_id })}
        >
          Walk away
        </Button>
      </div>
    </div>
  );
}

function Brands({ saveId }: { saveId: string }) {
  const mna = useMna(saveId);
  const act = useMnaAction(saveId);
  const { mutate } = act;
  const columns = useMemo(
    () =>
      brandHelper.columns([
        brandHelper.accessor('name', { header: 'Brand' }),
        brandHelper.accessor('mrr_cents', {
          header: 'MRR',
          cell: ({ getValue }) => `${formatMoneyWhole(getValue())} a month`,
        }),
        brandHelper.accessor('cash_cents', {
          header: 'Cash',
          cell: ({ getValue }) => `${formatMoneyWhole(getValue())} cash`,
        }),
        brandHelper.accessor('directive', {
          header: 'Directive',
          cell: ({ row }) => (
            <SegmentedControl
              size="xs"
              data-testid="brand-directive"
              value={row.original.directive}
              onChange={(v) =>
                mutate({
                  kind: 'directive',
                  companyId: row.original.company_id,
                  directive: v as 'grow' | 'harvest' | 'defend',
                })
              }
              data={[
                { value: 'grow', label: 'Grow' },
                { value: 'harvest', label: 'Harvest' },
                { value: 'defend', label: 'Defend' },
              ]}
            />
          ),
        }),
      ]),
    [mutate],
  );
  const table = useGameTable('deals.brands', {
    columns,
    data: mna.data?.subsidiaries ?? [],
    getRowId: (x) => String(x.company_id),
  });
  return (
    <div data-testid="brands">
      <DataTable table={table} label="Brands" rowTestId="brand-row" />
    </div>
  );
}

/** Closed acquisitions with integration progress (people kept, let go and departed). */
function Acquisitions({ rows }: { rows: Acquisition[] }) {
  const columns = useMemo(
    () =>
      acqHelper.columns([
        acqHelper.accessor('name', { header: 'Company' }),
        acqHelper.accessor((a) => (a.mode === 'brand' ? 'Brand' : 'Integrated'), {
          id: 'mode',
          header: 'Mode',
        }),
        acqHelper.accessor('price_cents', {
          header: 'Price',
          cell: ({ getValue }) => <MoneyCell cents={getValue()} />,
        }),
        acqHelper.accessor('key_people', {
          header: 'Key people (left)',
          cell: ({ row }) => {
            const a = row.original;
            return `${a.key_people} (${a.departed} left${a.clash_months_left > 0 ? `; clash ${a.clash_months_left} more months` : ''})`;
          },
        }),
        acqHelper.accessor('pool_kept', {
          header: 'Staff kept / let go',
          cell: ({ row }) =>
            row.original.mode === 'integrate'
              ? `${row.original.pool_kept} / ${row.original.let_go}`
              : '—',
        }),
        acqHelper.accessor((a) => a.problems.map(humanize).join(', ') || 'none', {
          id: 'problems',
          header: 'Problems found',
        }),
      ]),
    [],
  );
  const table = useGameTable('deals.acquisitions', {
    columns,
    data: rows,
    getRowId: (a) => String(a.deal_id),
  });
  return (
    <div data-testid="acquisitions">
      <DataTable
        table={table}
        label="Acquisitions"
        rowTestId="acquisition-row"
        filter={rows.length > 10 ? {} : undefined}
      />
    </div>
  );
}

/** Org's view of kept brands (M14, 28.5): each brand's directive, when there are any. */
export function OrgBrands({ saveId }: { saveId: string }) {
  const mna = useMna(saveId);
  if (!mna.data || mna.data.subsidiaries.length === 0) return null;
  return (
    <Panel title="Brands you own">
      <Brands saveId={saveId} />
    </Panel>
  );
}
