# The interface's shared pieces (M64)

The pieces every screen uses from M64 on. M64 built them and moved three pilot screens (People, Products, Competitors); M66 moves the rest, screen by screen, following `docs/ui/navigation.md`. Nothing here computes a game value: the front end formats what the API sends (CLAUDE.md §7).

## PageLayout (`frontend/src/components/PageLayout.tsx`)

One page shape: the breadcrumbs (drawn by the game layout above it), then

| Slot | What goes there |
| --- | --- |
| `title`, `subtitle` | The destination's or screen's name; one short line of context (a count, a date) |
| `actions` | The screen's buttons and links, right-aligned |
| `tabs`, `activeTab` | The destination's tabs. A tab with `to` is a link (its own URL); without it `onSelectTab` switches a view. `testId` overrides `page-tab-<key>` where a flow needs an older test id |
| `summary` | The strip of `KpiTile`s |
| children | The main panels |
| `side` | An optional 340 px column (news, a selected item); it stacks below the main panels under 1100 px |

Use it for every screen. **`ScreenPage`** (`components/ScreenPage.tsx`, M66) is `PageLayout` read from the map: it fills the breadcrumb, the destination's title and its tabs from `nav.ts`, so a routed screen passes only `subtitle`, `actions`, `summary` and its panels. Every routed screen is on one or the other; `src/lib/m66.test.ts` fails on a screen that is on neither.

## DataTable (`frontend/src/components/DataTable.tsx`)

TanStack Table with the game's features (`gameTableFeatures`: sort, column visibility and order). Props from before M64 are unchanged (`table`, `label`, `rowTestId`, `selectedRowId`, `empty`, `rowProps`, `views`); long tables still window (M30). M64 adds an optional toolbar:

| Prop | Behaviour |
| --- | --- |
| `filter` | A filter box (`/` focuses it). Without `match`, a row matches when every word typed appears in one of its visible cells' values; with `byColumn`, a select limits the search to one column; `match(row, words)` is a screen's own rule (People: name or role). `initial` opens with a query. An empty result says what didn't match |
| `views` | Saved column views (M7b): named views with visibility, order and sort. They live in `saves/ui_settings.json` through the API, so they follow the player across browsers, not in local storage (decision 4 of the brief) |
| `columnsMenu` | A column chooser for a table without saved views |
| `toolbar` | The screen's own controls (view switches, a unit select), left of the filter |

### Cells (`frontend/src/components/Cells.tsx`)

Every number in a table goes through these, which go through `src/lib/format.ts`; right-aligned, in the numeric font, a dash for a missing value.

| Cell | Shows |
| --- | --- |
| `MoneyCell cents form` | integer cents as `whole` ($1,235, default), `cents` ($1,234.56) or `short` ($1.2k, $5.6B), through `formatMoney()` and its forms |
| `NumberCell value digits suffix` | a count or measure with thousands separators (`formatCount`) |
| `PercentCell share` or `bp` | a share (0.153 → 15.3%, `formatPercent`) or basis points (1530 → 15.30%) |
| `RatioCell value` | an index or multiple (1.19×) |
| `ExplainCell metric entity` | any value with its Explain button (M25): the number's drivers and history |

## States (`frontend/src/components/ScreenState.tsx`)

| Component | Use |
| --- | --- |
| `Loading` | While a screen's queries load |
| `LoadError title error onRetry` | A failed load: what failed, the server's message, and Try again when the screen passes `onRetry` (its queries' `refetch`) |
| `EmptyState title action` | Nothing to show yet: a one-line title saying what is missing, a sentence on how it arrives, and the action that starts it ("No bank yet" · "A bank needs a Banking line" · Apply for a charter). Replaces the three empty styles the audit found |

## Navigation (`frontend/src/lib/nav.ts`, `components/LeftNav.tsx`)

- **Destinations:** 30 in 7 groups (`DESTINATIONS`, `GROUPS`). A destination is open when any of its tabs' systems is unlocked (M29); the side bar links it to its first open tab and lists the open tabs beneath the destination on screen.
- **Breadcrumbs:** the destination, then the tab when it is not the destination's first, then a named item.
- **Redirects (M66):** every screen is served at its path on the map; `REDIRECTS` and `FINANCE_TAB_HOMES` turn every pre-M66 path into a live redirect that keeps its parameters, query and hash. `src/lib/nav.test.ts` fails if an old path lands nowhere; `e2e/m66.spec.ts` follows old links through them.
- **Saved views (M66):** `useGameTable(tableId, …)` gives every table its saved column views; `DataTable` reads them without a `views` prop.

## Keyboard (`frontend/src/hooks/useGameHotkeys.ts`)

| Keys | Does |
| --- | --- |
| `1`–`9`, `0` | Inbox, Overview, People, Recruitment, Org, Products, Finance, Competitors, History, Saves (as before) |
| `G` then a letter | A group's first open destination; again, its next one (D Desk, P People, R Products, I Industries, S Supply chain, F Finance, W World). The key after `G` is always read as the letter |
| `[` `]` | The previous and next open tab of the destination on screen |
| `/` | The table's filter box |
| `Ctrl+K` | Search |
| `?` | Every shortcut, with the group letters |

Space or Enter continues and `H` takes a holiday, as before. No shortcut fires while typing in a box.

## Search (`GET /api/saves/{id}/search?q=&limit=`)

Read-only (`backend/tst/api/routers/search.py`). It searches the command palette's index (the player's people, the group's products, facilities and mines, and rivals, by public name) and the living world's news. A result matches when every word of `q` is in its name or detail; names starting with the first word come first, then people, products, facilities, rivals and news. It returns names, details and paths only: no hidden value is read, and `tests/integration/test_m64_search.py` varies people's potential, hidden traits and tags and mines' hidden fields and asserts byte-identical JSON (review 10's paired-state form). The command palette matches screens in the browser (by name or destination) and adds the route's results.
