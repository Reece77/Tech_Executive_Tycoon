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
  s('org', 'Org'),
  s('org/offices', 'Offices', 'offices'),
  s('products', 'Products'),
  s('products/research', 'Research', 'research'),
  s('products/markets', 'Markets'),
  s('products/hardware', 'Hardware', 'hardware'),
  s('products/infrastructure', 'Infrastructure', 'infrastructure'),
  s('products/vehicles', 'Vehicles', 'vehicles'), // M38
  s('products/mobility', 'Mobility', 'mobility'), // M39
  s('products/robotics', 'Robotics', 'robotics'), // M39
  s('products/space', 'Space', 'space'), // M40
  s('products/telecom', 'Telecom', 'telecom'), // M53
  s('products/bank', 'Bank', 'finserv'), // M54
  s('products/payments', 'Payments', 'finserv'),
  s('products/insurance', 'Insurance', 'finserv'),
  s('products/studio', 'Studio', 'studio'), // M55
  s('products/streaming', 'Streaming', 'streaming'),
  s('products/games', 'Games', 'games'),
  s('products/social', 'Social', 'social'),
  s('products/medical', 'Medical', 'medical'), // M41
  s('products/pharma', 'Pharma', 'pharma'), // M42
  s('products/government', 'Government', 'government'), // M44
  s('products/exploration', 'Exploration', 'exploration'),
  s('products/mines', 'Mines', 'mines'),
  s('products/refineries', 'Refineries', 'refineries'),
  s('products/fabs', 'Fabs', 'fabs'),
  s('products/equipment', 'Equipment', 'equipment'), // M33
  s('products/power', 'Power', 'power'), // M32
  s('finance', 'Finance'),
  s('finance/statements', 'Statements'),
  s('finance/divisions', 'Divisions'),
  s('finance/currency', 'Currency', 'currency'), // M54
  s('finance/captable', 'Cap table'),
  s('finance/fundraising', 'Fundraising'),
  s('finance/debt', 'Debt'),
  s('finance/stock', 'Stock'),
  s('finance/board', 'Board'),
  s('finance/meetings', 'Meetings'), // M48
  s('finance/group', 'Group', 'group'),
  s('finance/deals', 'Deals'),
  s('finance/conglomerate', 'Conglomerate'), // M43
  s('competitors', 'Competitors'),
  s('competitors/intelligence', 'Rival intelligence'), // M62
  s('competitors/rankings', 'Rankings', 'rankings'),
  s('competitors/world-news', 'World news'), // M28
  s('competitors/platforms', 'Platforms', 'platforms'), // M31
  s('competitors/regulation', 'Regulation', 'regulation'), // M34
  s('competitors/world', 'World', 'world'),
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
  { key: 'recruitment', label: 'Recruitment', group: 'people', tabs: ['recruitment'] },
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
  { key: 'markets', label: 'Markets', group: 'products', tabs: ['products/markets'] },
  { key: 'hardware', label: 'Hardware', group: 'products', tabs: ['products/hardware'] },
  { key: 'cloud', label: 'Cloud', group: 'products', tabs: ['products/infrastructure'] },
  {
    key: 'vehicles',
    label: 'Vehicles and robots',
    group: 'industries',
    tabs: [['products/vehicles', 'Cars'], 'products/mobility', 'products/robotics'],
  },
  { key: 'space', label: 'Space', group: 'industries', tabs: ['products/space'] },
  { key: 'telecom', label: 'Telecom', group: 'industries', tabs: ['products/telecom'] },
  {
    key: 'finserv',
    label: 'Financial services',
    group: 'industries',
    tabs: ['products/bank', 'products/payments', 'products/insurance'],
  },
  {
    key: 'media',
    label: 'Media',
    group: 'industries',
    tabs: ['products/studio', 'products/streaming', 'products/games', 'products/social'],
  },
  {
    key: 'health',
    label: 'Health',
    group: 'industries',
    tabs: [['products/medical', 'Medical devices'], 'products/pharma'],
  },
  { key: 'government', label: 'Government', group: 'industries', tabs: ['products/government'] },
  {
    key: 'resources',
    label: 'Resources',
    group: 'chain',
    tabs: ['products/exploration', 'products/mines', 'products/refineries'],
  },
  { key: 'chips', label: 'Chips', group: 'chain', tabs: ['products/fabs', 'products/equipment'] },
  { key: 'power', label: 'Power', group: 'chain', tabs: ['products/power'] },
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
    tabs: ['finance/captable', 'finance/fundraising', 'finance/debt', 'finance/stock'],
  },
  {
    key: 'board',
    label: 'Board',
    group: 'finance',
    tabs: ['finance/board', 'finance/meetings'],
  },
  {
    key: 'group',
    label: 'Group',
    group: 'finance',
    tabs: ['finance/group', 'finance/deals', 'finance/conglomerate'],
  },
  {
    key: 'competitors',
    label: 'Competitors',
    group: 'world',
    tabs: [
      ['competitors', 'Rivals'],
      ['competitors/intelligence', 'Intelligence'], // M62
      'competitors/rankings',
      ['competitors/world-news', 'News'],
    ],
  },
  { key: 'platforms', label: 'Platforms', group: 'world', tabs: ['competitors/platforms'] },
  { key: 'regulation', label: 'Regulation', group: 'world', tabs: ['competitors/regulation'] },
  { key: 'geopolitics', label: 'Geopolitics', group: 'world', tabs: ['competitors/world'] },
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
 * Every game route of App.tsx and its home on the map (docs/ui/navigation.md, Reece 2026-12-02):
 * the path it moves to when M66 moves its screen, with a redirect from the old one. Routes that
 * keep their path map to themselves. Data only until M66: M64 changes no route.
 */
export const ROUTE_HOMES: Readonly<Record<string, string>> = {
  'inbox/:itemId?': 'inbox/:itemId?',
  'events/:eventId': 'events/:eventId',
  overview: 'overview',
  press: 'press',
  automation: 'automation',
  history: 'history',
  'history/:tab': 'history/:tab',
  settings: 'settings',
  saves: 'saves',
  'guide/:guideKey?': 'guide/:guideKey?',
  ':section': 'inbox',
  people: 'people',
  'people/family': 'people/family',
  'people/:personId': 'people/:personId',
  recruitment: 'recruitment',
  org: 'org',
  'org/offices': 'org/offices',
  products: 'products',
  'products/research': 'products/research',
  'products/:productId': 'products/:productId',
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
  finance: 'finance',
  'finance/:tab': 'finance/:tab', // statements, divisions stay; the rest per FINANCE_TAB_HOMES
  'finance/currency': 'finance/currency',
  competitors: 'competitors',
  'competitors/:rivalId': 'competitors/:rivalId',
  'competitors/intelligence': 'competitors/intelligence', // M62
  'competitors/rankings': 'competitors/rankings',
  'competitors/world-news': 'competitors/news',
  'competitors/platforms': 'platforms',
  'competitors/regulation': 'regulation',
  'competitors/world': 'world',
};

/** Finance's tabs, which share the route `finance/:tab`, and their homes on the map. */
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
