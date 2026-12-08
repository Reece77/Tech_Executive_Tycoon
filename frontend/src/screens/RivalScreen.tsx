// Rival profile (M5): style, tiles (staff and revenue in your markets, money, stance),
// products by segment with what is running, key people with your ranges and "Poach from",
// and recent moves (approaches to your people in orange). Every value comes from the API.
import { Alert, Button } from '@mantine/core';
import { createColumnHelper } from '@tanstack/react-table';
import { useMemo } from 'react';
import { useNavigate, useParams } from 'react-router';
import { AttributeRange } from '../components/AttributeRange';
import { PersonalInvestPanel } from '../components/InvestmentsTab';
import { KpiTile } from '../components/KpiTile';
import { RivalDealPanel } from '../components/RivalDealPanel';
import { RivalLeaderPanel } from '../components/RivalLeaderPanel';
import { WorldCompanyPanel } from '../components/WorldCompanyPanel';
import { MoneyCell, NumberCell } from '../components/Cells';
import { DataTable } from '../components/DataTable';
import { EmptyState, LoadError, Loading, Panel } from '../components/ScreenState';
import { ScreenPage } from '../components/ScreenPage';
import { useGameTable } from '../hooks/useGameTable';
import { type GameTableFeatures } from '../lib/table';
import { useOpenSearch, useRival, type RivalProfile } from '../hooks/api';
import { formatMoneyShort, formatWhole, humanize, scoreNote } from '../lib/format';
import { MoveTag, ProductMarkets, StartupChip, StyleChip } from '../lib/rivals';

export function RivalScreen() {
  const { saveId = '', rivalId = '0' } = useParams();
  const rival = useRival(saveId, Number(rivalId));
  if (rival.error)
    return (
      <LoadError
        title="Could not load the rival"
        error={rival.error}
        onRetry={() => void rival.refetch()}
      />
    );
  if (!rival.data) return <Loading />;
  return <RivalBody saveId={saveId} r={rival.data} />;
}

function RivalBody({ saveId, r }: { saveId: string; r: RivalProfile }) {
  const open = useOpenSearch(saveId);
  const navigate = useNavigate();
  const poach = (role: string) =>
    open.mutate(
      { role, channel: 'poach', rival_id: r.company_id },
      { onSuccess: (s) => navigate(`/game/${saveId}/recruitment?search=${s.search_id}`) },
    );
  return (
    <ScreenPage
      title={
        <span
          style={{ display: 'inline-flex', gap: 10, alignItems: 'center' }}
          data-testid="rival-name"
        >
          {r.name}
          {r.is_startup && <StartupChip />}
          <StyleChip personality={r.personality} label={r.personality_label} />
        </span>
      }
      subtitle={`${r.style_text} Founded ${r.founded_label}.${r.failed ? ' Closed.' : ''}`}
      summary={
        <>
          <KpiTile
            term="kpi.rival_staff"
            label="Staff in your markets"
            value={`~${formatWhole(r.staff_in_your_markets)}`}
            note={`~${formatWhole(r.staff_estimate)} in all`}
          />
          <KpiTile
            term="kpi.rival_revenue"
            label="Revenue in your markets"
            value={formatMoneyShort(r.revenue_in_your_markets_cents)}
            note="a month, from public prices"
          />
          <KpiTile term="kpi.rival_money" label="Money" value={r.money_label ?? '—'} small />
          {r.score && (
            <KpiTile
              term="kpi.company_score"
              label="Company score"
              value={String(r.score.score)}
              note={scoreNote(r.score)}
              testId="rival-score"
            />
          )}
          <KpiTile
            term="kpi.rival_stance"
            label="Stance"
            value={r.stance}
            note={r.stance_reason}
            small
            testId="rival-stance"
          />
        </>
      }
      testId="rival-page"
    >
      <RivalLeaderPanel saveId={saveId} rivalId={r.company_id} />
      {r.world && <WorldCompanyPanel saveId={saveId} companyId={r.company_id} w={r.world} />}
      <PersonalInvestPanel saveId={saveId} companyId={r.company_id} />
      <RivalDealPanel saveId={saveId} companyId={r.company_id} />
      <Panel title="Products">
        <ProductMarkets products={r.products} />
        <SegmentsTable segments={r.segments} />
      </Panel>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start' }}>
        <Panel
          title="Key people"
          style={{ flex: '2 1 480px', display: 'flex', flexDirection: 'column', gap: 8 }}
        >
          {r.key_people.length === 0 && (
            <EmptyState title="Nobody left to poach" testId="key-people-empty">
              Their key people show here while they have any.
            </EmptyState>
          )}
          {r.key_people.map((k) => (
            <div key={k.person_id} className="tst-row" data-testid="key-person">
              <span style={{ display: 'flex', flexDirection: 'column' }}>
                <strong>{k.name}</strong>
                <span className="tst-muted" style={{ fontSize: 12 }}>
                  {humanize(k.level)} {k.role_label.toLowerCase()} · {k.potential_phrase}
                </span>
              </span>
              <span style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
                {k.top_skills.map((a) => (
                  <span key={a.key} style={{ fontSize: 12 }}>
                    {a.short_label} <AttributeRange range={a.range} label={a.label} />
                  </span>
                ))}
              </span>
            </div>
          ))}
          {!r.failed && r.key_people.length > 0 && (
            <>
              <Button
                size="compact-sm"
                loading={open.isPending}
                onClick={() => poach(r.key_people[0]?.role ?? 'software_engineer')}
                data-testid="poach-rival"
              >
                Poach from {r.name} · {r.poach_energy} energy
              </Button>
              <span className="tst-muted" style={{ fontSize: 12 }}>
                Their people arrive as candidates next month and ask 1.3× their salary; leaving an
                employer makes them harder to win. A builder who leaves costs {r.name} quality.
              </span>
            </>
          )}
          {open.error && <Alert color="red">{open.error.message}</Alert>}
        </Panel>
        <Panel
          title="Recent moves"
          style={{ flex: '1 1 300px', display: 'flex', flexDirection: 'column', gap: 6 }}
        >
          {r.recent_moves.length === 0 && (
            <EmptyState title="No moves in the last two years" testId="rival-moves-empty">
              Launches, price changes and approaches to your people show here.
            </EmptyState>
          )}
          {r.recent_moves.map((m, i) => (
            <span
              key={i}
              style={{
                fontSize: 13,
                display: 'flex',
                gap: 8,
                color: m.approach ? 'var(--tst-warn)' : undefined,
              }}
              data-testid="rival-move"
            >
              <span className="tst-num tst-muted" style={{ flex: 'none' }}>
                {m.date_label}
              </span>
              <MoveTag tag={m.tag} />
              {m.detail}
            </span>
          ))}
        </Panel>
      </div>
    </ScreenPage>
  );
}

type Segment = RivalProfile['segments'][number];
const helper = createColumnHelper<GameTableFeatures, Segment>();

/** The rival's products by segment (M66: a game table, was hand-written). */
function SegmentsTable({ segments }: { segments: Segment[] }) {
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('product_name', {
          header: 'Product',
          meta: { term: 'name' },
          sortFn: 'alphanumeric',
        }),
        helper.accessor('segment_label', {
          header: 'Segment',
          meta: { term: 'segment' },
          sortFn: 'alphanumeric',
          cell: ({ row }) => (
            <>
              {row.original.segment_label}
              {row.original.shared_with_player && (
                <span style={{ color: 'var(--tst-link)', fontSize: 12 }}> · you sell here</span>
              )}
            </>
          ),
        }),
        helper.accessor('quality', {
          header: 'Quality',
          meta: { term: 'quality' },
          sortFn: 'basic',
          cell: ({ getValue }) => <NumberCell value={getValue()} />,
        }),
        helper.accessor('feature_score', {
          header: 'Features',
          meta: { term: 'feature_score' },
          sortFn: 'basic',
          cell: ({ getValue }) => <NumberCell value={getValue()} />,
        }),
        helper.accessor('brand', {
          header: 'Brand',
          meta: { term: 'brand' },
          sortFn: 'basic',
          cell: ({ getValue }) => <NumberCell value={getValue()} />,
        }),
        helper.accessor((x) => x.price_cents ?? -1, {
          id: 'price',
          header: 'Price',
          meta: { term: 'price' },
          sortFn: 'basic',
          cell: ({ row }) => <MoneyCell cents={row.original.price_cents} />,
        }),
        helper.accessor('customers', {
          header: 'Customers',
          meta: { term: 'customers' },
          sortFn: 'basic',
          cell: ({ getValue }) => <NumberCell value={getValue()} />,
        }),
        helper.accessor((x) => x.running ?? '', {
          id: 'running',
          header: 'Running now',
          meta: { term: 'running_now' },
          enableSorting: false,
          cell: ({ row }) =>
            row.original.running ? (
              `${row.original.running} until ${row.original.running_until_label ?? ''}`
            ) : (
              <span className="tst-muted">—</span>
            ),
        }),
      ]),
    [],
  );
  const table = useGameTable('rival.segments', {
    columns,
    data: segments,
    getRowId: (x) => `${x.product_id}-${x.segment}`,
  });
  return (
    <DataTable
      table={table}
      label="Rival products"
      rowTestId="rival-segment"
      empty="No products on sale."
      filter={{}}
    />
  );
}
