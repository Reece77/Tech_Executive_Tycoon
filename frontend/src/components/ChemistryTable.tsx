import { createColumnHelper } from '@tanstack/react-table';
import { useGameTable } from '../hooks/useGameTable';
import { Group, Select } from '@mantine/core';
import { useMemo, useState } from 'react';
import { useCandidates, usePeople } from '../hooks/api';
import { useChemistry, useChemistryMove, type UnitChemistry } from '../hooks/careers';
import { type GameTableFeatures } from '../lib/table';
import { NumberCell } from './Cells';
import { DataTable } from './DataTable';
import { formatSigned } from '../lib/format';
import { Panel } from './ScreenState';

// Team chemistry (M63, formulas.md 68.4 and 68.10): each unit's chemistry as a band estimated
// from the relationship labels you see, and where it heads in a year if nobody joins or leaves.

const helper = createColumnHelper<GameTableFeatures, UnitChemistry>();

export function ChemistryPanel({ saveId }: { saveId: string }) {
  const q = useChemistry(saveId);
  if (!q.data || q.data.length === 0) return null;
  return (
    <Panel title="Team chemistry" label="Team chemistry" testId="chemistry-panel">
      <ChemistryTable units={q.data} />
      <TryMove saveId={saveId} units={q.data} />
    </Panel>
  );
}

/** The pairs that drive a unit's chemistry (M77, 71.5), by the labels you see. */
function Pairs({ pairs }: { pairs: UnitChemistry['helps'] }) {
  if (pairs.length === 0) return <span className="tst-muted">—</span>;
  return (
    <span style={{ fontSize: 12 }} data-testid="chemistry-pairs">
      {pairs.map((p) => (
        <span key={`${p.a_id}-${p.b_id}`} style={{ display: 'block' }}>
          {p.a_name} and {p.b_name} ({p.label}, {formatSigned(p.effect_pct, 1)}%)
        </span>
      ))}
    </span>
  );
}

const ROOT = 'root';

/** Try a hire or a move: both units' effect in a year with and without it (71.5). */
function TryMove({ saveId, units }: { saveId: string; units: UnitChemistry[] }) {
  const people = usePeople(saveId);
  const candidates = useCandidates(saveId);
  const [person, setPerson] = useState<string | null>(null);
  const [unit, setUnit] = useState<string>(String(units[0]?.unit_id ?? ROOT));
  const move = useChemistryMove(
    saveId,
    person === null ? null : Number(person),
    unit === ROOT ? null : Number(unit),
  );
  const rows = move.data ? [move.data.joins, move.data.leaves] : [];
  return (
    <div style={{ marginTop: 10 }} data-testid="chemistry-move">
      <Group gap={8} align="end">
        <Select
          size="xs"
          label="Try a hire or a move"
          placeholder="Pick a person"
          searchable
          value={person}
          onChange={setPerson}
          data={[
            {
              group: 'Your people',
              items: (people.data ?? []).map((p) => ({
                value: String(p.person_id),
                label: p.name,
              })),
            },
            {
              group: 'Candidates',
              items: (candidates.data ?? []).map((p) => ({
                value: String(p.person_id),
                label: p.name,
              })),
            },
          ]}
          data-testid="chemistry-move-person"
        />
        <Select
          size="xs"
          label="Into"
          allowDeselect={false}
          value={unit}
          onChange={(v) => setUnit(v ?? ROOT)}
          data={units.map((u) => ({ value: String(u.unit_id ?? ROOT), label: u.name }))}
        />
      </Group>
      {rows.map(
        (r) =>
          r && (
            <div key={String(r.unit_id ?? ROOT)} style={{ fontSize: 13, marginTop: 4 }}>
              {r.name}: {formatSigned(r.effect_pct, 1)}% in a year as it is,{' '}
              <strong data-testid="chemistry-move-after">
                {formatSigned(r.effect_pct_after, 1)}%
              </strong>{' '}
              with the change
            </div>
          ),
      )}
      {move.error && <div className="tst-negative">{move.error.message}</div>}
    </div>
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
          cell: ({ getValue }) => <NumberCell value={getValue()} />,
        }),
        helper.accessor('band', { header: 'Chemistry', meta: { term: 'careers.chemistry' } }),
        helper.accessor('effect_pct', {
          header: 'Output',
          meta: { term: 'careers.output' },
          sortFn: 'basic',
          cell: ({ getValue }) => (
            <span className="tst-num" data-testid="chemistry-effect">
              {`${formatSigned(getValue(), 1)}%`}
            </span>
          ),
        }),
        helper.display({
          id: 'next',
          header: 'In a year',
          cell: ({ row }) =>
            `${row.original.band_next_year} (${formatSigned(row.original.effect_pct_next_year, 1)}%)`,
        }),
        helper.display({
          id: 'helps',
          header: 'Helping it most',
          meta: { term: 'careers.pairs' },
          cell: ({ row }) => <Pairs pairs={row.original.helps} />,
        }),
        helper.display({
          id: 'hurts',
          header: 'Hurting it most',
          meta: { term: 'careers.pairs' },
          cell: ({ row }) => <Pairs pairs={row.original.hurts} />,
        }),
      ]),
    [],
  );
  const table = useGameTable('org.chemistry', {
    columns,
    data: units,
    getRowId: (u) => String(u.unit_id ?? 'root'),
  });
  return <DataTable table={table} label="Team chemistry" rowTestId="chemistry-row" />;
}
