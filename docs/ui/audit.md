# Interface audit (M64 sub-task 1)

Every route in `frontend/src/App.tsx` (69 `<Route>` elements) on `main` at `6c80f56` (after M56), with a screenshot at 1440 × 900 in `docs/ui/screens/`. The navigation map that acts on these verdicts is `docs/ui/navigation.md`.

## How the screenshots were made

- **Saves:** the V6 practice save (`tools/v6_save.py <dir> audit --strategy full_integrator --turns 200 --seed 1`: Balance Co, September 2026, stage 4, listed, 120 staff, a fab, two refineries, a mine, a handset and its SoC), plus three e2e practice saves for detail pages the V6 save has none of: `e2e_m32_save.py power` (a power plant ordered through the API), `e2e_m38_save.py selling` (a car line) and `e2e_m42_save.py phase2` (a programme; a plant built through the API).
- **Settings:** "Show everything" on (every screen open), Getting started off, template writing (no API key).
- **Tool:** `node docs/ui/shoot.mjs <web url> audit docs/ui/screens volt,volta,helix` against `uvicorn` and Vite. JPEG at quality 80, viewport only (the first 900 px of each page, as a player first sees it).

## Columns

- **Tables:** `DataTable` count / hand-written `<table>` count in the screen's file (components it uses are noted where they matter).
- **States:** `L` the shared `Loading`, `E` the shared `LoadError`, `X` `Explain` links in the file; `fmt` local number formatters or `toFixed`/`toLocaleString` calls outside `format.ts`.
- **Verdict:** **keep** (a destination of its own), **tab** (a tab under another destination), **merge** (its content folds into another screen), **search** (reachable from search and links only), **retire**.

## Cross-cutting findings

These recur on most screens; M66 fixes them screen by screen with the shared pieces of sub-task 3.

1. **The top bar takes 205 px of 900** at 1440 wide: it wraps to two rows (company, date, cash, runway, energy, stress, Ask COO, Settings, Holiday, Until needed; then Continue). A one-row bar would give every screen a fifth more height.
2. **Three page headers.** Finance and History show a fixed title ("Finance") above their tabs, so the tab's own name never heads the page; industry screens show `Title · subtitle` with a breadcrumb; People, Products, Overview, Org, Recruitment, Saves and Settings have no breadcrumb. Twelve screens add a "← Products" back link under the breadcrumb that says the same thing. `PageLayout` (sub-task 3) gives one header: breadcrumb, title, tabs, summary strip.
3. **Two tab styles.** Finance and History use the `tst-tabs` underline; People, Inbox, Competitors and Statements use Mantine `SegmentedControl` or button groups for views; Market uses a 40-button wrapping grid of categories (four rows at 1440). Industry screens have no tabs and stack 5–12 panels.
4. **Tables.** Of the 56 files in `screens/` (and Finance's 11 tab files), 40 use `DataTable` somewhere and 7 still hand-write `<table>` (Automation ×2, Vehicles ×3, Power ×2, History, Rival, Saves, Finserv), and components add more (`NodeTimeline`, `LearnedPanel`, `SitingPanel`, `StatementTable`). Only 5 screens offer saved column views (People, Products, Competitors, History, Market); only People, Inbox, Competitors, History and World news filter. No table filters per column; none chooses columns except through the views menu.
5. **Empty states, three ways:** a muted line inside a panel ("No bank yet."), a blue `Alert` (Pharma's pipeline, Medical), and a table row ("Nothing to show.", "No games yet."). Some say what to do next ("make a Social networks line on Products"), some don't ("No meetings yet.").
6. **Number formats.** Money is mostly `formatMoney()`, but 14 screen files carry their own `pct`/`fmt` helpers, and 30 call `toFixed` or `toLocaleString` directly (Power 26, Vehicles 11, Space 10). Seen in the screenshots: World news prints cents (`$25,165,684.81`); the top bar shows `$8,033,809,973` beside Overview's `$5.6B`; Rankings' revenue column is cut off (`$35`); Telecom reads `0 (0 homes passed)`; Statements head a column `$k` with one decimal.
7. **Raw keys reach the screen:** `north_america` (Pharma's plant region), `CATL (china)` and `autonomy None` (a car line), `Fab crew 1`/`Wafer crew 1` unit names, region keys in Space's launch-site hint.
8. **Explain coverage is patchy:** industry screens (M31 onwards) link Explain on their key figures; the v1–v2 screens (People, Products, Recruitment, Org, Overview's tiles aside, Finance tabs, Competitors, Research) have none.
9. **Loading and errors:** every data screen uses the shared `Loading`/`LoadError`, but a failed tab shows a full-width red alert with the server's raw message ("Internal Server Error"), and nothing offers a retry.
10. **A server error found by the audit:** History → Timeline (and History's default tab) fails with HTTP 500 on the V6 save: `tst/api/history_views.py:324` calls `int(p.get('salary_cents', 0))` on a `make_offer` decision whose payload holds `salary_cents: null`. Out of M64's lane (the API's history views; no engine change needed): recorded under the brief's follow-ups for a fix.

## Status after M66

M66 (`docs/tasks/M66-screen-consolidation.md`) re-shot every route at its new path on the same four saves, on `m66-screens`; the screenshots in `docs/ui/screens/` are now M66's, named by the new paths. The rows below keep M64's verdicts and routes as the record of what was audited.

| Finding | Status |
|---|---|
| 1. Top bar 205 px | **Fixed.** One row at 1440 × 900: 59 px on a new game and on the e2e saves, 66 px on the V6 audit save (its energy and stress badges); 205 px before. |
| 2. Three page headers | **Fixed.** Every routed screen (53 of 53 screen files with a route; the other 17 files in `screens/` are tabs, panels or the layout rendered inside one) is on `PageLayout`, 44 of them through the map-aware `ScreenPage`: breadcrumb from the map, the destination's title, its tabs. The twelve "← Products" back links are gone. |
| 3. Two tab styles | **Fixed.** Destination tabs come from the map in `PageLayout`'s one style; Market's 40-button grid is one category select with Commodities as a tab. In-panel view toggles (People, Inbox, Statements) stay `SegmentedControl`s: they switch a view, not a page. |
| 4. Tables | **Fixed.** No hand-written `<table>` in a screen or component (only `DataTable` renders one); every table has saved column views through `useGameTable`. Per-column filters are not added (not in the brief). |
| 5. Empty states | **Fixed.** The shared `EmptyState` everywhere, inside tables and panels; blue `Alert`s used as empty or info states are gone. |
| 6. Number formats | **Fixed.** No `toFixed`/`toLocaleString` or local `pct`/`fmt` helper in a screen or component (`src/lib/m66.test.ts`); World news shows its amounts short (`$25.2M`); Statements' column reads "$ thousands". `lib/org.ts`'s shared `pct` moved into `format.ts` too; unit formatters shared from `lib/` stay (follow-up 4). |
| 7. Raw keys | **Fixed.** The API sends labels beside the keys; Pharma's regions, a car line's cell maker and autonomy, Space's launch sites and coverage, the exposure rows and the rest show labels (four flows' expected text changed with Reece's agreement; decision 12). Regulator parts, tender areas, media monetisation and licensable countries have no data label yet (follow-up 1). "Fab crew 1" is a unit's stored name, not a key. |
| 8. Explain coverage | **Left:** not in M66's brief (no new Explain metrics without engine work); unchanged. |
| 9. Loading and errors | **Fixed in part.** Every `LoadError` offers Try again; it still shows the server's message as sent (a friendlier message per status is follow-up 7). |
| 10. History 500 | **Fixed on `main` before M66** (M65). |

## Outside a game (8 routes)

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `/` | MainMenu | Continue, new game, saves, scenarios, achievements, editor | saves, achievements | saves table (SavesTable) | app start, game over | — | `/saves` renders the same | no title strip | keep | `menu.jpg` |
| 2 | `/new` | NewGameScreen | Founder, company, scenario, mode, challenges, family, seed | new-game meta, scenarios, mods, founder preview | none | main menu, Saves | — | Scenarios' "Play" | long single form; no `PageLayout` | keep | `menu--new.jpg` |
| 3 | `/achievements` | AchievementsScreen | Earned, locked and hidden achievements | achievements | 1 DT | main menu | — | Hall of fame (per game) | — | keep (menu) | `menu--achievements.jpg` |
| 4 | `/scenarios` | ScenariosScreen + CustomScenarios | Scenarios with difficulty and best results; custom ones | scenarios, custom | 2 DT | main menu | — | New game's scenario cards | brief column truncated | keep (menu) | `menu--scenarios.jpg` |
| 5 | `/editor` | EditorScreen | Scenario editor (M52) | editor options, preview, check | 5 DT | main menu | — | Mods (data editor) | very long form | keep (menu) | `menu--editor.jpg` |
| 6 | `/mods` | DataEditorScreen | Data editor: mods of data files (M25) | data files, mods | 1 DT, Mantine Tabs (33 files) | main menu | — | Editor | 33-tab strip wraps 3 rows | keep (menu) | `menu--mods.jpg` |
| 7 | `/saves` | MainMenu | Same as `/` (a second path to it) | — | — | old links | — | duplicate of `/` | — | retire → redirect `/` | `menu--saves.jpg` |
| 8 | `/game/:s/over` | GameOverScreen | How the game ended, the directors, the last six months | game over, overview | 2 charts | Continue at the end | game ended | Hall of fame | no nav by design; on an active game it redirects to Overview (shot shows that) | keep (no nav) | `over.jpg` |

## Desk (company)

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 | `/game/:s` (index) | → inbox | Opens the inbox | — | — | Saves "Open" | always | — | — | keep (redirect) | — |
| 10 | `inbox/:itemId?` | InboxScreen | Messages, events to answer, approaches, ongoing stories | inbox, events, approaches | list + reading pane; no DT | top bar, everywhere | always | Competitors' approaches; Press | own list component; folder buttons + kind select; 3,715 unread with no paging cue | keep | `inbox.jpg`, `inbox-item.jpg` |
| 11 | `events/:eventId` | EventRedirect | Deep link to an event's message | events | — | inbox links, "Answer first" | always | — | — | keep (redirect) | (redirects to `inbox-item.jpg`) |
| 12 | `overview` | OverviewScreen | Company score, cash, burn, runway, MRR, ARR, headcount, what next, latest messages | overview | 2 charts (cash and revenue), KPI tiles | nav key 2 | always | top bar (cash, runway); Statements' cash chart | tiles cut values (`$8,033,809,9…`); no Explain on tiles beyond `?` | keep | `overview.jpg` |
| 13 | `press` | PressScreen | This month's interview or conference, the talk room, past talks | talks | 1 DT | inbox press events | always | Meetings' talk room (same component) | empty table with no next step | keep | `press.jpg` |
| 14 | `automation` | AutomationScreen | Who runs each area, limits, digest, headcount targets | automation, digest, area settings | 1 DT, 2 raw tables | inbox digests, RunBy chips | automation | Org (who leads), Recruitment (targets) | raw tables; dense selects | keep | `automation.jpg` |
| 15 | `history` | HistoryScreen | Timeline (default tab) | timeline | 1 DT | nav key 9 | always | — | **500 on the V6 save (finding 10)** | keep | `history.jpg` |
| 16 | `history/:tab` | HistoryScreen | Timeline, Charts, Storylines, Hall of fame | history charts, storylines, hall of fame | 1 DT, 1 raw, 11 charts | inbox story links, Statements | always | Overview charts; Achievements | title "History" never names the tab | keep (tabs) | `history--timeline.jpg`, `--charts`, `--storylines`, `--fame` |
| 17 | `settings` | SettingsScreen | AI writing, conversations, onboarding, difficulty | LLM settings, onboarding, desktop | none | top bar | always | — | one narrow column at 1440 | keep (top-bar menu) | `settings.jpg` |
| 18 | `saves` | SavesScreen | The saves manager inside a game | saves, backups | 1 DT, 1 raw (backups) | nav key 0 | always | `/` | — | keep (top-bar menu) | `saves.jpg` |
| 19 | `guide/:guideKey?` | GuideScreen | A guide per system; all of them | unlocks | list | unlock toasts, Getting started | always | Explain | list of 45 links, no grouping | search | `guide.jpg`, `guide--offices.jpg` |
| 20 | `:section` | PlaceholderScreen | "This screen does not exist" for unknown paths | — | — | stale links | — | — | — | retire (redirect to inbox) | `not-a-screen.jpg` |

## People

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 21 | `people` | PeopleScreen | Roster with skills, morale, flags; headcount and cost tiles | people, overview, talks | 1 DT with views, unit and name filters | nav key 3, everywhere | always | Org's members | no breadcrumb; rows 3 lines tall (top skills) | keep (pilot) | `people.jpg` |
| 22 | `people/family` | FamilyScreen | Partner, children, adviser, dynasty | family, group | 1 DT | Person's Family tab | family | Person → Family tab | empty-state wording only | tab (People › Family) | `people--family.jpg` |
| 23 | `people/:personId` | PersonScreen (+ FormerProfile) | A person's summary, contract, skills, knowledge, tabs for the founder | person, hiring meta | 3 charts; components | People, Org, Inbox, everywhere | always | Rival's key people | 6 founder tabs in a second tab style | search (detail) | `person.jpg` |
| 24 | `recruitment` | RecruitmentScreen | Searches, candidates, offers, replacements | candidates, hiring meta, geo | 1 DT | nav key 4, Inbox | always | Automation's hiring | channel cards + table; local `bp` formatter | keep | `recruitment.jpg` |
| 25 | `org` | OrgScreen | Org chart, units, leaders, structure guide | org, org meta, people | 1 DT, drag-and-drop tree | nav key 5 | always | Divisions tab; Automation | team-mood paragraph runs 30 lines | keep | `org.jpg` |
| 26 | `org/offices` | OfficesScreen | Offices, leases, cities, moving units | geo, org | 1 DT | Org, Scale-up panels | offices | Regions panel on Product | "← Org" back link and breadcrumb | tab (Organisation › Offices) | `org--offices.jpg` |

## Products and markets

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 27 | `products` | ProductsScreen | Portfolio: MRR, ARR, customers, every product; new product | products, portfolio, categories | 1 DT with views | nav key 6 | always | Overview tiles | a row of 11 text links to other screens under the title | keep (pilot) | `products.jpg` |
| 28 | `products/:productId` | ProductScreen | A product's KPIs, competition, team, price, segments, regions | product, market, manufacturing | 3 charts, bar comparisons | Products, Inbox, everywhere | always | Hardware's unit cost; Platform and Medical sections | 1,119 lines; no tabs | search (detail) | `product.jpg` |
| 29 | `products/research` | ResearchScreen | Levels, projects, rivals' leads, licences, eras | research | 4 DT | Products link row | research | Market's eras | 9 `toFixed` | tab (Products › Research) | `products--research.jpg` |
| 30 | `products/markets` | MarketScreen | Category size and customers, eras, segment table | market, categories, eras | 3 charts | Products, Product | always | Research's eras | 40-button category grid wraps 4 rows; macro strip repeated from Debt | keep (Markets) | `markets.jpg` |
| 31 | `products/markets/:category` | MarketScreen / CommoditiesTab / NodeTimeline | A category; `commodities`; `nodes` (process nodes) | market, commodities, nodes | 4 DT + 5 charts (commodities); raw nodes table | Product "See the … market" | always | Refineries' and Power's power-by-region; Fabs' nodes | commodities hidden behind a category button | tab (Markets › Categories, Commodities, Nodes) | `markets--b2b_saas.jpg`, `--commodities`, `--nodes` |
| 32 | `products/hardware` | HardwareScreen | Assembly plants, contracts, chips, component indexes, unit cost | hardware, org | 1 DT | Products, Product | hardware | Product's unit cost; Infrastructure's index tiles | index tiles repeated on Infrastructure | keep (Hardware) | `hardware.jpg` |
| 33 | `products/infrastructure` | InfrastructureScreen | Components, data centres, contracts, cloud hosting | infrastructure | 1 DT | Products | infrastructure | Hardware's indexes; Power | 7 index tiles in two rows | keep (Cloud) | `cloud.jpg` |

## Industries (v5 and v6 lines)

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 34 | `products/vehicles` | VehiclesScreen | EV markets, batteries, rivals, cars, plants, cell plants, charging | vehicles | 5 DT, 3 raw | guides | vehicles | Robotics' plants; Mobility | 11 `toFixed`; raw tables | tab (Vehicles and robots › Cars) | `vehicles--cars.jpg` |
| 35 | `products/vehicles/cars/:productId` | VehicleCarScreen | A car line's design, cost, subsidies, autonomy | vehicle car | raw table | Vehicles | vehicles | Product page | `autonomy None`, `CATL (china)` | search (detail) | `vehicle-car.jpg` |
| 36 | `products/robotics` | RoboticsScreen | Robot markets, makers, humanoids, own lines, plant automation | robotics | 4 DT | guides | robotics | Vehicles' plants | `toLocaleString` ×3 | tab (Vehicles and robots › Robotics) | `vehicles--robotics.jpg` |
| 37 | `products/mobility` | MobilityScreen | Robotaxi cities, rivals, zones, depots, incidents | mobility | 3 DT | guides | mobility | Vehicles | `toLocaleString` ×7 | tab (Vehicles and robots › Mobility) | `vehicles--mobility.jpg` |
| 38 | `products/space` | SpaceScreen | Reusability, launch vehicles, launches, constellations, broadband | space | 5 DT | guides | space | Telecom (D2D) | region keys in hint; `toLocaleString` ×10 | keep (Space) | `space.jpg` |
| 39 | `products/telecom` | TelecomScreen | Subscribers, coverage, spectrum, auctions, networks, vendors | telecom | 5 DT | guides | telecom | Space (D2D) | "0 (0 homes passed)" | keep (Telecom) | `telecom.jpg` |
| 40 | `products/bank` | BankScreen | Start a bank, banks, history | finserv | DT + raw | guides | finserv | Payments, Insurance (one view) | — | tab (Financial services › Bank) | `finserv--bank.jpg` |
| 41 | `products/payments` | PaymentsScreen | Volume by region, networks | finserv | DT | — (no link) | finserv | Bank | no inbound link but the nav | tab (Financial services › Payments) | `finserv--payments.jpg` |
| 42 | `products/insurance` | InsuranceScreen | Insurer, catastrophes | finserv | DT | — (no link) | finserv | Bank | no inbound link but the nav | tab (Financial services › Insurance) | `finserv--insurance.jpg` |
| 43 | `products/studio` | StudioScreen | Green-light titles, slate, released titles, creative leads | media | 8 DT (file) | Inbox | studio | Streaming, Games (one view) | — | tab (Media › Studio) | `media--studio.jpg` |
| 44 | `products/streaming` | StreamingScreen | Services, subscribers, ad tiers | media | DT | guides | streaming | Studio | — | tab (Media › Streaming) | `media--streaming.jpg` |
| 45 | `products/games` | GamesScreen | Titles by platform, players, live service | media | DT | guides | games | Studio | — | tab (Media › Games) | `media--games.jpg` |
| 46 | `products/social` | SocialScreen | Networks, ad pricing, the ad market | media | DT | guides | social | — | — | tab (Media › Social) | `media--social.jpg` |
| 47 | `products/medical` | MedicalScreen | Device pipeline, submissions, studies, coverage, recalls, rivals | medical | 4 DT | MedicalSection on Product | medical | Pharma (regulators) | blue Alert empty state | tab (Health › Medical devices) | `health--medical.jpg` |
| 48 | `products/pharma` | PharmaScreen | Programmes, pipeline, manufacturing, assets, rivals, rules | pharma | 4 DT | guides | pharma | Medical | blue Alert empty state; `north_america` in a select | tab (Health › Pharma) | `health--pharma.jpg` |
| 49 | `products/pharma/programme/:programmeId` | PharmaProgrammeScreen | A programme's estimate, readouts, filings | pharma | — | Pharma | pharma | — | "Back to Pharma" link and breadcrumb | search (detail) | `pharma-programme.jpg` |
| 50 | `products/pharma/plant/:plantId` | PharmaPlantScreen | A plant's quality level | pharma | — | Pharma | pharma | — | as above | search (detail) | `pharma-plant.jpg` |
| 51 | `products/government` | GovernmentScreen | Tenders, bids, awards, contracts, clearances, budgets | government | 5 DT | guides | government | Regulation (governments) | — | keep (Government) | `government.jpg` |

## Supply chain

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 52 | `products/exploration` | ExplorationScreen | Region map, desk studies, licences, projects | exploration | 2 DT, map grid | Market "Explore for minerals", Mines | exploration | Mines | 60-cell map takes the first screen | tab (Resources › Exploration) | `resources--exploration.jpg` |
| 53 | `products/mines` | MinesScreen | Group companies, build mines, run them, rivals | mines | 6 DT | Exploration, Group | mines | Group (subsidiaries) | group-companies table repeats Group's | tab (Resources › Mines) | `resources--mines.jpg` |
| 54 | `products/refineries` | RefineriesScreen | Plants, recipes, yield, costs, contracts, own supply | refining, org | 2 DT | Inbox, Products | refineries | Power by region (also Commodities, Power) | 7 `toFixed`, 4 `toLocaleString` | tab (Resources › Refineries) | `resources--refineries.jpg` |
| 55 | `products/fabs` | FabsScreen | Fabs, nodes, yield, cost a die, foundry customers | fabs, org | 1 DT | Equipment, Inbox | fabs | Market's nodes; Hardware's chips | — | tab (Chips › Fabs) | `chips--fabs.jpg` |
| 56 | `products/equipment` | EquipmentScreen | ASML tool generations, orders, stock, controls, litho programme | equipment | 2 DT | guides | equipment | Fabs | "← Fabs" back link under a "Products" breadcrumb | tab (Chips › Equipment) | `chips--equipment.jpg` |
| 57 | `products/power` | PowerScreen | Energy by region, plants, PPAs, grid queue, outages | power | 3 DT, 2 raw | Power plant page | power | Refineries' and Commodities' power by region | 26 `toFixed` | keep (Power) | `power.jpg` |
| 58 | `products/power/plants/:facilityId` | PowerPlantScreen | A plant's quote, payments, last month | power plant | raw table | Power | power | — | — | search (detail) | `power-plant.jpg` |

## Finance

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 59 | `finance` | FinanceScreen → Statements | Statements (default tab) | finance | StatementTable | nav key 7, top bar | always | Overview | the page title stays "Finance" on every tab | keep (Accounts) | `finance--statements.jpg` |
| 60 | `finance/:tab` | FinanceScreen tabs | Statements, Divisions, Cap table, Fundraising, Debt, Stock, Board, Meetings, Deals, Group, Conglomerate (11 tabs) | finance, public, group, meetings, mna | DT per tab; charts on Stock, Statements, Cap table | Inbox, Overview, top bar | always (Stock once listed) | Org (divisions); Group vs Conglomerate; Board vs Meetings; Debt's macro strip on Market | 11 tabs answer four questions; company switcher only on 3 | split: Accounts, Capital, Board, Group | `finance--*.jpg` (11) |
| 61 | `finance/currency` | CurrencyScreen | Exposure by region, forwards, hedging | finserv | DT | guides | currency | Conglomerate | a separate screen beside Finance's tabs, with its own title | tab (Accounts › Currency) | `finance--currency.jpg` |

## World

| # | Route | Screen | Purpose | Data | Tables / charts | Linked from | Unlock | Overlaps | Consistency | Verdict | Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 62 | `competitors` | CompetitorsScreen | Rivals, approaches to your people, market news | rivals, news, approaches | 1 DT with views | nav key 8 | always | Inbox approaches; World news | 3 text links to sibling screens in the title | keep (pilot) | `competitors.jpg` |
| 63 | `competitors/:rivalId` | RivalScreen | A rival's style, CEO, money, products, key people, moves | rival | 1 raw table | Competitors, CompanyLink everywhere | always | World company panel | raw table | search (detail) | `rival.jpg` |
| 64 | `competitors/rankings` | RankingsScreen | Top 50, best places to work, most innovative | rankings | 3 DT | Competitors, Inbox | rankings | Hall of fame | revenue column cut off at 1440 | tab (Competitors › Rankings) | `competitors--rankings.jpg` |
| 65 | `competitors/world-news` | WorldNewsScreen | Rivals' deals, capacity, executive moves, filterable | world news | list | Competitors, World, company panels | always | Competitors' market news | money in cents (`$25,165,684.81`) | tab (Competitors › News) | `competitors--news.jpg` |
| 66 | `competitors/world` | WorldScreen | Blocs, tension, export rules, licences, exposure | world | 4 DT, 2 charts | Competitors, Products, Inbox | world | Regulation | "← Competitors" back link | keep (Geopolitics) | `world.jpg` |
| 67 | `competitors/platforms` | PlatformsScreen | Platforms by region, device lines, apps in stores, standards | platforms | 2 DT | Inbox, PlatformSection | platforms | Product's platform section | — | keep (Platforms) | `platforms.jpg` |
| 68 | `competitors/regulation` | RegulationScreen | Thresholds, designations, duties, investigations, precedents | regulation | 4 DT | Inbox | regulation | World; Government | — | keep (Regulation) | `regulation.jpg` |

## Totals

- **69 routes** (`<Route>` elements) in 68 rows: the game layout `/game/:s` and its index redirect share row 9, and the app-wide catch-all `*` (redirects to `/`) shares row 1. **83 screenshots** (every route; tabbed and parameterised routes once per tab or example).
- **Verdicts:** the keeps and tabs become the 30 destinations of `docs/ui/navigation.md`; detail pages and guides are search-only; `/saves` outside a game and the placeholder retire to redirects; the menu screens and Game over stay off the side bar.
