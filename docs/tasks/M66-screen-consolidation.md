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

(filled in by the session)

## Follow-ups

(filled in by the session)
