// Rival Intelligence (M62, formulas.md 67.6): under World beside Competitors. Each strategic
// rival's observed moves, its leader's statements, its stance toward you (from observed events)
// and your analysts' guess at its strategy with a confidence. The guess can be wrong; the true
// strategy never reaches this screen. Display only.
import { Button } from '@mantine/core';
import { createColumnHelper, useTable } from '@tanstack/react-table';
import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router';
import { DataTable } from '../components/DataTable';
import { PageLayout } from '../components/PageLayout';
import { LoadError, Loading, Panel } from '../components/ScreenState';
import { useRivalIntelligence, type IntelRival } from '../hooks/api';
import { useTableViews } from '../hooks/useTableViews';
import { MoveTag, StartupChip } from '../lib/rivals';
import { gameTableFeatures, type GameTableFeatures } from '../lib/table';

const helper = createColumnHelper<GameTableFeatures, IntelRival>();

const STANCE_COLOUR: Record<string, string> = {
  hostile: 'var(--tst-warn)',
  cool: 'var(--tst-tier-4)',
  neutral: 'inherit',
  warm: 'var(--tst-good)',
  allied: 'var(--tst-good)',
};

export function IntelligenceScreen() {
  const { saveId = '' } = useParams();
  const intel = useRivalIntelligence(saveId);
  const [picked, setPicked] = useState<number | null>(null);
  if (intel.error)
    return (
      <LoadError
        title="Could not load rival intelligence"
        error={intel.error}
        onRetry={() => void intel.refetch()}
      />
    );
  if (!intel.data) return <Loading />;
  const d = intel.data;
  const chosen = d.rivals.find((r) => r.company_id === picked) ?? null;
  return (
    <PageLayout
      title="Rival intelligence"
      subtitle={
        <span data-testid="intel-analysts">
          {d.analysts > 0
            ? `Your ${d.analysts === 1 ? 'analyst reads' : `${d.analysts} best strategists read`} the last ${d.window_months} months of moves`
            : 'No staff to read the market yet'}
        </span>
      }
      tabs={[
        { key: 'rivals', label: 'Rivals', to: `/game/${saveId}/competitors` },
        {
          key: 'intelligence',
          label: 'Intelligence',
          to: `/game/${saveId}/competitors/intelligence`,
        },
        { key: 'rankings', label: 'Rankings', to: `/game/${saveId}/competitors/rankings` },
        { key: 'news', label: 'News', to: `/game/${saveId}/competitors/news` },
      ]}
      activeTab="intelligence"
      tabsLabel="Competitors"
      side={
        chosen ? (
          <RivalPanel saveId={saveId} r={chosen} />
        ) : (
          <Panel title="A rival">
            <span className="tst-muted" style={{ fontSize: 13 }}>
              Pick a rival to see its moves, statements and the events behind its stance. A guess
              reads observed moves and list prices only, so weak analysts and quiet rivals are
              misread more often.
            </span>
          </Panel>
        )
      }
      testId="intelligence-page"
    >
      <IntelTable saveId={saveId} rows={d.rivals} onPick={setPicked} />
    </PageLayout>
  );
}

function IntelTable({
  saveId,
  rows,
  onPick,
}: {
  saveId: string;
  rows: IntelRival[];
  onPick: (id: number) => void;
}) {
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('name', {
          header: 'Company',
          sortFn: 'alphanumeric',
          cell: ({ row }) => (
            <span style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
              <Link
                to={`/game/${saveId}/competitors/${row.original.company_id}`}
                style={{ fontWeight: 600, textDecoration: 'none' }}
              >
                {row.original.name}
              </Link>
              {row.original.is_startup && <StartupChip />}
            </span>
          ),
        }),
        helper.accessor((r) => r.category_label ?? '', {
          id: 'category',
          header: 'Core market',
          sortFn: 'alphanumeric',
          cell: ({ getValue }) => getValue() || <span className="tst-muted">—</span>,
        }),
        helper.accessor((r) => r.guess_label ?? '', {
          id: 'guess',
          header: 'Analysts’ guess',
          sortFn: 'alphanumeric',
          cell: ({ row }) =>
            row.original.guess_label ? (
              <span data-testid="intel-guess">
                {row.original.guess_label}{' '}
                <span className="tst-muted">({row.original.confidence} confidence)</span>
              </span>
            ) : (
              <span className="tst-muted">Not enough to go on</span>
            ),
        }),
        helper.accessor('moves_read', {
          header: 'Moves read',
          sortFn: 'basic',
          cell: ({ getValue }) => <span className="tst-num">{getValue()}</span>,
        }),
        helper.accessor('stance', {
          header: 'Stance to you',
          sortFn: 'alphanumeric',
          cell: ({ getValue }) => (
            <span style={{ color: STANCE_COLOUR[getValue()] ?? 'inherit' }}>{getValue()}</span>
          ),
        }),
        helper.display({
          id: 'open',
          header: '',
          cell: ({ row }) => (
            <Button
              size="xs"
              variant="subtle"
              onClick={() => onPick(row.original.company_id)}
              data-testid="intel-open"
            >
              Details
            </Button>
          ),
        }),
      ]),
    [saveId, onPick],
  );
  const views = useTableViews('intelligence');
  const table = useTable({
    features: gameTableFeatures,
    columns,
    data: rows,
    getRowId: (r) => String(r.company_id),
    ...views.tableProps,
  });
  return (
    <DataTable
      views={views}
      table={table}
      label="Rival intelligence"
      rowTestId="intel-row"
      empty="No strategic rivals yet."
      filter={{ byColumn: true, placeholder: 'Rival, market or guess  ( / )' }}
    />
  );
}

function RivalPanel({ saveId, r }: { saveId: string; r: IntelRival }) {
  return (
    <Panel
      title={r.name}
      style={{ display: 'flex', flexDirection: 'column', gap: 8 }}
      testId="intel-panel"
    >
      <span style={{ fontSize: 13 }}>
        Stance to you: <strong style={{ color: STANCE_COLOUR[r.stance] }}>{r.stance}</strong>
      </span>
      {r.stance_events.length > 0 && (
        <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12 }}>
          {r.stance_events.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      )}
      <strong style={{ fontSize: 13 }}>Recent moves</strong>
      {r.recent_moves.length === 0 ? (
        <span className="tst-muted" style={{ fontSize: 13 }}>
          None seen.
        </span>
      ) : (
        r.recent_moves.map((m, i) => (
          <span key={i} style={{ fontSize: 13, display: 'flex', gap: 8 }}>
            <MoveTag tag={m.tag} />
            {m.detail} <span className="tst-muted">({m.date_label})</span>
          </span>
        ))
      )}
      <strong style={{ fontSize: 13 }}>Statements</strong>
      {r.statements.length === 0 ? (
        <span className="tst-muted" style={{ fontSize: 13 }}>
          Nothing said in public.
        </span>
      ) : (
        r.statements.map((s, i) => (
          <span key={i} style={{ fontSize: 13 }}>
            “{s.text}”{' '}
            <span className="tst-muted">
              — {s.speaker}, {s.date_label}
            </span>
          </span>
        ))
      )}
      <Link to={`/game/${saveId}/competitors/${r.company_id}`} style={{ fontSize: 12 }}>
        Full profile
      </Link>
    </Panel>
  );
}
