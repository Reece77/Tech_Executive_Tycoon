# M64: Interface audit and information architecture (v7, lane B)

**Goal:** a game with 69 routes feels like one designed interface. M64 audits every screen, proposes a navigation of about 30 destinations, and builds the shared pieces the later screens will use: one table, one page layout, global search and keyboard navigation. Moving every screen onto them is M66's job.

**Inputs:** `frontend/src/screens/` (57 files), `frontend/src/lib/nav.ts` (53 entries in 8 groups), M29's onboarding and unlocking (formulas §42), the v6 screens' briefs · **Depends on:** `m57-done` · **Lane:** B, alongside M61 (lane A)

## Defaults (v7 outline)

- **Football Manager's density:** tidier, not sparser. Every table sortable, filterable and configurable, using TanStack Table everywhere (CLAUDE.md §7).
- About 30 top-level destinations. Rare screens stay reachable through search and from the screens that link to them.
- No game logic in the front end (CLAUDE.md §7); no engine change.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m64-ui-audit` from `main`.
- **Owns:** `frontend/src/components/` (new shared components), `frontend/src/lib/nav.ts`, `frontend/src/lib/palette.ts` (search), `docs/ui/` (new), and read-only API routes needed for search (the `tst/api/` search router only).
- **Must not edit** the engine, data or balance (M61's), and must not restyle existing screens beyond adopting the new layout on three pilot screens.

## Sub-tasks (commit after each)

1. **Audit** (`docs/ui/audit.md`): one row per route with:
   - its purpose;
   - its data;
   - the tables and charts it shows;
   - where it's linked from;
   - its unlock;
   - overlaps with other screens;
   - consistency problems (its table component, number formats, empty states, Explain links, loading and error states);
   - a verdict: keep, merge into another screen, tab under another, or search-only.

   Screenshots of every screen at 1440 × 900 go in `docs/ui/screens/`, made with Playwright from the practice saves.
2. **Navigation map** (`docs/ui/navigation.md`): about 30 destinations in 6–8 groups; for each, its tabs and the old routes it absorbs; a redirect for every old route, so links, the inbox and saved bookmarks keep working. **Stop and show Reece the map** (as a page) before sub-task 5 adopts any of it.
3. **Shared components:**
   - `DataTable`: TanStack Table with sort, filter, column chooser, saved views per screen in local storage, number formatting through `format.ts`, money through `formatMoney()`, and an Explain cell;
   - `PageLayout`: title, tabs, summary strip, main and side panels;
   - empty, loading and error states;
   - each with unit tests.
4. **Global search and keyboard navigation:**
   - a search across screens, people, products, rivals, facilities and news, extending M29's command palette;
   - a read-only `/api/search` returning only what the player can see, with a paired-state hidden-value test as review 10 set;
   - keyboard shortcuts for every group, with `?` showing them.
5. **Pilots:** move three screens onto `PageLayout` and `DataTable` (People, Products, Competitors). Their Playwright flows pass unchanged.
6. **Close-out:**
   - the audit, the map, the components' docs in `docs/ui/components.md`;
   - CHANGELOG and README index row;
   - merge with `Milestone-Tag: m64-done` and confirm the tag.

## Acceptance criteria

- [ ] Every route audited, with a verdict and a screenshot.
- [ ] The navigation map is shown to Reece, and his answer is recorded in "Decisions made".
- [ ] `DataTable`, `PageLayout`, search and shortcuts built and tested, with the search hidden-value test.
- [ ] Three pilot screens moved, their flows unchanged; `make check` and CI `e2e` green; merged with `Milestone-Tag: m64-done`.

## Decisions made

1. **Reece's answer to the navigation map (2026-12-02): "Defaults"**, on all four questions of `docs/ui/navigation.md` (published as a page on 2026-12-01):
   - the 30 destinations in 8 groups, as shown;
   - new paths with a redirect for every old route;
   - Saves and Settings move to the top bar's menu;
   - `1`–`9`, `0` stay; `G` + a group's letter and `[` / `]` for tabs are added.
2. **What M64 adopts of the map, and what M66 does** (session, 2026-12-02). M64 changes the side bar to the 30 destinations and 8 groups (each destination links to its first open tab's current path; the current destination's tabs show beneath it), adds the keys, and keeps the redirect table in `nav.ts` as data with a unit test that every route of `App.tsx` has a home in the map. The new paths and their live redirects arrive with M66, screen by screen: switching paths now would change the URLs that four existing Playwright flows assert (`finance/captable`, `finance/fundraising`, `products/mines?mine=`, `competitors/world-news`), and the brief requires the flows unchanged. Saves and Settings move to the top bar's menu now; their routes are unchanged.
3. **The audit's server error** (History's timeline on a long game, `history_views.py:324`) is outside M64's lane (the API's history views, not search): reported, not fixed here.

## Follow-ups

(filled in by the session)
