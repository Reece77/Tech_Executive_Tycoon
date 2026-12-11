// The siting panel (M32, formulas.md 46.6) on the data-centre and fab build screens: each
// region's grid price, queue wait (a range), carbon price, outage rate, whether a plant can sit
// behind the meter, and the cheapest new plant there. Formatting only.
import { createColumnHelper } from '@tanstack/react-table';
import { useMemo, type HTMLAttributes } from 'react';
import { DataTable } from './DataTable';
import { useGameTable } from '../hooks/useGameTable';
import { useSiting, type Siting } from '../hooks/power';
import { formatCount } from '../lib/format';
import { type GameTableFeatures } from '../lib/table';
import { Term } from './Term';

const PLANTS: Record<string, string> = {
  gas: 'gas',
  solar_storage: 'solar + storage',
  wind: 'wind',
};

type Site = Siting['sites'][number];
const helper = createColumnHelper<GameTableFeatures, Site>();

export function SitingPanel({
  saveId,
  kind,
  size,
  region,
}: {
  saveId: string;
  kind: string;
  size: number;
  region?: string;
}) {
  const q = useSiting(saveId, kind, size);
  const rows = useMemo(() => {
    const byRegion = new Map<string, Site>();
    for (const s of q.data?.sites ?? []) if (!byRegion.has(s.region)) byRegion.set(s.region, s);
    return [...byRegion.values()];
  }, [q.data]);
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('region_label', { header: 'Region', meta: { term: 'power.region' } }),
        helper.accessor('price_usd_mwh', {
          header: '$/MWh',
          meta: { term: 'power.grid_price' },
          cell: ({ getValue }) => <span className="tst-num">{formatCount(getValue(), 1)}</span>,
        }),
        helper.accessor('queue_lo_months', {
          header: 'Queue',
          meta: { term: 'power.queue' },
          cell: ({ row }) => {
            const s = row.original;
            return (
              <span className="tst-num" data-testid={`siting-queue-${s.region}`}>
                {s.queue_lo_months !== null && s.queue_hi_months !== null
                  ? `${formatCount(s.queue_lo_months)}–${formatCount(s.queue_hi_months)} mo`
                  : 'none'}
              </span>
            );
          },
        }),
        helper.accessor('carbon_usd_t', {
          header: 'Carbon',
          meta: { term: 'power.carbon_price' },
          cell: ({ getValue }) => <span className="tst-num">${formatCount(getValue())}/t</span>,
        }),
        helper.accessor('outages_a_year', {
          header: 'Outages',
          meta: { term: 'power.outages' },
          cell: ({ getValue }) => (
            <span className="tst-num">{formatCount(getValue(), 1)} a year</span>
          ),
        }),
        helper.accessor('behind_meter', {
          header: 'Own plant',
          meta: { term: 'power.behind_the_meter' },
          cell: ({ row }) => {
            const s = row.original;
            return s.behind_meter
              ? `${PLANTS[s.cheapest_plant] ?? s.cheapest_plant} $${formatCount(s.cheapest_usd_mwh)}`
              : 'from stage 4';
          },
        }),
      ]),
    [],
  );
  const table = useGameTable('siting.regions', {
    columns,
    data: rows,
    getRowId: (s) => s.region,
  });
  if (!q.data) return null;
  return (
    <div data-testid="siting-panel" style={{ fontSize: 13 }}>
      <div className="tst-muted" style={{ marginBottom: 4 }}>
        <Term term="power.grid_price">Power</Term> for about {formatCount(q.data.mw)} MW by region
      </div>
      <DataTable
        table={table}
        label="Power by region"
        rowProps={(s) =>
          ({
            'data-testid': `siting-${s.region}`,
            style: s.region === region ? { fontWeight: 600 } : undefined,
          }) as HTMLAttributes<HTMLTableRowElement>
        }
      />
    </div>
  );
}
