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
      <dl className="tst-keys" data-testid="shortcut-list">
        {SHORTCUTS.map(([key, what]) => (
          <div key={key}>
            <dt>
              <kbd>{key}</kbd>
            </dt>
            <dd>{what}</dd>
          </div>
        ))}
      </dl>
      <dl className="tst-keys" data-testid="group-keys">
        {GROUPS.map((g) => (
          <div key={g.key}>
            <dt>
              <kbd>G</kbd> <kbd>{g.letter}</kbd>
            </dt>
            <dd>{g.label}</dd>
          </div>
        ))}
      </dl>
      <p className="tst-muted" style={{ fontSize: 12, marginBottom: 0 }}>
        Shortcuts are off while you type in a box.
      </p>
    </Modal>
  );
}
