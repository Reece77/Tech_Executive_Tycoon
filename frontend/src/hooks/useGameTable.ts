import {
  useTable,
  type RowData,
  type SortingState,
  type TableOptions,
} from '@tanstack/react-table';
import { gameTableFeatures, type GameTableFeatures } from '../lib/table';
import { useTableViews, type TableViewsApi } from './useTableViews';

// M66: every table has saved column views (M7b; docs/ui/components.md). A game table is made
// here: the table's sort, column visibility and order come from its named views, stored in
// saves/ui_settings.json under `tableId`, and DataTable shows the views menu for it without the
// screen passing anything more. A screen's starting sort (`initialState.sorting`) is the table's
// Default view.

const ATTACHED = new WeakMap<object, TableViewsApi>();

type GameTableOptions<T extends RowData> = Omit<TableOptions<GameTableFeatures, T>, 'features'>;

/** A game table with saved views. `tableId` is unique per table and stable across releases
 * (views are stored under it): lower case, `screen.table`. */
export function useGameTable<T extends RowData>(tableId: string, options: GameTableOptions<T>) {
  const sorting = (options.initialState as { sorting?: SortingState } | undefined)?.sorting;
  const views = useTableViews(tableId, {
    sorting: sorting ?? [],
    columnVisibility: {},
    columnOrder: [],
  });
  const table = useTable<GameTableFeatures, T>({
    features: gameTableFeatures,
    ...options,
    ...views.tableProps,
  } as TableOptions<GameTableFeatures, T>);
  ATTACHED.set(table, views);
  return table;
}

/** The saved views of a table made by `useGameTable` (DataTable's views menu). */
export function viewsOf(table: object): TableViewsApi | undefined {
  return ATTACHED.get(table);
}
