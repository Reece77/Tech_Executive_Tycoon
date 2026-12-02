// M64: the shared table, page layout, states and cells (docs/ui/components.md). Static markup,
// as in datatable.test (no DOM in the unit tests).
import { MantineProvider } from '@mantine/core';
import { createColumnHelper, useTable } from '@tanstack/react-table';
import type { ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';
import { formatCount, formatPercent } from '../lib/format';
import { gameTableFeatures, type GameTableFeatures } from '../lib/table';
import { filterText, queryWords, rowMatches } from '../lib/tableFilter';
import { MoneyCell, NumberCell, PercentCell, RatioCell } from './Cells';
import { DataTable, type TableFilter } from './DataTable';
import { PageLayout } from './PageLayout';
import { EmptyState, LoadError } from './ScreenState';

const html = (node: ReactNode) =>
  renderToStaticMarkup(
    <MantineProvider>
      <MemoryRouter>{node}</MemoryRouter>
    </MantineProvider>,
  );

interface Row {
  id: number;
  name: string;
  role: string;
  salary: number;
}
const ROWS: Row[] = [
  { id: 1, name: 'Ana Ruiz', role: 'Software engineer', salary: 13_000_000 },
  { id: 2, name: 'Ben Okafor', role: 'Marketer', salary: 5_100_000 },
  { id: 3, name: 'Chen Wei', role: 'Software engineer', salary: 9_000_000 },
];
const helper = createColumnHelper<GameTableFeatures, Row>();
const columns = helper.columns([
  helper.accessor('name', { header: 'Name' }),
  helper.accessor('role', { header: 'Role' }),
  helper.accessor('salary', {
    header: 'Salary',
    cell: ({ getValue }) => <MoneyCell cents={getValue()} />,
  }),
]);

function Harness(props: { filter?: TableFilter<Row>; columnsMenu?: boolean; toolbar?: ReactNode }) {
  const table = useTable({
    features: gameTableFeatures,
    columns,
    data: ROWS,
    getRowId: (r) => String(r.id),
  });
  return <DataTable table={table} label="Roster" rowTestId="row" {...props} />;
}
const rows = (markup: string) => markup.split('data-testid="row"').length - 1;

describe('table filter', () => {
  it('reads strings and numbers as text and nothing else', () => {
    expect(filterText('Ana RUIZ')).toBe('ana ruiz');
    expect(filterText(42)).toBe('42');
    expect(filterText(null)).toBe('');
    expect(filterText(Number.NaN)).toBe('');
    expect(filterText({ a: 1 })).toBe('');
  });

  it('needs every word somewhere in the row', () => {
    expect(queryWords('  Soft  ENG ')).toEqual(['soft', 'eng']);
    expect(rowMatches(['ana ruiz', 'software engineer'], ['soft', 'ana'])).toBe(true);
    expect(rowMatches(['ana ruiz', 'software engineer'], ['soft', 'ben'])).toBe(false);
    expect(rowMatches(['anything'], [])).toBe(true);
  });
});

describe('DataTable toolbar', () => {
  it('renders no toolbar unless asked, as before M64', () => {
    const markup = html(<Harness />);
    expect(markup).not.toContain('tst-table-toolbar');
    expect(rows(markup)).toBe(3);
  });

  it('filters rows by every visible column', () => {
    const markup = html(<Harness filter={{ initial: 'software' }} />);
    expect(markup).toContain('data-table-search');
    expect(rows(markup)).toBe(2);
    expect(markup).not.toContain('Ben Okafor');
  });

  it("uses the screen's own matcher when given", () => {
    const markup = html(
      <Harness
        filter={{
          initial: 'ben',
          match: (r, words) => words.every((w) => r.name.toLowerCase().includes(w)),
        }}
      />,
    );
    expect(rows(markup)).toBe(1);
    expect(markup).toContain('Ben Okafor');
  });

  it('says what did not match when the filter empties the table', () => {
    const markup = html(<Harness filter={{ initial: 'zzz' }} />);
    expect(rows(markup)).toBe(0);
    expect(markup).toContain('No rows match “zzz”.');
  });

  it('offers a column scope and a column chooser', () => {
    const markup = html(<Harness filter={{ byColumn: true }} columnsMenu />);
    expect(markup).toContain('table-filter-scope');
    expect(markup).toContain('Every column');
    expect(markup).toContain('>Role<');
    expect(markup).toContain('columns-menu');
  });

  it("keeps the screen's own controls left of the filter", () => {
    const markup = html(<Harness toolbar={<span data-testid="mine">x</span>} filter={{}} />);
    expect(markup.indexOf('data-testid="mine"')).toBeLessThan(markup.indexOf('table-filter'));
  });
});

describe('cells', () => {
  it('formats money, counts, shares and ratios through format.ts', () => {
    expect(html(<MoneyCell cents={13_000_000} />)).toContain('$130,000');
    expect(html(<MoneyCell cents={123_456} form="cents" />)).toContain('$1,234.56');
    expect(html(<MoneyCell cents={560_000_000_000} form="short" />)).toContain('$5.6B');
    expect(html(<MoneyCell cents={null} />)).toContain('—');
    expect(html(<NumberCell value={1367560} />)).toContain('1,367,560');
    expect(html(<PercentCell share={0.153} />)).toContain('15.3%');
    expect(html(<PercentCell bp={1530} />)).toContain('15.30%');
    expect(html(<RatioCell value={1.19} />)).toContain('1.19×');
    expect(formatCount(1234.5, 1)).toBe('1,234.5');
    expect(formatPercent(0.5, 0)).toBe('50%');
  });
});

describe('PageLayout', () => {
  it('shows the title, subtitle, actions, tabs, summary and side column', () => {
    const markup = html(
      <PageLayout
        title="People"
        subtitle="120 staff"
        actions={<button type="button">Hire</button>}
        tabs={[
          { key: 'roster', label: 'Roster', to: '/game/x/people' },
          { key: 'skills', label: 'Skills', count: 12 },
        ]}
        activeTab="roster"
        summary={<div>tiles</div>}
        side={<div>side panel</div>}
      >
        <div>main panel</div>
      </PageLayout>,
    );
    expect(markup).toContain('<h1>People</h1>');
    expect(markup).toContain('120 staff');
    expect(markup).toContain('tst-page-actions');
    const tag = (key: string) => markup.match(new RegExp(`<[^>]*page-tab-${key}[^>]*>`))?.[0] ?? '';
    expect(tag('roster')).toContain('aria-selected="true"');
    expect(tag('skills')).toContain('aria-selected="false"');
    expect(markup).toContain('href="/game/x/people"');
    expect(markup).toContain('tst-page-body--side');
    expect(markup).toContain('side panel');
    expect(markup).toContain('>12<');
  });

  it('leaves out what it is not given', () => {
    const markup = html(<PageLayout title="Bare">body</PageLayout>);
    expect(markup).not.toContain('role="tablist"');
    expect(markup).not.toContain('tst-page-summary');
    expect(markup).not.toContain('tst-page-body--side');
  });
});

describe('states', () => {
  it('an empty state names what is missing and what to do', () => {
    const markup = html(
      <EmptyState title="No bank yet" action={<a href="#x">Apply for a charter</a>}>
        A bank needs a Banking line.
      </EmptyState>,
    );
    expect(markup).toContain('No bank yet');
    expect(markup).toContain('A bank needs a Banking line.');
    expect(markup).toContain('Apply for a charter');
  });

  it('an error offers Try again only when the screen can refetch', () => {
    const err = new Error('Internal Server Error');
    expect(html(<LoadError title="Could not load" error={err} />)).not.toContain('Try again');
    expect(html(<LoadError title="Could not load" error={err} onRetry={() => {}} />)).toContain(
      'Try again',
    );
  });
});
