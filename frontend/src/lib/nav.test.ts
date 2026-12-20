// M64 (docs/ui/navigation.md, Reece 2026-12-02): the map's 30 destinations in 7 groups, a home
// for every route, and the G + letter and [ ] keys.
import { readFileSync } from 'node:fs';
import { createElement, type ComponentType } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { matchPath, MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import { Moved } from '../components/Redirects';
import {
  crumbs,
  DESTINATIONS,
  destinationOf,
  FINANCE_TAB_HOMES,
  groupJump,
  GROUPS,
  pathIsOpen,
  homePath,
  legacyKey,
  REDIRECTS,
  SCREENS,
  sideGroups,
  tabsOf,
  tabStep,
} from './nav';

// M71r-B (review 12 item 28): static rendering runs no effects, so a <Navigate> shows where it
// would go instead of going; every other export of react-router is the real one.
vi.mock('react-router', async (importOriginal) => {
  const real = await importOriginal<typeof import('react-router')>();
  return {
    ...real,
    Navigate: ({ to }: { to: string }) => createElement('a', { 'data-navigate': to }),
  };
});

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
const gameBlock = app.slice(app.indexOf('path="/game/:saveId"'), app.lastIndexOf('path="*"'));
const gameRoutes = [...gameBlock.matchAll(/<Route\s+path="([^"]+)"/g)]
  .map((m) => m[1])
  .filter((p) => p !== '/game/:saveId');
// Screens outside the side bar: the top bar's menu, and the first tab under another path.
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

  it('names a live route for every screen of the map', () => {
    for (const sc of SCREENS) expect(liveRoute(sc.path), sc.path).not.toBeNull();
  });
});

// Every game route of App.tsx before M66 (M64's audit, docs/ui/audit.md): each must still land
// on a live screen, through a redirect if it moved.
const OLD_ROUTES = [
  'inbox/:itemId?',
  'events/:eventId',
  'overview',
  'press',
  'automation',
  'history',
  'history/:tab',
  'settings',
  'saves',
  'guide/:guideKey?',
  ':section',
  'people',
  'people/family',
  'people/:personId',
  'recruitment',
  'org',
  'org/offices',
  'products',
  'products/research',
  'products/:productId',
  'products/markets',
  'products/markets/:category',
  'products/hardware',
  'products/infrastructure',
  'products/vehicles',
  'products/vehicles/cars/:productId',
  'products/mobility',
  'products/robotics',
  'products/space',
  'products/telecom',
  'products/bank',
  'products/payments',
  'products/insurance',
  'products/studio',
  'products/streaming',
  'products/games',
  'products/social',
  'products/medical',
  'products/pharma',
  'products/pharma/programme/:programmeId',
  'products/pharma/plant/:plantId',
  'products/government',
  'products/exploration',
  'products/mines',
  'products/refineries',
  'products/fabs',
  'products/equipment',
  'products/power',
  'products/power/plants/:facilityId',
  'finance',
  'finance/:tab',
  'finance/currency',
  'competitors',
  'competitors/:rivalId',
  'competitors/intelligence',
  'competitors/rankings',
  'competitors/world-news',
  'competitors/platforms',
  'competitors/regulation',
  'competitors/world',
];
// A concrete path for a pattern: parameters filled with examples.
const SAMPLE: Record<string, string> = {
  itemId: '12',
  eventId: '3',
  tab: 'charts',
  guideKey: 'offices',
  section: 'not-a-screen',
  personId: '7',
  productId: '9',
  category: 'b2b_saas',
  programmeId: '2',
  plantId: '4',
  facilityId: '5',
  rivalId: '8',
};
const example = (pattern: string) =>
  pattern
    .split('/')
    .map((p) => (p.startsWith(':') ? SAMPLE[p.slice(1).replace(/\?$/, '')] : p))
    .join('/');
const CATCH_ALL = new Set(['*', 'finance/:tab']);
const live = gameRoutes.filter((r) => !CATCH_ALL.has(r));

/** The live (non-redirect) route a concrete path renders, by React Router's own matching. */
function liveRoute(path: string): string | null {
  // the most specific match wins, as in React Router: static segments before parameters
  const hits = live.filter((r) => matchPath({ path: `/${r}`, end: true }, `/${path}`));
  const static_ = hits.filter((r) => !r.includes(':'));
  return static_[0] ?? hits[0] ?? null;
}

/** Follow a path through the redirects as App.tsx does; null if it never lands. */
function land(path: string): string | null {
  for (let hop = 0; hop < 3; hop++) {
    const bare = path.split('?')[0];
    const moved = Object.keys(REDIRECTS).find((from) =>
      matchPath({ path: `/${from}`, end: true }, `/${bare}`),
    );
    if (moved) {
      path = homePath(path);
      continue;
    }
    if (liveRoute(bare)) return path;
    const tab = matchPath({ path: '/finance/:tab', end: true }, `/${bare}`);
    if (tab) {
      path = FINANCE_TAB_HOMES[tab.params.tab ?? ''] ?? 'finance/statements';
      continue;
    }
    return '*'; // M66 (review 11 #14): the in-game not-found page
  }
  return null;
}

describe('M66: the new paths and their live redirects', () => {
  it('renders no old path that moved: each is a redirect, not a screen', () => {
    for (const from of Object.keys(REDIRECTS)) {
      expect(gameRoutes.includes(from), from).toBe(false);
      const tab = from.startsWith('finance/') && from.split('/')[1] in FINANCE_TAB_HOMES;
      expect(OLD_ROUTES.includes(from) || tab, from).toBe(true);
    }
    expect(app).toContain('Object.entries(REDIRECTS).map');
  });

  it('lands every old route on a live screen, with its parameters', () => {
    expect(OLD_ROUTES).toHaveLength(60);
    for (const old of OLD_ROUTES) {
      const landed = land(example(old));
      if (old === ':section') {
        expect(landed, old).toBe('*'); // the retired placeholder: the in-game not-found
        continue;
      }
      expect(landed, old).not.toBeNull();
      expect(liveRoute((landed ?? '').split('?')[0]), old).not.toBeNull();
    }
    expect(land('products/vehicles/cars/9')).toBe('vehicles/cars/9');
    expect(land('products/pharma/programme/2')).toBe('health/pharma/programme/2');
    expect(land('products/markets/b2b_saas')).toBe('markets/b2b_saas');
    expect(land('products/9')).toBe('products/9'); // a product stays where it was
    expect(land('competitors/8')).toBe('competitors/8');
  });

  it("lands every Finance tab of the old shared route on its destination's path", () => {
    for (const [key, home] of Object.entries(FINANCE_TAB_HOMES)) {
      const landed = land(`finance/${key}`);
      expect(landed, key).toBe(home);
      expect(destinationOf(home), key).toBeDefined();
    }
    expect(land('finance/nonsense')).toBe('finance/statements');
  });

  it('keeps the query string (inbox links carry ?mine=, ?company=, ?good=)', () => {
    expect(homePath('products/mines?mine=3')).toBe('resources/mines?mine=3');
    expect(homePath('competitors/world-news?company=2&kind=deal')).toBe(
      'competitors/news?company=2&kind=deal',
    );
    expect(homePath('finance/captable?company=1')).toBe('capital/captable?company=1');
    expect(homePath('people/7')).toBe('people/7');
    expect(homePath('products/12')).toBe('products/12');
    const redirect = readFileSync(new URL('../components/Redirects.tsx', import.meta.url), 'utf8');
    expect(redirect).toContain('${search}${hash}');
  });

  it("keeps the side bar's test ids from before M66", () => {
    expect(legacyKey('chips/fabs')).toBe('products-fabs');
    expect(legacyKey('hardware')).toBe('products-hardware');
    expect(legacyKey('people')).toBe('people');
  });
});

describe('where a path belongs', () => {
  it('finds the destination of screens, tabs and detail pages', () => {
    expect(destinationOf('people/7')?.key).toBe('people');
    expect(destinationOf('products/12')?.key).toBe('products');
    expect(destinationOf('health/pharma/programme/3')?.key).toBe('health');
    expect(destinationOf('capital/captable')?.key).toBe('capital');
    expect(destinationOf('finance/statements')?.key).toBe('accounts');
    expect(destinationOf('competitors/news?company=3')?.key).toBe('competitors');
    expect(destinationOf('settings')).toBeUndefined();
  });

  it('heads a screen outside the map with its own crumb', () => {
    expect(crumbs('settings', new Map())).toEqual([{ label: 'Settings', path: null }]);
    expect(crumbs('board/meetings', new Map())).toEqual([
      { label: 'Board', path: 'board' },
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
    expect(groupJump('S', 'inbox', all)).toBe('resources/exploration');
    expect(groupJump('S', 'resources/mines', all)).toBe('chips/fabs'); // Resources -> Chips
    expect(groupJump('x', 'inbox', all)).toBeNull();
  });

  it('G + letter skips closed destinations and does nothing for a closed group', () => {
    const fresh = new Set<string>();
    expect(groupJump('S', 'inbox', fresh)).toBeNull();
    expect(groupJump('S', 'inbox', new Set(['fabs']))).toBe('chips/fabs');
    expect(sideGroups(fresh).some((g) => g.key === 'industries')).toBe(false);
  });

  it('[ and ] step through the open tabs of the destination on screen', () => {
    expect(tabStep('capital/captable', 1, all)).toBe('capital/fundraising');
    expect(tabStep('capital/captable', -1, all)).toBe('capital/stock'); // wraps
    expect(tabStep('finance', 1, all)).toBe('finance/divisions');
    expect(tabStep('finance/statements', 1, all)).toBe('finance/divisions');
    expect(tabStep('people', 1, new Set())).toBeNull(); // Family closed: one tab
    expect(tabStep('people', 1, new Set(['family']))).toBe('people/family');
    expect(tabStep('overview', 1, all)).toBeNull();
  });
});

describe('pathIsOpen (M66, review 11 #13)', () => {
  it('offers only always-shown screens until the unlocks arrive', () => {
    expect(pathIsOpen('people', null)).toBe(true);
    expect(pathIsOpen('people/12', null)).toBe(true);
    expect(pathIsOpen('power', null)).toBe(false);
    expect(pathIsOpen('power/plants/4', null)).toBe(false);
  });
  it('reads a detail page or a query against the screen it sits under', () => {
    const open = new Set(['fabs']);
    expect(pathIsOpen('chips/fabs', open)).toBe(true);
    expect(pathIsOpen('chips/fabs?fab=3', open)).toBe(true);
    expect(pathIsOpen('power/plants/4', open)).toBe(false);
    expect(pathIsOpen('power/plants/4', new Set(['power']))).toBe(true);
  });
});

describe('not found (M66, review 11 #14)', () => {
  it('serves an in-game not-found for any path no screen serves', () => {
    expect(gameRoutes.at(-1)).toBe('*');
    expect(app).toMatch(/<Route path="\*" element=\{<NotFound \/>\} \/>\s*<\/Route>/);
    expect(land('not-a-screen')).toBe('*');
    expect(land('a/b/c')).toBe('*');
  });
  it('guards every detail route whose parameter is an id', () => {
    const idRoutes = gameRoutes.filter((r) => /:[a-zA-Z]+Id\??(\/|$)/.test(r));
    expect(idRoutes.length).toBeGreaterThanOrEqual(9);
    for (const r of idRoutes) {
      const at = app.indexOf(`path="${r}"`);
      const element = app.slice(at, app.indexOf('/>\n', app.indexOf('</', at)));
      const param = /:([a-zA-Z]+Id)/.exec(r)?.[1];
      expect(element, r).toContain(`<NumericIds params={['${param}']}>`);
    }
  });
});

// M71r-B (review 12 item 28, R12-49): the redirects as App.tsx renders them. The tests above
// follow `homePath`, a copy of the redirect's logic, and accept any live route the result
// matches, so `products/power -> people/power` "landed" on a person called power. These render
// the real `Moved` element at each old path, under App.tsx's own route patterns, then render
// where it sends you and read which route React Router actually picked.
const probe = (pattern: string) => createElement('i', { 'data-route': pattern });

function Where() {
  const { pathname, search, hash } = useLocation();
  return createElement('b', { 'data-at': `${pathname}${search}${hash}` });
}

function renderAt(
  url: string,
  redirects: Readonly<Record<string, string>>,
  moved: ComponentType<{ to: string }>,
): string {
  const routes = [
    ...live.map((r) => createElement(Route, { key: `l:${r}`, path: r, element: probe(r) })),
    ...Object.entries(redirects).map(([from, to]) =>
      createElement(Route, { key: `r:${from}`, path: from, element: createElement(moved, { to }) }),
    ),
    createElement(Route, { key: '*', path: '*', element: probe('*') }),
  ];
  return renderToStaticMarkup(
    createElement(
      MemoryRouter,
      { initialEntries: [url] },
      createElement(Where),
      createElement(Routes, null, createElement(Route, { path: '/game/:saveId' }, ...routes)),
    ),
  );
}

/** Each redirect's problems: where it sent `?q=1#h` and which route rendered there. */
function redirectProblems(
  redirects: Readonly<Record<string, string>>,
  moved: ComponentType<{ to: string }> = Moved,
): string[] {
  const problems: string[] = [];
  for (const [from, to] of Object.entries(redirects)) {
    const old = `/game/s/${example(from)}?q=1#h`;
    const first = renderAt(old, redirects, moved);
    const sent = /data-navigate="([^"]*)"/.exec(first)?.[1]?.replace(/&amp;/g, '&');
    if (sent === undefined) {
      problems.push(`${from}: rendered no redirect`);
      continue;
    }
    const want = `/game/s/${example(to)}?q=1#h`;
    if (sent !== want) problems.push(`${from}: sent to ${sent}, not ${want}`);
    const second = renderAt(sent, redirects, moved);
    const route = /data-route="([^"]*)"/.exec(second)?.[1];
    if (route !== to) problems.push(`${from}: ${to} rendered route ${route ?? 'a redirect'}`);
  }
  return problems;
}

describe('M71r-B: every redirect renders its own target', () => {
  it('sends each old path, with its parameters, query and hash, to the screen it names', () => {
    expect(Object.keys(REDIRECTS).length).toBeGreaterThanOrEqual(40);
    expect(redirectProblems(REDIRECTS)).toEqual([]);
  });

  it('fails a redirect to the wrong screen, to no screen, or one that drops the tail', () => {
    // planted: people/power matches people/:personId, a live route, but not the screen named
    expect(redirectProblems({ 'products/power': 'people/power' })).toEqual([
      'products/power: people/power rendered route people/:personId',
    ]);
    expect(redirectProblems({ 'products/power': 'powr' })).toEqual([
      'products/power: powr rendered route *',
    ]);
    // a target that is itself an old path: a chain, not a screen
    expect(
      redirectProblems({ 'products/power': 'finance/board', 'finance/board': 'board' }),
    ).toEqual(['products/power: finance/board rendered route a redirect']);
    function Tailless({ to }: { to: string }) {
      return createElement('a', { 'data-navigate': `/game/s/${to}` });
    }
    expect(redirectProblems({ 'products/power': 'power' }, Tailless)).toEqual([
      'products/power: sent to /game/s/power, not /game/s/power?q=1#h',
    ]);
  });
});
