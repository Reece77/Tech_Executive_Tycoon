// Navigation (M29, formulas.md 42.4; M64, docs/ui/navigation.md): the side bar's 30
// destinations in 7 groups, the command palette's screens, breadcrumbs, group keys and the
// route-home table. Which screens are open comes from the API (`/unlocks`); this file only lays
// them out. Keys 1-9 and 0 still jump to NAV_ITEMS in order.
export interface NavItem {
  path: string;
  label: string;
  arrivesIn: string | null; // null = live now
}

export const NAV_ITEMS: readonly NavItem[] = [
  { path: 'inbox', label: 'Inbox', arrivesIn: null },
  { path: 'overview', label: 'Overview', arrivesIn: null },
  { path: 'people', label: 'People', arrivesIn: null },
  { path: 'recruitment', label: 'Recruitment', arrivesIn: null },
  { path: 'org', label: 'Org', arrivesIn: null },
  { path: 'products', label: 'Products', arrivesIn: null },
  { path: 'finance', label: 'Finance', arrivesIn: null },
  { path: 'competitors', label: 'Competitors', arrivesIn: null },
  { path: 'history', label: 'History', arrivesIn: null },
  { path: 'saves', label: 'Saves', arrivesIn: null }, // M7b, key 0 (M64: in the top bar)
];

// M64: the map's seven groups; `letter` follows G for the group's keyboard jump.
export type NavGroup =
  'desk' | 'people' | 'products' | 'industries' | 'chain' | 'finance' | 'world';

export const GROUPS: readonly { key: NavGroup; label: string; letter: string }[] = [
  { key: 'desk', label: 'Desk', letter: 'D' },
  { key: 'people', label: 'People', letter: 'P' },
  { key: 'products', label: 'Products', letter: 'R' },
  { key: 'industries', label: 'Industries', letter: 'I' },
  { key: 'chain', label: 'Supply chain', letter: 'S' },
  { key: 'finance', label: 'Finance', letter: 'F' },
  { key: 'world', label: 'World', letter: 'W' },
];

/** Every screen the palette and breadcrumbs know, with its unlock. */
export interface Screen {
  path: string; // under /game/<save>/
  label: string;
  unlock: string | null; // the /unlocks systems key; null = always shown
}

const s = (path: string, label: string, unlock: string | null = null): Screen => ({
  path,
  label,
  unlock,
});

export const SCREENS: readonly Screen[] = [
  s('inbox', 'Inbox'),
  s('overview', 'Overview'),
  s('press', 'Press room'), // M49
  s('automation', 'Automation', 'automation'), // M27a
  s('history', 'History'),
  s('history/timeline', 'Timeline'),
  s('history/charts', 'Charts'),
  s('history/storylines', 'Storylines'),
  s('history/fame', 'Hall of fame'),
  s('saves', 'Saves'),
  s('settings', 'Settings'),
  s('people', 'People'),
  s('people/family', 'Family', 'family'), // M36
  s('recruitment', 'Recruitment'),
  s('recruitment/scouting', 'Scouting', 'scouting'), // M70
  s('recruitment/shortlist', 'Shortlist', 'shortlist'),
  s('recruitment/universities', 'Universities', 'universities'),
  s('recruitment/training', 'Training', 'training'),
  s('org', 'Org'),
  s('org/offices', 'Offices', 'offices'),
  s('products', 'Products'),
  s('products/research', 'Research', 'research'),
  // M66: the map's new paths (docs/ui/navigation.md); the old ones redirect (REDIRECTS below)
  s('markets', 'Markets'),
  s('markets/commodities', 'Commodities'),
  s('hardware', 'Hardware', 'hardware'),
  s('cloud', 'Infrastructure', 'infrastructure'),
  s('vehicles/cars', 'Vehicles', 'vehicles'), // M38
  s('vehicles/mobility', 'Mobility', 'mobility'), // M39
  s('vehicles/robotics', 'Robotics', 'robotics'), // M39
  s('space', 'Space', 'space'), // M40
  s('telecom', 'Telecom', 'telecom'), // M53
  s('finserv/bank', 'Bank', 'finserv'), // M54
  s('finserv/payments', 'Payments', 'finserv'),
  s('finserv/insurance', 'Insurance', 'finserv'),
  s('media/studio', 'Studio', 'studio'), // M55
  s('media/streaming', 'Streaming', 'streaming'),
  s('media/games', 'Games', 'games'),
  s('media/social', 'Social', 'social'),
  s('health/medical', 'Medical', 'medical'), // M41
  s('health/pharma', 'Pharma', 'pharma'), // M42
  s('government', 'Government', 'government'), // M44
  s('resources/exploration', 'Exploration', 'exploration'),
  s('resources/mines', 'Mines', 'mines'),
  s('resources/refineries', 'Refineries', 'refineries'),
  s('chips/fabs', 'Fabs', 'fabs'),
  s('chips/equipment', 'Equipment', 'equipment'), // M33
  s('power', 'Power', 'power'), // M32
  s('finance', 'Finance'),
  s('finance/statements', 'Statements'),
  s('finance/divisions', 'Divisions'),
  s('finance/currency', 'Currency'), // M54; M71 (playtest 7 bug 16): always shown, and found
  s('capital/captable', 'Cap table'),
  s('capital/fundraising', 'Fundraising'),
  s('capital/debt', 'Debt'),
  s('capital/stock', 'Stock'),
  s('board', 'Board'),
  s('board/meetings', 'Meetings'), // M48
  s('group', 'Group', 'group'),
  s('group/deals', 'Deals'),
  s('group/conglomerate', 'Conglomerate'), // M43
  s('competitors', 'Competitors'),
  s('competitors/intelligence', 'Rival intelligence'), // M62
  s('competitors/rankings', 'Rankings', 'rankings'),
  s('competitors/news', 'World news'), // M28
  s('platforms', 'Platforms', 'platforms'), // M31
  s('regulation', 'Regulation', 'regulation'), // M34
  s('world', 'World', 'world'),
];

/** A side-bar destination (M64): its tabs are screens' paths; a tab may relabel its screen. */
export interface Destination {
  key: string;
  label: string;
  group: NavGroup;
  tabs: readonly (string | readonly [string, string])[]; // path, or [path, tab label]
}

export const DESTINATIONS: readonly Destination[] = [
  { key: 'inbox', label: 'Inbox', group: 'desk', tabs: ['inbox'] },
  { key: 'overview', label: 'Overview', group: 'desk', tabs: ['overview'] },
  { key: 'press', label: 'Press room', group: 'desk', tabs: ['press'] },
  { key: 'automation', label: 'Automation', group: 'desk', tabs: ['automation'] },
  {
    key: 'history',
    label: 'History',
    group: 'desk',
    tabs: [['history', 'Timeline'], 'history/charts', 'history/storylines', 'history/fame'],
  },
  {
    key: 'people',
    label: 'People',
    group: 'people',
    tabs: [['people', 'Roster'], 'people/family'],
  },
  {
    key: 'recruitment',
    label: 'Recruitment',
    group: 'people',
    tabs: [
      ['recruitment', 'Hiring'],
      'recruitment/scouting', // M70: the Talent screens
      'recruitment/shortlist',
      'recruitment/universities',
      'recruitment/training',
    ],
  },
  {
    key: 'org',
    label: 'Organisation',
    group: 'people',
    tabs: [['org', 'Chart'], 'org/offices'],
  },
  {
    key: 'products',
    label: 'Products',
    group: 'products',
    tabs: [['products', 'Portfolio'], 'products/research'],
  },
  {
    key: 'markets',
    label: 'Markets',
    group: 'products',
    tabs: [['markets', 'Categories'], 'markets/commodities'],
  },
  {
    key: 'hardware',
    label: 'Hardware',
    group: 'products',
    tabs: [['hardware', 'Plants and chips']],
  },
  { key: 'cloud', label: 'Cloud', group: 'products', tabs: ['cloud'] },
  {
    key: 'vehicles',
    label: 'Vehicles and robots',
    group: 'industries',
    tabs: [['vehicles/cars', 'Cars'], 'vehicles/mobility', 'vehicles/robotics'],
  },
  { key: 'space', label: 'Space', group: 'industries', tabs: ['space'] },
  { key: 'telecom', label: 'Telecom', group: 'industries', tabs: ['telecom'] },
  {
    key: 'finserv',
    label: 'Financial services',
    group: 'industries',
    tabs: ['finserv/bank', 'finserv/payments', 'finserv/insurance'],
  },
  {
    key: 'media',
    label: 'Media',
    group: 'industries',
    tabs: ['media/studio', 'media/streaming', 'media/games', 'media/social'],
  },
  {
    key: 'health',
    label: 'Health',
    group: 'industries',
    tabs: [['health/medical', 'Medical devices'], 'health/pharma'],
  },
  { key: 'government', label: 'Government', group: 'industries', tabs: ['government'] },
  {
    key: 'resources',
    label: 'Resources',
    group: 'chain',
    tabs: ['resources/exploration', 'resources/mines', 'resources/refineries'],
  },
  { key: 'chips', label: 'Chips', group: 'chain', tabs: ['chips/fabs', 'chips/equipment'] },
  { key: 'power', label: 'Power', group: 'chain', tabs: ['power'] },
  {
    key: 'accounts',
    label: 'Accounts',
    group: 'finance',
    tabs: [['finance', 'Statements'], 'finance/divisions', 'finance/currency'],
  },
  {
    key: 'capital',
    label: 'Capital',
    group: 'finance',
    tabs: ['capital/captable', 'capital/fundraising', 'capital/debt', 'capital/stock'],
  },
  {
    key: 'board',
    label: 'Board',
    group: 'finance',
    tabs: ['board', 'board/meetings'],
  },
  {
    key: 'group',
    label: 'Group',
    group: 'finance',
    tabs: ['group', 'group/deals', 'group/conglomerate'],
  },
  {
    key: 'competitors',
    label: 'Competitors',
    group: 'world',
    tabs: [
      ['competitors', 'Rivals'],
      ['competitors/intelligence', 'Intelligence'], // M62
      'competitors/rankings',
      ['competitors/news', 'News'],
    ],
  },
  { key: 'platforms', label: 'Platforms', group: 'world', tabs: ['platforms'] },
  { key: 'regulation', label: 'Regulation', group: 'world', tabs: ['regulation'] },
  { key: 'geopolitics', label: 'Geopolitics', group: 'world', tabs: ['world'] },
];

/** A destination tab: its screen's path and the label it shows under the destination. */
export interface Tab {
  path: string;
  label: string;
}

function screenAt(path: string): Screen {
  const screen = SCREENS.find((x) => x.path === path);
  if (!screen) throw new Error(`nav: no screen at ${path}`);
  return screen;
}

/** M66 (review 11 #13): whether a path (a screen, a detail page under one, with or without a
 * query) is open. `null` (the unlocks not loaded yet) counts only always-shown screens as open,
 * so the palette never offers a locked screen while its query is pending. */
export function pathIsOpen(path: string, unlocked: ReadonlySet<string> | null): boolean {
  const bare = path.split(/[?#]/)[0] ?? '';
  const screen = SCREENS.filter((x) => bare === x.path || bare.startsWith(`${x.path}/`)).sort(
    (x, y) => y.path.length - x.path.length,
  )[0];
  if (!screen) return unlocked !== null;
  return screen.unlock === null || (unlocked !== null && unlocked.has(screen.unlock));
}

/** A destination's tabs, every one (open or not). */
export function tabsOf(d: Destination): Tab[] {
  return d.tabs.map((t) =>
    typeof t === 'string' ? { path: t, label: screenAt(t).label } : { path: t[0], label: t[1] },
  );
}

/** Whether a screen is open: always-shown ones, and those the API says are unlocked. */
export function isOpen(screen: Screen, unlocked: ReadonlySet<string> | null): boolean {
  return screen.unlock === null || unlocked === null || unlocked.has(screen.unlock);
}

/** A destination's open tabs; a destination with none is closed. */
export function openTabs(d: Destination, unlocked: ReadonlySet<string> | null): Tab[] {
  return tabsOf(d).filter((t) => isOpen(screenAt(t.path), unlocked));
}

export interface SideDestination extends Destination {
  path: string; // the first open tab: where the side-bar link goes
  open: Tab[];
}

/** The side bar's groups with their open destinations; an empty group is left out. */
export function sideGroups(unlocked: ReadonlySet<string> | null) {
  return GROUPS.map((g) => ({
    ...g,
    destinations: DESTINATIONS.filter((d) => d.group === g.key)
      .map((d): SideDestination | null => {
        const open = openTabs(d, unlocked);
        return open.length ? { ...d, path: open[0].path, open } : null;
      })
      .filter((d): d is SideDestination => d !== null),
  })).filter((g) => g.destinations.length > 0);
}

/** The hotkey (1-9, 0) of a screen, if it has one. */
export function hotkeyOf(path: string): string | null {
  const index = NAV_ITEMS.findIndex((n) => n.path === path);
  return index < 0 ? null : String((index + 1) % 10);
}

/** The screen a path shows: the longest catalogue path it starts with. */
export function screenOf(path: string): Screen | undefined {
  const clean = path.split('?')[0].replace(/\/+$/, '');
  return [...SCREENS]
    .filter((x) => clean === x.path || clean.startsWith(`${x.path}/`))
    .sort((a, b) => b.path.length - a.path.length)[0];
}

// Screens shown inside another one's tabs today (Finance's and History's own tab bars): the
// destination tab they belong to, until M66 gives each its own place.
const TAB_OF: Readonly<Record<string, string>> = {
  'finance/statements': 'finance',
  'history/timeline': 'history',
};

/** The destination a path belongs to (its screen's), if any. */
export function destinationOf(path: string): Destination | undefined {
  const screen = screenOf(path);
  if (!screen) return undefined;
  const at = TAB_OF[screen.path] ?? screen.path;
  return DESTINATIONS.find((d) => tabsOf(d).some((t) => t.path === at));
}

/** A group's destinations in order, open ones only (for G + letter). */
export function groupPaths(letter: string, unlocked: ReadonlySet<string> | null): string[] {
  const group = GROUPS.find((g) => g.letter === letter.toUpperCase());
  if (!group) return [];
  return (
    sideGroups(unlocked)
      .find((g) => g.key === group.key)
      ?.destinations.map((d) => d.path) ?? []
  );
}

/** Where G + letter goes from `here`: the group's first open destination, or the next one
 * after the destination `here` is in when it is already in that group (wrapping round). */
export function groupJump(
  letter: string,
  here: string,
  unlocked: ReadonlySet<string> | null,
): string | null {
  const paths = groupPaths(letter, unlocked);
  if (paths.length === 0) return null;
  const current = destinationOf(here);
  const at = current ? paths.findIndex((p) => destinationOf(p)?.key === current.key) : -1;
  return paths[(at + 1) % paths.length];
}

/** The tab `by` steps from `here` within its destination's open tabs (`[` and `]`), wrapping. */
export function tabStep(
  here: string,
  by: -1 | 1,
  unlocked: ReadonlySet<string> | null,
): string | null {
  const d = destinationOf(here);
  if (!d) return null;
  const open = openTabs(d, unlocked);
  if (open.length < 2) return null;
  const screen = screenOf(here);
  const at = open.findIndex((t) => t.path === (TAB_OF[screen?.path ?? ''] ?? screen?.path));
  return open[(Math.max(at, 0) + by + open.length) % open.length].path;
}

export interface Crumb {
  label: string;
  path: string | null; // null: the page itself
}

/** Breadcrumbs for a path under /game/<save>/: its destination, its tab when that is not the
 * destination's first, then a named item (a person, product or rival) when the path goes deeper.
 * A screen outside the map (Settings, Saves, a guide) heads its own crumbs. */
export function crumbs(path: string, names: ReadonlyMap<string, string>): Crumb[] {
  const clean = path.split('?')[0].replace(/\/+$/, '');
  const screen = screenOf(clean);
  if (!screen) return [];
  const out: Crumb[] = [];
  const d = destinationOf(clean);
  const at = TAB_OF[screen.path] ?? screen.path;
  if (d) {
    const tabs = tabsOf(d);
    out.push({ label: d.label, path: tabs[0].path });
    const tab = tabs.find((t) => t.path === at);
    if (tab && tab.path !== tabs[0].path) out.push({ label: tab.label, path: screen.path });
  } else {
    out.push({ label: screen.label, path: screen.path });
  }
  if (clean !== screen.path) {
    const name = names.get(clean);
    if (name) out.push({ label: name, path: clean });
  }
  out[out.length - 1] = { ...out[out.length - 1], path: null };
  return out;
}

/** Where the top bar's "Answer ... first" link goes (Reece's playtest 3): the first event
 * that needs answering, else the Org screen for proposals and pitches, else the inbox. */
export function answerHref(saveId: string, blockingEventIds: readonly number[], proposals: number) {
  if (blockingEventIds.length > 0) return `/game/${saveId}/events/${blockingEventIds[0]}`;
  return proposals > 0 ? `/game/${saveId}/org` : `/game/${saveId}/inbox`;
}

/**
 * M66 (docs/ui/navigation.md, Reece 2026-12-02): every old route that moved, and where it goes.
 * App.tsx turns each into a live redirect that keeps the parameters, the query string and the
 * hash, so inbox links (`event_links.py` writes old paths into saves), bookmarks and flows still
 * land. `src/lib/nav.test.ts` proves each target is a live route.
 */
export const REDIRECTS: Readonly<Record<string, string>> = {
  'products/markets': 'markets',
  'products/markets/:category': 'markets/:category',
  'products/hardware': 'hardware',
  'products/infrastructure': 'cloud',
  'products/vehicles': 'vehicles/cars',
  'products/vehicles/cars/:productId': 'vehicles/cars/:productId',
  'products/mobility': 'vehicles/mobility',
  'products/robotics': 'vehicles/robotics',
  'products/space': 'space',
  'products/telecom': 'telecom',
  'products/bank': 'finserv/bank',
  'products/payments': 'finserv/payments',
  'products/insurance': 'finserv/insurance',
  'products/studio': 'media/studio',
  'products/streaming': 'media/streaming',
  'products/games': 'media/games',
  'products/social': 'media/social',
  'products/medical': 'health/medical',
  'products/pharma': 'health/pharma',
  'products/pharma/programme/:programmeId': 'health/pharma/programme/:programmeId',
  'products/pharma/plant/:plantId': 'health/pharma/plant/:plantId',
  'products/government': 'government',
  'products/exploration': 'resources/exploration',
  'products/mines': 'resources/mines',
  'products/refineries': 'resources/refineries',
  'products/fabs': 'chips/fabs',
  'products/equipment': 'chips/equipment',
  'products/power': 'power',
  'products/power/plants/:facilityId': 'power/plants/:facilityId',
  'finance/captable': 'capital/captable',
  'finance/fundraising': 'capital/fundraising',
  'finance/debt': 'capital/debt',
  'finance/stock': 'capital/stock',
  'finance/board': 'board',
  'finance/meetings': 'board/meetings',
  'finance/group': 'group',
  'finance/deals': 'group/deals',
  'finance/conglomerate': 'group/conglomerate',
  'competitors/world-news': 'competitors/news',
  'competitors/platforms': 'platforms',
  'competitors/regulation': 'regulation',
  'competitors/world': 'world',
};

/** M71 (playtest 7 card 2): words players type for a screen that never had that path. */
export const ALIASES: Readonly<Record<string, string>> = {
  rivals: 'competitors',
  'rivals/:rivalId': 'competitors/:rivalId',
};

/** Finance's old tab keys (`finance/:tab`) and their homes: kept for links that name a tab. */
export const FINANCE_TAB_HOMES: Readonly<Record<string, string>> = {
  statements: 'finance/statements',
  divisions: 'finance/divisions',
  captable: 'capital/captable',
  fundraising: 'capital/fundraising',
  debt: 'capital/debt',
  stock: 'capital/stock',
  board: 'board',
  meetings: 'board/meetings',
  deals: 'group/deals',
  group: 'group',
  conglomerate: 'group/conglomerate',
};

function patternParts(pattern: string): string[] {
  return pattern.split('/').filter(Boolean);
}

/** A route pattern's target with the parameters of `params` filled in. */
export function fillPattern(pattern: string, params: Readonly<Record<string, string>>): string {
  return patternParts(pattern)
    .map((part) => (part.startsWith(':') ? (params[part.slice(1).replace(/\?$/, '')] ?? '') : part))
    .filter(Boolean)
    .join('/');
}

/** The new path of a concrete game path (no leading slash), with its query string kept: an old
 * path that moved, rewritten; any other path unchanged. Used where the API still sends old paths
 * (the palette, search, inbox links) so the front end links straight to the map's path. */
export function homePath(path: string): string {
  const [bare, ...rest] = path.split('?');
  const query = rest.length ? `?${rest.join('?')}` : '';
  const parts = patternParts(bare);
  let best: { to: string; params: Record<string, string>; score: number } | null = null;
  for (const [from, to] of Object.entries(REDIRECTS)) {
    const pat = patternParts(from);
    if (pat.length !== parts.length) continue;
    const params: Record<string, string> = {};
    let score = 0;
    const ok = pat.every((p, i) => {
      if (p.startsWith(':')) {
        params[p.slice(1)] = parts[i];
        return true;
      }
      score += 1;
      return p === parts[i];
    });
    if (ok && (!best || score > best.score)) best = { to, params, score };
  }
  if (!best) return path;
  return `${fillPattern(best.to, best.params)}${query}`;
}

/** The test id key of a side-bar link: the path the link had before M66 (flows still find
 * `nav-products-fabs`), else its own path. */
export function legacyKey(path: string): string {
  const old = Object.entries(REDIRECTS).find(([, to]) => to === path)?.[0];
  return (old ?? path).replace(/\//g, '-');
}
