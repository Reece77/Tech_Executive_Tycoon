import { createColumnHelper } from '@tanstack/react-table';
import { useMemo, type HTMLAttributes } from 'react';
import { DataTable } from './DataTable';
import { useGameTable } from '../hooks/useGameTable';
import { formatCount, formatMoneyWhole, formatRatio } from '../lib/format';
import { type GameTableFeatures } from '../lib/table';
import type { Nodes } from '../hooks/fabs';

type Node = Nodes['nodes'][number];
const helper = createColumnHelper<GameTableFeatures, Node>();

/** The process-node timeline (M21, formulas.md 38.1, 38.3): each node's first volume and the
 * foundries running it, future nodes' public windows, and the rival foundries. Display only. */
export function NodeTimeline({ nodes }: { nodes: Nodes }) {
  const columns = useMemo(
    () =>
      helper.columns([
        helper.accessor('label', { header: 'Node', meta: { term: 'nodes.node' } }),
        helper.accessor((n) => n.first_label ?? n.window_label ?? '—', {
          id: 'first_volume',
          header: 'First volume',
          meta: { term: 'nodes.first_volume' },
        }),
        helper.accessor((n) => n.reached.map((r) => `${r.name} (${r.label})`).join(', ') || '—', {
          id: 'who',
          header: 'Who runs it',
          meta: { term: 'nodes.who' },
        }),
        helper.accessor((n) => (n.euv ? 'yes' : n.duv_route ? 'or DUV' : 'no'), {
          id: 'euv',
          header: 'EUV',
          meta: { term: 'nodes.euv' },
        }),
        helper.accessor('market_cents', {
          header: 'Wafer price',
          meta: { term: 'nodes.wafer_price' },
          cell: ({ getValue }) => {
            const v = getValue();
            return v ? formatMoneyWhole(Math.round(v)) : '—';
          },
        }),
        helper.accessor('need_level', {
          header: 'Research needed',
          meta: { term: 'nodes.research' },
          cell: ({ getValue }) => formatCount(getValue()),
        }),
      ]),
    [],
  );
  const table = useGameTable('markets.nodes', {
    columns,
    data: nodes.nodes,
    getRowId: (n) => n.key,
  });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <p style={{ margin: 0, fontSize: 13 }} data-testid="node-edge">
        Leading edge {nodes.leading_label}; a typical chip is on {nodes.median_label}. Foundry
        prices {formatRatio(nodes.price_factor)}, allocation {formatRatio(nodes.allocation_factor)}.
        EUV tools from {nodes.euv_supplier}: {formatMoneyWhole(Math.round(nodes.euv_tool_cents))}{' '}
        each
        {nodes.euv_short ? ', in short supply' : ''}.
      </p>
      <DataTable
        table={table}
        label="Process nodes"
        rowProps={(n) =>
          ({ 'data-testid': `node-${n.key}` }) as HTMLAttributes<HTMLTableRowElement>
        }
      />
      <p className="tst-muted" style={{ margin: 0, fontSize: 12 }} data-testid="foundries">
        Foundries:{' '}
        {nodes.foundries
          .map(
            (f) =>
              `${f.name} ${f.newest_label ?? '—'}, ${formatCount(Math.round(f.capacity_k))}k starts a month${f.stopped ? ' (stopped advancing)' : ''}`,
          )
          .join(' · ')}
      </p>
    </div>
  );
}
