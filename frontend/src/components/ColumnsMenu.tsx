import { Button, Checkbox, Menu } from '@mantine/core';
import type { ReactTable, RowData } from '@tanstack/react-table';
import { headerText, type GameTableFeatures } from '../lib/table';

// M64: the column chooser of a table without saved views (docs/ui/components.md). A table with
// views (M7b) chooses its columns in the views menu instead.

export function ColumnsMenu<T extends RowData>({
  table,
  label,
}: {
  table: ReactTable<GameTableFeatures, T>;
  label: string;
}) {
  const columns = table.getAllLeafColumns().filter((c) => c.getCanHide() && headerText(c) !== c.id);
  const hidden = columns.filter((c) => !c.getIsVisible()).length;
  return (
    <Menu closeOnItemClick={false} position="bottom-end" width={240}>
      <Menu.Target>
        <Button variant="default" size="sm" h={36} data-testid="columns-menu">
          Columns{hidden ? ` (${hidden} hidden)` : ''} ▾
        </Button>
      </Menu.Target>
      <Menu.Dropdown mah={420} style={{ overflowY: 'auto' }} aria-label={`Columns of ${label}`}>
        <Menu.Label>Columns of {label}</Menu.Label>
        {columns.map((c) => (
          <div key={c.id} style={{ padding: '3px 12px' }}>
            <Checkbox
              size="xs"
              checked={c.getIsVisible()}
              onChange={() => c.toggleVisibility()}
              label={headerText(c)}
              data-testid={`column-${c.id}`}
            />
          </div>
        ))}
      </Menu.Dropdown>
    </Menu>
  );
}
