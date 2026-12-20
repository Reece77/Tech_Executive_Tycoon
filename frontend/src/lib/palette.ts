// The command palette's matching and hotkey (M29, 42.4).
import { useEffect } from 'react';
import { GUIDES } from './guides';

export interface Option {
  key: string;
  label: string;
  detail: string;
  kind: string;
  path: string;
  words?: string; // M71: matched but not shown (a concept's other names, a guide's text)
}

// M71 (playtest 7 card 2): concepts a player types that are not a screen's name.
const CONCEPTS: readonly { label: string; path: string; where: string; words: string }[] = [
  {
    label: 'Currency and hedging',
    path: 'finance/currency',
    where: 'Finance › Currency',
    words: 'currency currencies exchange rate fx hedge hedging foreign dollar',
  },
  {
    label: 'Suppliers and offtakes',
    path: 'markets/commodities',
    where: 'Markets › Commodities',
    words: 'supplier suppliers offtake contract commodity commodities supply',
  },
  {
    label: 'Negotiate a hire',
    path: 'recruitment',
    where: 'Recruitment',
    words: 'negotiation negotiate talks offer counter salary contract hire',
  },
  {
    label: 'Negotiate an offtake',
    path: 'markets/commodities',
    where: 'Markets › Commodities',
    words: 'negotiation negotiate talks supplier offtake price renewal',
  },
];

/** Every Guide entry and concept, for the palette (M71: concepts are searchable). */
export function conceptOptions(): Option[] {
  const guides = Object.entries(GUIDES).map(([key, g]) => ({
    key: `guide-${key}`,
    label: `${g.title} guide`,
    detail: 'What it is and where to start',
    kind: 'guide',
    path: `guide/${key}`,
    words: `${g.what} ${g.start.join(' ')}`,
  }));
  const concepts = CONCEPTS.map((c) => ({
    key: `concept-${c.label}`,
    label: c.label,
    detail: c.where,
    kind: 'concept',
    path: c.path,
    words: c.words,
  }));
  return [...concepts, ...guides];
}

/** Options matching every word of the query, screens first, best (prefix) matches first. */
export function matchOptions(options: readonly Option[], query: string): Option[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  const scored = options
    .map((o) => {
      const hay = `${o.label} ${o.detail} ${o.words ?? ''}`.toLowerCase();
      if (!words.every((w) => hay.includes(w))) return null;
      const label = o.label.toLowerCase();
      const score =
        (label.startsWith(words[0]) ? 0 : 2) +
        (o.kind === 'screen' ? 0 : o.kind === 'concept' ? 1 : 2);
      return { o, score };
    })
    .filter((x): x is { o: Option; score: number } => x !== null);
  scored.sort((a, b) => a.score - b.score || a.o.label.localeCompare(b.o.label));
  return scored.map((x) => x.o);
}

/** Ctrl+K and Cmd+K open the palette, even while typing elsewhere. */
export function usePaletteHotkey(onOpen: () => void) {
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        onOpen();
      }
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onOpen]);
}
