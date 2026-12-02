import { describe, expect, it } from 'vitest';
import { GUIDES, whatNextHref } from './guides';
import { intersectKinds, kindChoices, tabKinds } from './inbox';
import { crumbs, hotkeyOf, isOpen, screenOf, SCREENS, sideGroups } from './nav';
import { matchOptions, type Option } from './palette';

// M29 (formulas.md 42.1, 42.4): the side bar, breadcrumbs, the palette's matching and the
// inbox tabs.

describe('side bar', () => {
  // M64: destinations in groups (docs/ui/navigation.md); a destination is open with any tab.
  const paths = (unlocked: Set<string> | null) =>
    sideGroups(unlocked).flatMap((g) => g.destinations.map((d) => d.path));
  it('hides locked screens and empty groups', () => {
    const groups = sideGroups(new Set());
    expect(paths(new Set())).toContain('inbox');
    expect(paths(new Set())).toContain('products/markets');
    expect(paths(new Set())).not.toContain('products/fabs');
    expect(groups.map((g) => g.key)).not.toContain('chain');
    expect(groups.map((g) => g.key)).not.toContain('industries');
  });

  it('shows a screen once it unlocks, and everything while loading', () => {
    const chain = sideGroups(new Set(['fabs'])).find((g) => g.key === 'chain');
    expect(chain?.destinations.map((d) => d.path)).toEqual(['products/fabs']);
    const people = (unlocked: Set<string>) =>
      sideGroups(unlocked)
        .find((g) => g.key === 'people')
        ?.destinations.flatMap((d) => d.open.map((t) => t.path));
    expect(people(new Set())).not.toContain('people/family'); // M36: only with a family
    expect(people(new Set(['family']))).toContain('people/family');
    expect(paths(null)).toHaveLength(30);
  });

  it('keeps hotkeys 1-9 and 0 on the first ten screens', () => {
    expect(hotkeyOf('inbox')).toBe('1');
    expect(hotkeyOf('saves')).toBe('0');
    expect(hotkeyOf('products/fabs')).toBeNull();
  });

  it('has a guide for every unlockable screen', () => {
    for (const s of SCREENS) if (s.unlock) expect(GUIDES[s.unlock]).toBeDefined();
    expect(isOpen(SCREENS[0], new Set())).toBe(true);
  });
});

describe('breadcrumbs', () => {
  it('names parents and the item', () => {
    const names = new Map([['people/7', 'Ana Ruiz']]);
    expect(crumbs('people/7', names)).toEqual([
      { label: 'People', path: 'people' },
      { label: 'Ana Ruiz', path: null },
    ]);
    // M64: a screen's destination heads its crumbs (Fabs is the Chips destination's first tab)
    expect(crumbs('products/fabs', names)).toEqual([{ label: 'Chips', path: null }]);
    expect(crumbs('products/equipment', names)).toEqual([
      { label: 'Chips', path: 'products/fabs' },
      { label: 'Equipment', path: null },
    ]);
    expect(crumbs('inbox', names)).toEqual([{ label: 'Inbox', path: null }]);
    expect(screenOf('finance/captable')?.label).toBe('Cap table');
    expect(crumbs('people/family', names)).toEqual([
      { label: 'People', path: 'people' },
      { label: 'Family', path: null },
    ]);
  });
});

describe('command palette', () => {
  const options: Option[] = [
    { key: 's', label: 'Fabs', detail: 'Screen', kind: 'screen', path: 'products/fabs' },
    { key: 'p', label: 'Ana Ruiz', detail: 'Software engineer', kind: 'person', path: 'people/7' },
    { key: 'r', label: 'Fabrikam', detail: 'Rival', kind: 'rival', path: 'competitors/3' },
  ];
  it('matches every word, screens and prefixes first', () => {
    expect(matchOptions(options, 'fab').map((o) => o.key)).toEqual(['s', 'r']);
    expect(matchOptions(options, 'ana engineer').map((o) => o.key)).toEqual(['p']);
    expect(matchOptions(options, '  ')).toEqual([]);
  });
});

describe('inbox tabs', () => {
  it('keeps the right kinds', () => {
    expect(tabKinds('digest')).toEqual(['digest']);
    expect(tabKinds('news')).toContain('market_news');
    expect(tabKinds('news')).toContain('unlock');
    expect(tabKinds('all')).toBeNull();
    expect(intersectKinds(null, ['a', 'b'], ['b', 'c'])).toEqual(['b']);
    expect(intersectKinds(null, null)).toBeNull();
    expect(kindChoices().find((c) => c.label === 'Finance')?.kinds).toContain('round_closed');
  });

  it('links What next items to their screens', () => {
    const item = { key: 'unlock', text: '', link_kind: 'guide', link_id: null, link_key: 'fabs' };
    expect(whatNextHref('s', item)).toBe('/game/s/guide/fabs');
    expect(whatNextHref('s', { ...item, link_kind: 'event', link_id: 4 })).toBe('/game/s/events/4');
    expect(whatNextHref('s', { ...item, link_kind: 'board' })).toBe('/game/s/finance/board');
  });
});
