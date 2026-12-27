// Inbox badges and filters. The API sends the template key as `kind`; this maps it to the
// wireframe's text labels (no icons) and to the People/Hiring/Products filters.

export type KindLabel =
  | 'Hire'
  | 'Search'
  | 'Scout'
  | 'Notice'
  | 'Declined'
  | 'Delegate'
  | 'Product'
  | 'Finance'
  | 'News'
  | 'Event'
  | 'Critical'
  | 'Holiday'
  | 'Press';
export type InboxFilter =
  'all' | 'unread' | 'people' | 'hiring' | 'products' | 'finance' | 'archived';
type Group = 'people' | 'hiring' | 'company' | 'products' | 'finance';

const KINDS: Record<string, { label: KindLabel; group: Group }> = {
  candidates_arrived: { label: 'Search', group: 'hiring' },
  offer_accepted: { label: 'Hire', group: 'hiring' },
  offer_declined: { label: 'Declined', group: 'hiring' },
  tag_revealed: { label: 'Scout', group: 'people' },
  resigned: { label: 'Notice', group: 'people' },
  retired: { label: 'Notice', group: 'people' },
  employee_left: { label: 'Notice', group: 'people' },
  fired: { label: 'Notice', group: 'people' },
  culture_carrier_left: { label: 'Notice', group: 'people' },
  out_of_cash: { label: 'Notice', group: 'company' },
  // M2a/M2b: hiring plans and the org
  plan_activity: { label: 'Delegate', group: 'hiring' },
  plan_filled: { label: 'Delegate', group: 'hiring' },
  plan_paused: { label: 'Delegate', group: 'hiring' },
  unit_leader_left: { label: 'Notice', group: 'people' },
  // M3: products
  product_launched: { label: 'Product', group: 'products' },
  first_customer: { label: 'Product', group: 'products' },
  arr_milestone: { label: 'Product', group: 'products' },
  sales_capacity_limited: { label: 'Product', group: 'products' },
  product_rotting: { label: 'Product', group: 'products' },
  product_understaffed: { label: 'Product', group: 'products' }, // M10b (23.4)
  // M4: finance (SAFE answers, term sheets, closings, the board, insolvency and bridges)
  safe_filled: { label: 'Finance', group: 'finance' },
  safe_declined: { label: 'Finance', group: 'finance' },
  term_sheets_arrived: { label: 'Finance', group: 'finance' },
  no_term_sheets: { label: 'Finance', group: 'finance' },
  round_lapsed: { label: 'Finance', group: 'finance' },
  round_closed: { label: 'Finance', group: 'finance' },
  board_meeting: { label: 'Finance', group: 'finance' },
  board_warning: { label: 'Finance', group: 'finance' },
  board_year_set: { label: 'Finance', group: 'finance' },
  board_line_near: { label: 'Finance', group: 'finance' },
  board_request_made: { label: 'Finance', group: 'finance' },
  board_request_accepted: { label: 'Finance', group: 'finance' },
  board_request_softened: { label: 'Finance', group: 'finance' },
  board_request_stands: { label: 'Finance', group: 'finance' },
  board_request_dropped: { label: 'Finance', group: 'finance' },
  board_request_refused: { label: 'Finance', group: 'finance' },
  board_request_kept: { label: 'Finance', group: 'finance' },
  board_request_missed: { label: 'Finance', group: 'finance' },
  board_request_lapsed: { label: 'Finance', group: 'finance' },
  board_ask_yes: { label: 'Finance', group: 'finance' },
  board_ask_no: { label: 'Finance', group: 'finance' },
  founder_removed: { label: 'Finance', group: 'finance' },
  board_seat_empty: { label: 'Finance', group: 'finance' },
  // M5: rivals
  market_news: { label: 'News', group: 'company' },
  rival_approach: { label: 'News', group: 'people' },
  poach_accepted: { label: 'Notice', group: 'people' },
  release_fee_met: { label: 'Contract', group: 'people' },
  release_fee_refused: { label: 'Contract', group: 'people' },
  loyalty_bonus_paid: { label: 'Contract', group: 'people' },
  noncompete_starts: { label: 'Contract', group: 'people' },
  poach_declined: { label: 'News', group: 'people' },
  rival_failed: { label: 'News', group: 'company' },
  nominee_left: { label: 'Finance', group: 'finance' },
  insolvent: { label: 'Finance', group: 'finance' },
  bridge_offered: { label: 'Finance', group: 'finance' },
  bridge_lapsed: { label: 'Finance', group: 'finance' },
  bridge_funded: { label: 'Finance', group: 'finance' },
  bankrupt: { label: 'Finance', group: 'finance' },
  stage_from_funding: { label: 'Finance', group: 'finance' },
  // M6: events (the card opens in the message panel)
  event: { label: 'Event', group: 'company' },
  critical_event: { label: 'Critical', group: 'company' },
  // M7b: "While you were away"
  holiday_summary: { label: 'Holiday', group: 'company' },
  // M10b: the month's event choices and their modifiers (23.2)
  choices_month: { label: 'Event', group: 'company' },
  retained: { label: 'Notice', group: 'people' }, // a counter-offer kept them (23.3)
  // M10c: executives with authority (24)
  exec_report: { label: 'Delegate', group: 'company' },
  exec_decisions: { label: 'Delegate', group: 'company' },
  exec_proposal: { label: 'Delegate', group: 'company' },
  // M13b: executives' pitches (27.1)
  exec_pitch: { label: 'Delegate', group: 'company' },
  pitch_went_ahead: { label: 'Delegate', group: 'company' },
  // M13b (27.3): an era's arrival (critical) and its report at the window's end
  era_arrived: { label: 'Critical', group: 'company' },
  era_report: { label: 'Product', group: 'company' },
  deal_update: { label: 'Finance', group: 'finance' }, // M14 (28): offers, reviews, closings
  rival_acquired: { label: 'News', group: 'company' }, // M14 (28.6)
  rankings_published: { label: 'News', group: 'company' }, // M15b (30.4)
  rival_story: { label: 'Press', group: 'company' }, // M15b addendum 12
  founded_again: { label: 'Finance', group: 'finance' }, // M15b addendum 10
  exit_sale: { label: 'Finance', group: 'finance' }, // M14 (28.6)
  // M13: the IPO, the public company and the CEO (25)
  banks_hired: { label: 'Finance', group: 'finance' },
  ipo_listed: { label: 'Finance', group: 'finance' },
  ipo_pulled: { label: 'Finance', group: 'finance' },
  earnings_report: { label: 'Finance', group: 'finance' },
  guidance_set: { label: 'Finance', group: 'finance' },
  dividend_declared: { label: 'Finance', group: 'finance' },
  dividend_paid: { label: 'Finance', group: 'finance' },
  buyback_done: { label: 'Finance', group: 'finance' },
  secondary_done: { label: 'Finance', group: 'finance' },
  ceo_appointed: { label: 'Delegate', group: 'company' },
  ceo_left: { label: 'Delegate', group: 'company' },
  ceo_replaced: { label: 'Delegate', group: 'company' },
  ceo_decisions: { label: 'Delegate', group: 'company' },
  // M14b: public promises, rival CEOs' statements and Replace (29.2, 29.4, 29.5)
  promise_made: { label: 'Press', group: 'company' },
  promise_kept: { label: 'Press', group: 'company' },
  promise_broken: { label: 'Press', group: 'company' },
  rival_statement: { label: 'Press', group: 'company' },
  replace_started: { label: 'Delegate', group: 'hiring' },
  unlock: { label: 'News', group: 'company' }, // M29 (42.1): a screen opened
};

/** The Finance tab a finance message opens (M4b). */
const FINANCE_TAB: Record<string, string> = {
  board_meeting: 'board',
  board_warning: 'board',
  board_year_set: 'board',
  board_line_near: 'board',
  board_request_made: 'board',
  board_request_accepted: 'board',
  board_request_softened: 'board',
  board_request_stands: 'board',
  board_request_dropped: 'board',
  board_request_refused: 'board',
  board_request_kept: 'board',
  board_request_missed: 'board',
  board_request_lapsed: 'board',
  board_ask_yes: 'board',
  board_ask_no: 'board',
  founder_removed: 'board',
  board_seat_empty: 'board',
  nominee_left: 'board',
  round_closed: 'captable',
  stage_from_funding: 'captable',
  bankrupt: 'statements',
  ipo_listed: 'stock', // M13
  earnings_report: 'stock',
  guidance_set: 'stock',
  dividend_declared: 'stock',
  dividend_paid: 'stock',
  buyback_done: 'stock',
  secondary_done: 'stock',
};

export function financeTab(kind: string): string {
  return FINANCE_TAB[kind] ?? 'fundraising';
}

/** The message kinds a filter keeps, for the API (across every page); null keeps all. */
export function kindsFor(filter: InboxFilter): string[] | null {
  if (filter === 'all' || filter === 'unread' || filter === 'archived') return null;
  return Object.keys(KINDS).filter((kind) => KINDS[kind].group === filter);
}

/** "51–100 of 342" for one inbox page. */
export function pageRange(offset: number, shown: number, total: number): string {
  if (total === 0) return '0 of 0';
  return `${offset + 1}–${offset + shown} of ${total}`;
}

export function kindLabel(kind: string): KindLabel {
  return KINDS[kind]?.label ?? 'Notice'; // a template added without a label here
}

export function matchesFilter(
  item: { kind: string; read: boolean; archived?: boolean },
  filter: InboxFilter,
): boolean {
  if (filter === 'archived') return Boolean(item.archived);
  if (item.archived) return false; // archived items show only under Archived (M4c)
  switch (filter) {
    case 'all':
      return true;
    case 'unread':
      return !item.read;
    default:
      return KINDS[item.kind]?.group === filter;
  }
}

/** First sentence of a body, for the one-line preview. */
export function preview(body: string): string {
  const end = body.search(/[.!?](\s|$)/);
  return end === -1 ? body : body.slice(0, end + 1);
}

// --- Tabs and filters (M29, 42.4) -------------------------------------------------------------

export type InboxTab = 'needs_you' | 'digest' | 'news' | 'all';

export const TABS: readonly { key: InboxTab; label: string }[] = [
  { key: 'needs_you', label: 'Needs you' },
  { key: 'digest', label: 'Digest' }, // kind `digest` (40.4), once M27a writes them
  { key: 'news', label: 'News' },
  { key: 'all', label: 'Everything' },
];

/** The kinds a tab keeps (null: all; Needs you is decided by the API). */
export function tabKinds(tab: InboxTab): string[] | null {
  if (tab === 'digest') return ['digest'];
  if (tab === 'news') {
    return Object.keys(KINDS).filter((k) => ['News', 'Press'].includes(KINDS[k].label));
  }
  return null;
}

/** The kind filter's choices: each badge label and the templates it covers. */
export function kindChoices(): { label: KindLabel; kinds: string[] }[] {
  const by = new Map<KindLabel, string[]>();
  for (const [kind, { label }] of Object.entries(KINDS)) {
    by.set(label, [...(by.get(label) ?? []), kind]);
  }
  return [...by.entries()]
    .map(([label, kinds]) => ({ label, kinds }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** Both lists' kinds (null means no limit); [] when they share none. */
export function intersectKinds(...lists: (string[] | null)[]): string[] | null {
  return lists.reduce<string[] | null>((acc, list) => {
    if (list === null) return acc;
    if (acc === null) return [...list];
    return acc.filter((k) => list.includes(k));
  }, null);
}

/** M71 (P25): the Events header states the rule Continue applies. `blocking` are the open
 * events Continue waits for (critical, and major unless Interruptions is critical only). */
export function eventsHeaderText(toAnswer: number, blocking: number): string {
  if (toAnswer === 0) return 'No events to answer this month.';
  const head = `${toAnswer} event${toAnswer === 1 ? '' : 's'} to answer.`;
  const rest = toAnswer - blocking;
  if (blocking === 0) return `${head} Each takes its first choice at Continue.`;
  const must = `${blocking === toAnswer ? (toAnswer === 1 ? 'It' : 'All') : blocking} must be answered before Continue`;
  return rest > 0
    ? `${head} ${must}; the others take their first choice at it.`
    : `${head} ${must}.`;
}
