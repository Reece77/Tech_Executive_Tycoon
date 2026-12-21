import { Modal, TextInput } from '@mantine/core';
import { useDebouncedValue } from '@mantine/hooks';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import { useUnlockedKeys } from '../hooks/onboarding';
import { useSearch, type SearchResult } from '../hooks/search';
import { destinationOf, homePath, pathIsOpen, SCREENS } from '../lib/nav';
import { conceptOptions, matchOptions, type Option } from '../lib/palette';
import { pushRecent, readRecent } from '../lib/recent';

// The command palette (M29, 42.4; M64 global search): Ctrl+K (or Cmd+K) jumps to any open
// screen, matched here by its name or its destination's, or to a person, product, facility,
// rival or news item, found by the read-only /search route. With nothing typed it lists recent
// items.

const MAX_SHOWN = 12;
const KIND_LABELS: Record<string, string> = {
  screen: 'Screen',
  person: 'Person',
  product: 'Product',
  facility: 'Facility',
  rival: 'Rival',
  rival_product: 'Rival product',
  guide: 'Guide',
  concept: 'Concept',
  news: 'News',
};
const SEARCH_DEBOUNCE_MS = 120; // typing pause before the server search (a display delay)

function toOption(e: SearchResult): Option {
  return {
    key: `${e.kind}-${e.id}`,
    label: e.label,
    detail: e.detail,
    kind: e.kind,
    path: homePath(e.path),
  };
}

export function CommandPalette({
  saveId,
  opened,
  onClose,
}: {
  saveId: string;
  opened: boolean;
  onClose: () => void;
}) {
  return (
    <Modal
      opened={opened}
      onClose={onClose}
      title="Go to"
      size="lg"
      data-testid="command-palette"
      transitionProps={{ duration: 0 }}
    >
      {opened && <PaletteBody saveId={saveId} onClose={onClose} />}
    </Modal>
  );
}

function PaletteBody({ saveId, onClose }: { saveId: string; onClose: () => void }) {
  const navigate = useNavigate();
  const unlocked = useUnlockedKeys(saveId);
  const [query, setQuery] = useState('');
  const [debounced] = useDebouncedValue(query, SEARCH_DEBOUNCE_MS);
  const search = useSearch(saveId, debounced);
  const [index, setIndex] = useState(0);
  const [recent] = useState(() => readRecent(saveId));

  const screens = useMemo<Option[]>(
    () =>
      SCREENS.filter((s) => pathIsOpen(s.path, unlocked)).map((s) => {
        const d = destinationOf(s.path);
        return {
          key: `screen-${s.path}`,
          label: s.label,
          detail: d && d.label !== s.label ? `Screen · ${d.label}` : 'Screen',
          kind: 'screen',
          path: s.path,
        };
      }),
    [unlocked],
  );
  // M71 (playtest 7 card 2): concepts and every Guide entry, matched here like screens
  const concepts = useMemo<Option[]>(
    () => conceptOptions().filter((o) => pathIsOpen(o.path, unlocked)),
    [unlocked],
  );
  // Screens first (matched here), then the server's results for the same words.
  const found =
    search.data && search.data.query === query.trim()
      ? search.data.results.filter((r) => pathIsOpen(r.path, unlocked)).map(toOption)
      : [];
  const shown: Option[] = query.trim()
    ? [...matchOptions([...screens, ...concepts], query), ...found].slice(0, MAX_SHOWN)
    : recent
        .filter((r) => pathIsOpen(r.path, unlocked))
        .map((r) => ({ key: `recent-${r.path}`, ...r, detail: KIND_LABELS[r.kind] ?? '' }));

  const go = (o: Option) => {
    pushRecent(saveId, { label: o.label, path: o.path, kind: o.kind });
    onClose();
    void navigate(`/game/${saveId}/${o.path}`);
  };

  return (
    <>
      <TextInput
        data-autofocus
        placeholder="A screen, person, product, facility, rival, concept or news"
        value={query}
        aria-label="Search screens, people, products, facilities, rivals and news"
        data-testid="palette-input"
        onChange={(e) => {
          setQuery(e.currentTarget.value);
          setIndex(0);
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setIndex((i) => Math.min(i + 1, Math.max(shown.length - 1, 0)));
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setIndex((i) => Math.max(i - 1, 0));
          } else if (e.key === 'Enter' && shown[index]) {
            e.preventDefault();
            go(shown[index]);
          }
        }}
      />
      <div role="listbox" aria-label="Results" style={{ marginTop: 10 }}>
        {!query.trim() && shown.length > 0 && (
          <div className="tst-muted" style={{ fontSize: 12, padding: '4px 8px' }}>
            Recent
          </div>
        )}
        {shown.map((o, i) => (
          <button
            key={o.key}
            type="button"
            role="option"
            aria-selected={i === index}
            className="tst-row"
            data-testid="palette-option"
            onMouseEnter={() => setIndex(i)}
            onClick={() => go(o)}
            style={{
              width: '100%',
              border: 0,
              cursor: 'pointer',
              textAlign: 'left',
              background: i === index ? 'var(--tst-panel-active)' : 'transparent',
              color: 'var(--tst-text)',
              borderRadius: 6,
              padding: '6px 8px',
            }}
          >
            <span>{o.label}</span>
            <span className="tst-muted" style={{ fontSize: 12 }}>
              {o.kind === 'screen' ? o.detail : `${KIND_LABELS[o.kind] ?? o.kind} · ${o.detail}`}
            </span>
          </button>
        ))}
        {query.trim() && shown.length === 0 && (
          <p className="tst-muted" style={{ margin: '8px', fontSize: 13 }}>
            {search.isFetching || debounced !== query ? 'Searching…' : 'Nothing matches.'}
          </p>
        )}
      </div>
    </>
  );
}
