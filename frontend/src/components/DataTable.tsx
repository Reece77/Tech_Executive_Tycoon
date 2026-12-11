import { NativeSelect, TextInput } from '@mantine/core';
import type { ReactTable, RowData } from '@tanstack/react-table';
import {
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type HTMLAttributes,
  type ReactNode,
  type UIEvent,
} from 'react';
import { TABLE_SEARCH_ATTR } from '../hooks/useGameHotkeys';
import {
  ROW_PX,
  VIEW_PX,
  columnTerm,
  headerText,
  rowWindow,
  WINDOW_FROM,
  type GameTableFeatures,
} from '../lib/table';
import { filterText, queryWords, rowMatches } from '../lib/tableFilter';
import type { TableViewsApi } from '../hooks/useTableViews';
import { viewsOf } from '../hooks/useGameTable';
import { ColumnsMenu } from './ColumnsMenu';
import { EmptyState } from './ScreenState';
import { Term } from './Term';
import { ViewsMenu } from './ViewsMenu';

const ARROWS = { asc: ' ▲', desc: ' ▼' } as const;

/** The filter box above a table (M64). Without `match`, a row matches when every word of the
 * query appears in one of its visible cells' values (or the chosen column's, with `byColumn`). */
export interface TableFilter<T> {
  label?: string; // the box's accessible name
  placeholder?: string;
  match?: (row: T, words: string[]) => boolean;
  byColumn?: boolean; // a select to search one column instead of all
  testId?: string;
  initial?: string; // the query the box opens with (e.g. from the URL)
}

interface Props<T extends RowData> {
  table: ReactTable<GameTableFeatures, T>;
  label: string;
  rowTestId?: string;
  selectedRowId?: string;
  empty?: string;
  rowProps?: (row: T) => HTMLAttributes<HTMLTableRowElement>; // e.g. draggable rows (Org)
  views?: TableViewsApi; // saved column views (M7b): the menu shows above the table
  filter?: TableFilter<T>; // M64: a filter box above the table (`/` focuses it)
  columnsMenu?: boolean; // M64: a column chooser for a table without saved views
  toolbar?: ReactNode; // M64: the screen's own controls, left of the filter
}

/** Table markup for a TanStack table: header click sorts, wide tables scroll in the panel. */
export function DataTable<T extends RowData>({
  table,
  label,
  rowTestId,
  selectedRowId,
  empty,
  rowProps,
  views,
  filter,
  columnsMenu,
  toolbar,
}: Props<T>) {
  const [query, setQuery] = useState(filter?.initial ?? '');
  const [scope, setScope] = useState('');
  const allRows = table.getRowModel().rows;
  const words = queryWords(query);
  const visibleColumns = table.getVisibleLeafColumns();
  const scopeOptions = useMemo(
    () =>
      visibleColumns
        .filter((c) => c.accessorFn !== undefined && headerText(c) !== c.id)
        .map((c) => ({ value: c.id, label: headerText(c) })),
    [visibleColumns],
  );
  const rows =
    !filter || words.length === 0
      ? allRows
      : allRows.filter((row) => {
          if (filter.match && !scope) return filter.match(row.original, words);
          const cells = row
            .getVisibleCells()
            .filter((c) => (scope ? c.column.id === scope : true))
            .map((c) => filterText(c.getValue()));
          return rowMatches(cells, words);
        });
  const windowed = rows.length > WINDOW_FROM;
  const wrap = useRef<HTMLDivElement>(null);
  const firstRow = useRef<HTMLTableRowElement>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewport, setViewport] = useState(VIEW_PX);
  const [rowPx, setRowPx] = useState(ROW_PX);
  useLayoutEffect(() => {
    if (!windowed) return;
    const height = wrap.current?.clientHeight ?? 0;
    if (height > 0 && height !== viewport) setViewport(height);
    const row = firstRow.current?.offsetHeight ?? 0;
    if (row > 0 && row !== rowPx) setRowPx(row);
  }, [windowed, viewport, rowPx, rows.length]);
  const span = windowed
    ? rowWindow(rows.length, scrollTop, viewport, rowPx)
    : { start: 0, end: rows.length, before: 0, after: 0 };
  const columns = table.getVisibleLeafColumns().length;
  const onScroll = windowed
    ? (e: UIEvent<HTMLDivElement>) => setScrollTop(e.currentTarget.scrollTop)
    : undefined;
  const body = (
    <div
      ref={wrap}
      className={windowed ? 'tst-table-wrap tst-table-wrap--windowed' : 'tst-table-wrap'}
      onScroll={onScroll}
    >
      <table
        className="tst-table"
        aria-label={label}
        aria-rowcount={windowed ? rows.length + 1 : undefined}
      >
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map((header) => {
                if (header.isPlaceholder) return <th key={header.id} />;
                const sorted = header.column.getIsSorted();
                const toggle = header.column.getToggleSortingHandler();
                return (
                  <th
                    key={header.id}
                    aria-sort={
                      sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : undefined
                    }
                  >
                    {header.column.getCanSort() && toggle ? (
                      <button type="button" onClick={toggle}>
                        <Term term={columnTerm(header.column)}>
                          <table.FlexRender header={header} />
                        </Term>
                        {sorted ? ARROWS[sorted] : ''}
                      </button>
                    ) : (
                      <Term term={columnTerm(header.column)}>
                        <table.FlexRender header={header} />
                      </Term>
                    )}
                  </th>
                );
              })}
            </tr>
          ))}
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={columns}>
                {/* M66: the shared empty state, inside the table */}
                <EmptyState
                  title={
                    words.length > 0 && allRows.length > 0
                      ? `No rows match “${query.trim()}”.`
                      : (empty ?? 'Nothing to show yet.')
                  }
                  testId="table-empty"
                />
              </td>
            </tr>
          ) : (
            <>
              {span.before > 0 && (
                <tr aria-hidden="true" style={{ height: span.before }}>
                  <td colSpan={columns} />
                </tr>
              )}
              {rows.slice(span.start, span.end).map((row, i) => (
                <tr
                  key={row.id}
                  ref={i === 0 ? firstRow : undefined}
                  aria-rowindex={windowed ? span.start + i + 2 : undefined}
                  data-testid={rowTestId}
                  data-selected={row.id === selectedRowId}
                  {...rowProps?.(row.original)}
                >
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id}>
                      <table.FlexRender cell={cell} />
                    </td>
                  ))}
                </tr>
              ))}
              {span.after > 0 && (
                <tr aria-hidden="true" style={{ height: span.after }}>
                  <td colSpan={columns} />
                </tr>
              )}
            </>
          )}
        </tbody>
      </table>
    </div>
  );
  // M66: a table made by useGameTable brings its saved views with it.
  const savedViews = views ?? viewsOf(table);
  const chooser = savedViews ? (
    <ViewsMenu table={table} views={savedViews} label={label} />
  ) : columnsMenu ? (
    <ColumnsMenu table={table} label={label} />
  ) : null;
  if (!chooser && !filter && !toolbar) return body;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div className="tst-table-toolbar">
        {toolbar}
        <div style={{ display: 'flex', gap: 8, marginLeft: 'auto', alignItems: 'center' }}>
          {filter?.byColumn && (
            <NativeSelect
              w={150}
              aria-label={`Search in a column of ${label}`}
              value={scope}
              onChange={(e) => setScope(e.currentTarget.value)}
              data={[{ value: '', label: 'Every column' }, ...scopeOptions]}
              data-testid="table-filter-scope"
            />
          )}
          {filter && (
            <TextInput
              w={220}
              type="search"
              placeholder={filter.placeholder ?? 'Filter  ( / )'}
              aria-label={filter.label ?? `Filter ${label}`}
              {...{ [TABLE_SEARCH_ATTR]: '' }}
              leftSection={<span style={{ fontSize: 12 }}>Filter</span>}
              leftSectionWidth={48}
              value={query}
              onChange={(e) => setQuery(e.currentTarget.value)}
              data-testid={filter.testId ?? 'table-filter'}
            />
          )}
          {chooser}
        </div>
      </div>
      {body}
    </div>
  );
}
