import { Modal } from '@mantine/core';
import { GROUPS } from '../lib/nav';

const SHORTCUTS: readonly [string, string][] = [
  ['Space or Enter', 'Continue to the next month'],
  ['H', 'Go on holiday'],
  ['1–9, 0', 'Jump to a screen in the left nav'],
  ['G then a letter', 'Go to a group (again: its next screen)'],
  ['[ and ]', 'The previous and next tab'],
  ['/', 'Filter the table on this screen'],
  ['Ctrl+K', 'Search screens, people, products, rivals and news'],
  ['?', 'Show these shortcuts'],
  ['Esc', 'Close a dialog'],
];

/** Every keyboard shortcut (M7b: `?`; M64: groups, tabs and search). */
export function ShortcutHelp({ onClose }: { onClose: () => void }) {
  return (
    <Modal opened onClose={onClose} title="Keyboard shortcuts" centered>
      <table className="tst-table" style={{ width: '100%' }} data-testid="shortcut-list">
        <tbody>
          {SHORTCUTS.map(([key, what]) => (
            <tr key={key}>
              <td className="tst-num" style={{ whiteSpace: 'nowrap', paddingRight: 16 }}>
                <kbd>{key}</kbd>
              </td>
              <td>{what}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table
        className="tst-table"
        style={{ width: '100%', marginTop: 12 }}
        data-testid="group-keys"
      >
        <tbody>
          {GROUPS.map((g) => (
            <tr key={g.key}>
              <td className="tst-num" style={{ whiteSpace: 'nowrap', paddingRight: 16 }}>
                <kbd>G</kbd> <kbd>{g.letter}</kbd>
              </td>
              <td>{g.label}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="tst-muted" style={{ fontSize: 12, marginBottom: 0 }}>
        Shortcuts are off while you type in a box.
      </p>
    </Modal>
  );
}
