# Navigation map (M64 sub-task 2)

**Status: ACCEPTED (2026-12-02): Reece answered "Defaults" to all four questions below.** What M64 adopts and what M66 does is in the brief's "Decisions made" (`docs/tasks/M64-interface-audit.md`): M64 regroups the side bar and adds the keys; the new paths and their redirects go live with M66.

Built from the audit (`docs/ui/audit.md`): 69 routes, 53 navigation entries in 8 groups, 57 screen files today.

## The shape

- **30 destinations in 7 groups** (today: 53 entries in 8 groups). The page shown to Reece said 8 groups by a counting slip; the groups and destinations it listed, and Reece approved, are these seven. A destination is one side-bar entry; its tabs are the old screens it absorbs, each with its own URL (`/<destination>/<tab>`), so a tab can be bookmarked, linked from the inbox and found by search.
- **Progressive unlocking (M29) is unchanged:** a destination shows once any of its tabs is open; a tab shows once its system is open. "Show everything" opens them all.
- **Saves and Settings leave the side bar** for the top bar's menu (they are not about the company). Achievements, Scenarios, the editor and mods stay on the main menu.
- **Search-only:** the guides (`guide/<key>`) and detail pages (a person, a product, a rival, a plant, a car line, a programme) are reached from their tables, the inbox and global search, as now.
- **Every old route redirects** to its new home (table below), keeping query strings, so e2e flows, inbox links (`event_links.py` writes old paths into saves) and bookmarks keep working. Since M66 the redirects are live: `nav.ts`'s `REDIRECTS` table becomes routes in `App.tsx` (each a `Moved` that keeps parameters, query and hash); `nav.test.ts` follows each old path to a live screen by React Router's own matching, and `e2e/m66.spec.ts` follows an event's old links and old bookmarks in the browser. A path no screen serves, at any depth, and a detail route whose id is not a number (`competitors/abc`) show the in-game not-found page (review 11 #14).

## Destinations

| # | Group | Destination | Path | Tabs (the old routes they absorb) | Unlock |
| --- | --- | --- | --- | --- | --- |
| 1 | **Desk** | Inbox | `inbox` | Inbox (`inbox`, `inbox/:id`, `events/:id`) | always |
| 2 | Desk | Overview | `overview` | Overview | always |
| 3 | Desk | Press room | `press` | Press room | always |
| 4 | Desk | Automation | `automation` | Automation | automation |
| 5 | Desk | History | `history` | Timeline · Charts · Storylines · Hall of fame (`history/:tab`) | always |
| 6 | **People** | People | `people` | Roster (`people`) · Family (`people/family`) | always · family |
| 7 | People | Recruitment | `recruitment` | Hiring (`recruitment`) · Scouting · Shortlist · Universities · Training (`recruitment/scouting`, `/shortlist`, `/universities`, `/training`; M70) | always · scouting · shortlist · universities · training |
| 8 | People | Organisation | `org` | Chart (`org`) · Offices (`org/offices`) | always · offices |
| 9 | **Products** | Products | `products` | Portfolio (`products`) · Research (`products/research`) | always · research |
| 10 | Products | Markets | `markets` | Categories (`products/markets`, `products/markets/:category`) · Commodities (`products/markets/commodities`) | always |
| 11 | Products | Hardware | `hardware` | Plants and chips (`products/hardware`) | hardware |
| 12 | Products | Cloud | `cloud` | Infrastructure (`products/infrastructure`) | infrastructure |
| 13 | **Industries** | Vehicles and robots | `vehicles` | Cars (`products/vehicles`, `…/cars/:id`) · Mobility (`products/mobility`) · Robotics (`products/robotics`) | vehicles · mobility · robotics |
| 14 | Industries | Space | `space` | Space | space |
| 15 | Industries | Telecom | `telecom` | Telecom | telecom |
| 16 | Industries | Financial services | `finserv` | Bank · Payments · Insurance (`products/bank`, `/payments`, `/insurance`) | finserv |
| 17 | Industries | Media | `media` | Studio · Streaming · Games · Social (`products/studio`, …) | studio · streaming · games · social |
| 18 | Industries | Health | `health` | Medical devices (`products/medical`) · Pharma (`products/pharma`, `…/programme/:id`, `…/plant/:id`) | medical · pharma |
| 19 | Industries | Government | `government` | Government (`products/government`) | government |
| 20 | **Supply chain** | Resources | `resources` | Exploration · Mines · Refineries (`products/exploration`, `/mines`, `/refineries`) | exploration · mines · refineries |
| 21 | Supply chain | Chips | `chips` | Fabs (`products/fabs`) · Equipment (`products/equipment`) | fabs · equipment |
| 22 | Supply chain | Power | `power` | Power (`products/power`, `…/plants/:id`) | power |
| 23 | **Finance** | Accounts | `finance` | Statements · Divisions · Currency (`finance`, `finance/statements`, `/divisions`, `/currency`) | always · currency |
| 24 | Finance | Capital | `capital` | Cap table · Fundraising · Debt · Stock (`finance/captable`, `/fundraising`, `/debt`, `/stock`) | always · listed |
| 25 | Finance | Board | `board` | Board · Meetings (`finance/board`, `/meetings`) | always |
| 26 | Finance | Group | `group` | Group · Deals · Conglomerate (`finance/group`, `/deals`, `/conglomerate`) | group (Deals: always) |
| 27 | **World** | Competitors | `competitors` | Rivals (`competitors`, `competitors/:id`) · Rankings · World news | always · rankings |
| 28 | World | Platforms | `platforms` | Platforms (`competitors/platforms`) | platforms |
| 29 | World | Regulation | `regulation` | Regulation (`competitors/regulation`) | regulation |
| 30 | World | Geopolitics | `world` | Blocs, rules and exposure (`competitors/world`) | world |

The side bar's top bar menu keeps **Saves** (`saves`) and **Settings** (`settings`) at their paths; **Guide** (`guide/:key`) is search-only.

### Why these groups

- **Desk** is where a month is run: what came in, how the company stands, what was said, who runs what, and what happened.
- **People** and **Products** are the founder's first two years; every game opens both.
- **Industries** gathers the v5/v6 lines (11 side-bar entries today) into 7, one per industry, so a player in two industries sees two entries, not eleven.
- **Supply chain** is the minerals-to-chips-to-power chain (Capitalism Lab's depth), 7 entries today, 3 after.
- **Finance** splits Finance's 11 tabs by question: what did we earn (Accounts), who owns us and how we're funded (Capital), who governs us (Board), and what we own (Group).
- **World** is everything outside the company that can act on it.

## Redirects (every old route)

| Old route | New route |
| --- | --- |
| `/game/:s` | `inbox` (as now) |
| `inbox/:itemId?`, `events/:eventId` | unchanged |
| `overview`, `press`, `automation`, `recruitment`, `org`, `org/offices`, `people`, `people/family`, `people/:id`, `products`, `products/:id`, `products/research`, `competitors`, `competitors/:id`, `history`, `history/:tab`, `settings`, `saves`, `guide/:key?` | unchanged |
| `products/markets` | `markets` |
| `products/markets/:category` | `markets/:category` |
| `products/hardware` | `hardware` |
| `products/infrastructure` | `cloud` |
| `products/vehicles`, `products/vehicles/cars/:id` | `vehicles/cars`, `vehicles/cars/:id` |
| `products/mobility` | `vehicles/mobility` |
| `products/robotics` | `vehicles/robotics` |
| `products/space` | `space` |
| `products/telecom` | `telecom` |
| `products/bank`, `products/payments`, `products/insurance` | `finserv/bank`, `finserv/payments`, `finserv/insurance` |
| `products/studio`, `products/streaming`, `products/games`, `products/social` | `media/studio`, `media/streaming`, `media/games`, `media/social` |
| `products/medical` | `health/medical` |
| `products/pharma`, `…/programme/:id`, `…/plant/:id` | `health/pharma`, `health/pharma/programme/:id`, `health/pharma/plant/:id` |
| `products/government` | `government` |
| `products/exploration`, `products/mines`, `products/refineries` | `resources/exploration`, `resources/mines`, `resources/refineries` |
| `products/fabs`, `products/equipment` | `chips/fabs`, `chips/equipment` |
| `products/power`, `products/power/plants/:id` | `power`, `power/plants/:id` |
| `finance`, `finance/statements`, `finance/divisions` | unchanged |
| `finance/currency` | `finance/currency` (unchanged path, now a tab) |
| `finance/captable`, `/fundraising`, `/debt`, `/stock` | `capital/captable`, `capital/fundraising`, `capital/debt`, `capital/stock` |
| `finance/board`, `finance/meetings` | `board`, `board/meetings` |
| `finance/group`, `finance/deals`, `finance/conglomerate` | `group`, `group/deals`, `group/conglomerate` |
| `competitors/rankings`, `competitors/world-news` | `competitors/rankings`, `competitors/news` |
| `competitors/platforms` | `platforms` |
| `competitors/regulation` | `regulation` |
| `competitors/world` | `world` |
| `:section` (placeholder) | `inbox` (the placeholder screen is retired) |

## Keyboard

- **Kept:** `1`–`9`, `0` jump to Inbox, Overview, People, Recruitment, Org, Products, Finance, Competitors, History, Saves as today (M1c's and M3b's flows press them); Space or Enter continues; `H` holiday; `/` filters the table; `Ctrl+K` search; `?` the list; `Esc` closes.
- **New:** `G` then a group's letter goes to that group's first open destination, and the same letter again moves to its next one: `G D` Desk, `G P` People, `G R` Products, `G I` Industries, `G S` Supply chain, `G F` Finance, `G W` World. `[` and `]` move between a destination's tabs. `?` shows them all, including each group's letter beside the side bar's group headings.

## Questions for Reece

1. **The 30 destinations and groups above (seven; the question said 8):** approve, or change any? (Default: as above.)
2. **New paths with redirects** (as above), or keep every old path and only regroup the side bar? (Default: new paths: the brief asks for a redirect for every old route, and paths such as `products/pharma` mislead once Health is its own destination.)
3. **Saves and Settings to the top bar's menu**, out of the side bar? (Default: yes.)
4. **Keyboard:** keep `1`–`0` as today and add `G` + letter for groups? (Default: yes; digits stay because flows and habits use them.)
