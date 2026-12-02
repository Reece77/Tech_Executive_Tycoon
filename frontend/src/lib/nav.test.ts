// M64 (docs/ui/navigation.md, Reece 2026-12-02): the map's 30 destinations in 7 groups, a home
// for every route, and the G + letter and [ ] keys.
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import {
  crumbs,
  DESTINATIONS,
  destinationOf,
  FINANCE_TAB_HOMES,
  groupJump,
  GROUPS,
  ROUTE_HOMES,
  SCREENS,
  sideGroups,
  tabsOf,
  tabStep,
} from './nav';

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
const gameBlock = app.slice(app.indexOf('path="/game/:saveId"'), app.indexOf('path="*"'));
const gameRoutes = [...gameBlock.matchAll(/<Route\s+path="([^"]+)"/g)]
  .map((m) => m[1])
  .filter((p) => p !== '/game/:saveId');
// Screens outside the side bar: the top bar's menu, and tabs another screen draws today.
const OFF_MAP = new Set(['saves', 'settings', 'finance/statements', 'history/timeline']);

describe('the map', () => {
  it('has 30 destinations in 7 groups, each group with its own letter', () => {
    expect(DESTINATIONS).toHaveLength(30);
    expect(GROUPS).toHaveLength(7);
    expect(new Set(GROUPS.map((g) => g.letter)).size).toBe(7);
    for (const g of GROUPS) expect(DESTINATIONS.some((d) => d.group === g.key)).toBe(true);
    expect(new Set(DESTINATIONS.map((d) => d.key)).size).toBe(30);
  });

  it('puts every screen in exactly one destination, except the top-bar ones', () => {
    for (const s of SCREENS) {
      const homes = DESTINATIONS.filter((d) => tabsOf(d).some((t) => t.path === s.path));
      expect(homes.length, s.path).toBe(OFF_MAP.has(s.path) ? 0 : 1);
    }
  });

  it('gives every game route of App.tsx a home, and names no route App.tsx lacks', () => {
    expect(gameRoutes.length).toBeGreaterThan(50);
    expect(new Set(Object.keys(ROUTE_HOMES))).toEqual(new Set(gameRoutes));
    const first = new Set([
      ...DESTINATIONS.flatMap((d) => [d.key, ...tabsOf(d).map((t) => t.path.split('/')[0])]),
      'events',
      'guide',
      'settings',
      'saves',
      'world',
      'finance',
    ]);
    for (const home of Object.values(ROUTE_HOMES))
      expect(first.has(home.split('/')[0]), home).toBe(true);
  });

  it("gives every Finance tab a home (Finance's tabs share one route)", () => {
    const finance = readFileSync(new URL('../screens/FinanceScreen.tsx', import.meta.url), 'utf8');
    const keys = [...finance.matchAll(/\{ key: '([a-z]+)', label:/g)].map((m) => m[1]);
    expect(keys.length).toBeGreaterThan(8);
    expect(new Set(Object.keys(FINANCE_TAB_HOMES))).toEqual(new Set(keys));
  });
});

describe('where a path belongs', () => {
  it('finds the destination of screens, tabs and detail pages', () => {
    expect(destinationOf('people/7')?.key).toBe('people');
    expect(destinationOf('products/12')?.key).toBe('products');
    expect(destinationOf('products/pharma/programme/3')?.key).toBe('health');
    expect(destinationOf('finance/captable')?.key).toBe('capital');
    expect(destinationOf('finance/statements')?.key).toBe('accounts');
    expect(destinationOf('competitors/world-news?company=3')?.key).toBe('competitors');
    expect(destinationOf('settings')).toBeUndefined();
  });

  it('heads a screen outside the map with its own crumb', () => {
    expect(crumbs('settings', new Map())).toEqual([{ label: 'Settings', path: null }]);
    expect(crumbs('finance/meetings', new Map())).toEqual([
      { label: 'Board', path: 'finance/board' },
      { label: 'Meetings', path: null },
    ]);
  });
});

describe('keys', () => {
  const all = null; // every screen open, as while loading or with Show everything
  it('G + letter goes to the group, then on through it, wrapping', () => {
    expect(groupJump('d', 'people', all)).toBe('inbox');
    expect(groupJump('D', 'inbox', all)).toBe('overview');
    expect(groupJump('D', 'history/charts', all)).toBe('inbox'); // History is last: wraps
    expect(groupJump('S', 'inbox', all)).toBe('products/exploration');
    expect(groupJump('S', 'products/mines', all)).toBe('products/fabs'); // Resources -> Chips
    expect(groupJump('x', 'inbox', all)).toBeNull();
  });

  it('G + letter skips closed destinations and does nothing for a closed group', () => {
    const fresh = new Set<string>();
    expect(groupJump('S', 'inbox', fresh)).toBeNull();
    expect(groupJump('S', 'inbox', new Set(['fabs']))).toBe('products/fabs');
    expect(sideGroups(fresh).some((g) => g.key === 'industries')).toBe(false);
  });

  it('[ and ] step through the open tabs of the destination on screen', () => {
    expect(tabStep('finance/captable', 1, all)).toBe('finance/fundraising');
    expect(tabStep('finance/captable', -1, all)).toBe('finance/stock'); // wraps
    expect(tabStep('finance', 1, all)).toBe('finance/divisions');
    expect(tabStep('finance/statements', 1, all)).toBe('finance/divisions');
    expect(tabStep('people', 1, new Set())).toBeNull(); // Family closed: one tab
    expect(tabStep('people', 1, new Set(['family']))).toBe('people/family');
    expect(tabStep('overview', 1, all)).toBeNull();
  });
});
