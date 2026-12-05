import { createColumnHelper } from '@tanstack/react-table';
import { useGameTable } from '../hooks/useGameTable';
import { useMemo } from 'react';
import { useChemistry, type UnitChemistry } from '../hooks/careers';
import { type GameTableFeatures } from '../lib/table';
import { DataTable } from './DataTable';
import { Panel } from './ScreenState';

// Team chemistry (M63, formulas.md 68.4 and 68.10): each unit's chemistry as a band estimated
// from the relationship labels you see, and where it heads in a year if nobody joins or leaves.

const helper = createColumnHelper<GameTableFeatures, UnitChemistry>();

const pct = (v: number) => `${v > 0 ? '+' : ''}${v}%`;

export function ChemistryPanel({ saveId }: { saveId: string }) {
  const q = useChemistry(saveId);
  if (!q.data || q.data.length === 0) return null;
  return (
    <Panel title="Team chemistry" label="Team chemistry" testId="chemistry-panel">
      <ChemistryTable units={q.data} />
    </Panel>
  );
}

function ChemistryTable({ units }: { units: UnitChemistry[] }) {
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('name', { header: 'Unit' }),
        helper.accessor('members', {
          header: 'People',
          meta: { term: 'careers.members' },
          sortFn: 'basic',
          cell: ({ getValue }) => <span className="tst-num">{getValue()}</span>,
        }),
        helper.accessor('band', { header: 'Chemistry', meta: { term: 'careers.chemistry' } }),
        helper.accessor('effect_pct', {
          header: 'Output',
          meta: { term: 'careers.output' },
          sortFn: 'basic',
          cell: ({ getValue }) => <span className="tst-num">{pct(getValue())}</span>,
        }),
        helper.display({
          id: 'next',
          header: 'In a year',
          cell: ({ row }) =>
            `${row.original.band_next_year} (${pct(row.original.effect_pct_next_year)})`,
        }),
      ]),
    [],
  );
  const table = useGameTable('chemistryle.chemistry-table', {
    columns,
    data: units,
    getRowId: (u) => String(u.unit_id ?? 'root'),
  });
  return <DataTable table={table} label="Team chemistry" rowTestId="chemistry-row" />;
}
