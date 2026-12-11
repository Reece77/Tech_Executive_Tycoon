# M66: Screen consolidation (v7, lane B)

**Goal:** every screen lives on M64's map and looks like one game: new paths with live redirects, one page layout, one table, one empty state, one number format, and a top bar on one row. Nothing is lost: every old link, inbox item, bookmark and flow still lands where it should.

**Inputs:** `docs/ui/audit.md` (every route's verdict and findings), `docs/ui/navigation.md` (Reece's approved map: 30 destinations in 7 groups), `docs/ui/components.md`, M64's "Decisions made" 2 and "Follow-ups" 2–5 · **Depends on:** `m64-done`, `m62-done`, `m63-done`, `m65-done`'s code (round 2's new screens land first) · **Lane:** B, alongside Codex and Fable review 11 (read-only) and M59b

## Rules

- **No engine or balance change.** The API changes only to send labels instead of raw keys (sub-task 4).
- **Flows:** every Playwright flow passes. The four that assert old URLs (`finance/captable`, `finance/fundraising`, `products/mines?mine=`, `competitors/world-news`) change only their expected URL, not their steps; record each in "Decisions made".
- **Density:** Football Manager's: tidier, not sparser. No screen loses a column or a figure without a recorded reason.
- No game logic in the front end (CLAUDE.md §7).

## Lane

- Its own session, in its **own clone or worktree**, on branch `m66-screens` from `main`.
- **Owns:** `frontend/` and the API's label fields.
- **Must not edit** the engine, data or balance (M67's, next).

## Sub-tasks (commit after each, one destination group at a time)

1. **The top bar on one row** at 1440 × 900, holding the date, cash, Continue, search and the menu.
2. **New paths and live redirects:** `ROUTE_HOMES` becomes live redirects (query strings kept), with a unit test that every old path lands on a live screen and an e2e test that follows three inbox links through redirects.
3. **Every screen onto `PageLayout` and the table toolbar,** group by group (Desk, People, Products, Industries, Supply chain, Finance, World). This includes round 2's new screens: Rival Intelligence, the person's ambitions and promises, team chemistry, the new-game screen and the tutorial coach. For every screen:
   - the shared `EmptyState`, loading and error states;
   - breadcrumbs from the map, with the duplicate "← back" links removed;
   - every number through `format.ts` and money through `formatMoney()`, replacing local `pct` and `fmt` helpers;
   - saved column views on every table.
4. **Labels, not keys:** the API sends display labels for regions, countries, autonomy levels and the other raw keys the audit found (finding 7); the front end shows them.
5. **Screenshots and docs:** re-shoot every route with `docs/ui/shoot.mjs`. Update `docs/ui/audit.md` with each finding's status (fixed, or left with a reason), and record the before-and-after top bar height and the count of screens on the shared components (target: all).
6. **Close-out:**
   - CHANGELOG, README index row;
   - merge with `Milestone-Tag: m66-done` and confirm the tag.

## Acceptance criteria

- [ ] Every route on the map's new path, with every old path redirecting (unit and e2e tests).
- [ ] Every screen on `PageLayout`, the table toolbar and `EmptyState`; no local number formatters; no raw keys on screen.
- [ ] Top bar on one row at 1440 wide.
- [ ] Every Playwright flow passes; `make check` and CI `e2e` green; merged with `Milestone-Tag: m66-done`.

## Decisions made

1. **The four flows that assert old URLs** change only that URL: `m23c` `products/mines?mine=` → `resources/mines?mine=`; `m28` `competitors/world-news` → `competitors/news`; `m29` `finance/captable` → `capital/captable`; `m4b` `finance/fundraising` → `capital/fundraising`. No step changed.
2. **The top bar** (sub-task 1): date, cash, runway, energy and stress, then Search (moved from the side bar), Ask COO, Settings, Until needed and Continue, and a Menu for Holiday, Saves, Settings, shortcuts and the main menu. Settings stays visible as well as in the menu because flows click `settings-button`. 59 px tall at 1440 × 900 (205 px before).
3. **Redirects:** every old route is in `nav.ts`'s `REDIRECTS` and keeps its parameters, query and hash; `finance/<tab>` lands on its destination (Accounts, Capital, Board or Group); an unknown path shows the in-game not-found page (Decision 18; the placeholder screen is retired). The front end rehomes any old path the API sends; search and the palette send the map's paths (Decision 17), event and automation links still carry old ones (Follow-up 2).
4. **Finance split into four destinations** (Accounts, Capital, Board, Group) with a sibling link to each of the other three, so a player who knew one Finance page still reaches every tab in one click. Old test ids kept: `finance-tab-*`, `history-tab-*`, `inbox-tab-*`, the side bar's `legacyKey` ids, `intelligence-link`, `rankings-link`, `world-news-link` (now tabs), `offices-link` and `category-commodities`.
5. **`ScreenPage`** is the map-aware `PageLayout`: it takes the breadcrumb, the destination's title and its tabs from `nav.ts`, so a screen states only its subtitle and actions. Tab screens are titled with the destination's name (Rankings keeps "Rankings <year>"). The menu screens outside a game, Game over and the editors use `PageLayout` directly.
6. **Saved views on every table:** `useGameTable(tableId, …)` attaches the views menu, so every `DataTable` has one. Two table ids were renamed to match their destination: `offices.cities`, `org.chemistry`.
7. **Hand-written tables** became `DataTable`s (Vehicles ×3, Power ×2, Automation ×2, Saves' backups, Finserv's subsidiaries, acquisitions and brands, rival segments, `NodeTimeline`, `SitingPanel`); two-column fact lists became `<dl>` (the bank's balance sheet, Explain's breakdown, keyboard shortcuts).
8. **Moved figures, nothing dropped:** a car's cost Total is a line under its cost table (`car-unit-cost`); Statements' `$k` column header reads "$ thousands"; multipliers print `1.04×` (was `×1.04`); the Market screen's 40 category buttons became one select (`market-category`, options keep `category-<key>`) with Commodities as a tab; Eras sit below segments; the macro strip moved into the page body.
9. **Two format helpers added** to `format.ts`: `formatFineCents` (sub-dollar prices such as a token or a kWh) and `formatNumber` (editor ranges, up to three decimals). Every local `pct`/`fmt`/`toFixed` in a screen went through these or the existing helpers; `src/lib/m66.test.ts` fails on any that return.
10. **World news amounts:** the engine writes money into news text as cents-precise dollars; the screen re-reads the printed amount and shows it as `formatMoneyShort` (display only, the `wholeAmounts` pattern). The proper fix is the engine's (Follow-up 3).
11. **Labels** (sub-task 4) come from the game data the engine already reads (regions.yaml, countries.yaml, `balance.vehicles.levels`, vehicles.yaml, robotics.yaml), through `tst/api/labels.py` and a shared `KeyLabelOut {key, label}`. Existing fields are unchanged; new `*_label` fields sit beside them. Two (`EstateOut.region_label`, `RegionAccessOut.region_label`) default to `""` so earlier fully typed test fixtures still type-check; the screens fall back to the key. The front end's `LEVEL_LABELS` map and Pharma's hard-coded selects are gone (Pharma's plant region select now lists all seven regions the engine accepts, not five).
12. **Four flows asserted raw key text** (`m22` exposure row `east_asia: 55% closed`, `m38` car summary `cells lges`, `m39` plant automation row `north america`, `m40` coverage `north america`), which the brief's flow rule did not let M66 change. Reece agreed (2026-12-08) that their expected text changes to the labels (`East Asia: 55% closed`, `cells LG Energy Solution`, `North America`); their steps are unchanged, and `world.test.tsx`'s fixture gains the label. With that, no raw key from the audit's list is left on screen apart from Decision 13's.
13. **Labels with no data entry** were not invented: regulator `part` (eu, united_states, rest), government tender `area`, media `monetisation`, and licensable countries on the export-control buttons (`Request licence (china)`, asserted by `world.test.tsx`). Plain words already readable (low/standard/high, small/medium/large, statuses) stay as they are. "Fab crew 1" and the like are unit names the balance strategies and scenarios store, not keys.
14. **How the work was split:** the seven groups were moved by parallel agents in their own worktrees against `m66.test.ts`'s guard, each group merged and committed separately; the shell's shared components (Term, DesktopPrompts, ScreenState) were moved last and the guard's pending list emptied.
15. **History's 500** (audit finding 10) was already fixed on `main` before M66 started.
16. **Determinism (CLAUDE.md §9 rule 3, then resolved):** the `determinism` workflow's `compare` job failed on this pull request (run 48149110314 on 2b87a7d, `full_integrator/2: first differs after turn 97`, Linux against Windows), as it did on `main` after M67r-B (its decision 34), which Reece let merge red. M67r-A (sim-core 0.6.0, exact draws on every stream) made `main`'s compare green again; with it merged into this branch, M66 merges only once `check`, `e2e` and `determinism` pass on the first attempt (review 11's ruling 5). M66 changes no engine code.
17. **Review 11 #13 (search links):** search and the palette offer the player's own unretired products only, since Products' detail refuses a subsidiary's or a retired one (a subsidiary's lines are on Group); every facility kind links to the screen that lists it (`onboarding.FACILITY_SCREENS`, checked against `balance.facility.kinds`; a power plant to its own page); search and the palette now send the map's paths. The palette counts only always-shown screens as open until the unlocks load, and filters recents and search results the same way (`nav.ts` `pathIsOpen`).
18. **Review 11 #14 (not found):** a path no screen serves, at any depth, shows an in-game "Not found" page (`components/NotFound.tsx`, the game's `*` route) instead of the inbox or the main menu, and every `:…Id` detail route refuses a non-numeric id the same way (`NumericIds`), so `competitors/abc` no longer spins. The retired placeholder's `:section` redirect to the inbox is gone; `e2e/m66.spec.ts` (c) visits four unknown paths. `docs/ui/navigation.md` now describes the live redirects.
19. **Review 11 #32 (per-save settings):** deleting a save drops its help level, seen first-unlock cards and dismissed checklist; Save as and a restored backup copy them (`ui_settings.forget_save`, `copy_save`, called from `tst/db/saves.py` so the CLI does it too).
20. **Review 11 #33 and #15 (contract talks):** the careers API sends a package's equity steps, terms and default term from `balance.careers.contract`, and the Career panel offers only those (a Select, so 18 months can no longer be typed). Recruitment's Negotiate opens M67r-B's contract talk (`kind: contract`) with the occasion from the candidate's channel (`poach` for a poached candidate, otherwise `hire`), disabled until the interview as an offer is; `e2e/m66.spec.ts` (d) opens a hire's talk from Recruitment, and M67r-B's API test covers both occasions.
21. **Front-end sums and formatters:** Studio's Revenue column now shows the API's `total_revenue_cents` (it added revenue and the attributed share itself), keeping its column id for saved views; `lib/org.ts`'s `pct` is `format.ts`'s `formatSignedPct`, and two unused `pct` copies in `hooks/` are gone. The unit-specific formatters shared from `lib/` and `hooks/` (tonnes, MWh, grades, basis points) stay where they are: they are one shared function each, not a screen's local helper, and the guard covers screens and components (Follow-up 4).

## Follow-ups

1. **Missing data labels** for regulator parts, tender areas, media monetisation and licensable countries (M67's data lane; Decision 13).
2. **Event links and automation links** still carry pre-M66 paths (`event_links.py`, `automation_views.py`); the front end rehomes them, and the redirects must stay anyway for links already written into saves. Search and the palette moved (Decision 17).
3. **World news money:** the engine should print whole-dollar amounts in news text so the screen need not re-read them (Decision 10).
4. **Shared unit formatters** in `lib/` and `hooks/` (mining tonnes, power MWh, grades, basis points, `explain.ts`) could fold into `format.ts`, with the guard extended to `lib/` and `hooks/` (Decision 21).
5. **Subtitles:** many `ScreenPage` subtitles are sentences; a count or the key figure would read better in the header. CareerPanel's muted line is the same.
6. **Prettier in the shell commit:** `m66.test.ts` and `tokens.css` were committed unformatted in 9b677ec and fixed in the next commit; `pnpm lint` (eslint and prettier) is the check to run, not eslint alone.
7. **Error text:** `LoadError` shows the server's message as sent ("Internal Server Error"); a plain sentence per status would read better (audit finding 9).
