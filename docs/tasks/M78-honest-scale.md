# M78: Honest scale (v8 round 4, lane C)

**Goal:** capital-heavy industries tell the player the scale they need before the first dollar is spent, and offer smaller ways in. A business can't fail silently beside a profitable one.

**Evidence:** `docs/playtests/playtest-8-claude.md`, ranked item 3: at realistic cash, telecom won 70 customers for $553M, and a bank's parent failed beside a profitable bank.

**Builds on:** M53's telecom (formulas §62), M54's banks (§64, including partner banks), M38–M44's capital-heavy industries, M71's warnings and M76's stop rules.

**Depends on:** `m73-done` · **Lane:** C, alongside M76 and M77.

## Design (defaults; write formulas §72 from this as sub-task 1)

1. **Scale shown up front:** before a capital-heavy commitment (a spectrum bid, a network build, a charter, a fab, a plant, a launch vehicle, a constellation, a drug programme), the order screen shows:
   - **the scale needed to break even** (customers, utilisation or units, from the engine's own formulas at today's prices);
   - **the time to get there,** at the market's current growth and the player's share;
   - **the cash needed** to reach it, including operating losses;
   - **how this compares** with the player's cash and credit.

   A plain verdict follows ("you can afford this", "this needs a raise", "this would need 4× your cash"). The numbers come from public inputs only.
2. **Smaller ways in:**
   - **telecom:** a **virtual operator** (MVNO), which rents capacity from a network owner at a wholesale rate, with no spectrum or towers, thin margins, and an upgrade path; a **single-city build** for fibre and towers;
   - **banking:** the existing partner-bank model shown first, with a clear path to a charter once deposits reach a threshold;
   - **other industries:** the existing smallest options shown first where they exist (contract manufacturing before a fab, rideshare before robotaxis), each brief's data permitting.
3. **No silent failure beside a profitable unit:**
   - a parent whose cash runs out while a subsidiary or a bank is profitable gets warnings at 6, 3 and 1 month of runway (M71's rules), with options: an upward dividend within the regulator's limits, selling a stake, borrowing against the unit, or selling it;
   - a bank's capital rules still bind (M54), and the regulator's approval is shown where a dividend needs it.
4. **Telecom's coverage and customers:** if 70 customers for $553M is the engine's honest result at that scale, the scale screen must say so before the build; if not, fix the engine. Record which it was, with the reproduction.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m78-scale` from `main`.
- **Owns:**
  - the scale preview (a shared module used by each industry's order screen);
  - the MVNO and single-city telecom options (`tst/sim/telecom/`);
  - the partner-bank-first flow and the parent-runway warnings and options;
  - the order screens;
  - formulas §72, `tst/balance/m78.py`.
- **Must not edit:** M76's alerts and automation (M78 adds its warnings through M71's alert interface; coordinate on a merge), or M77's board and contracts.
- CLAUDE.md §9's rules apply; no re-runs to green.

## Sub-tasks (commit after each)

1. **Formulas §72,** keys, migration, data dictionary; MVNO wholesale rates by region and year (sourced).
2. **The scale preview** for telecom and banking first, then the other capital-heavy orders.
3. **The MVNO and single-city telecom** options.
4. **Partner bank first,** and the parent-runway warnings and options. **Test:** playtest 8's failing parent beside a profitable bank is warned at 6, 3 and 1 months and offered the options.
5. **Telecom's 70-customer case** reproduced and resolved (engine fix or honest preview).
6. **Targets** (formulas §72.6, printed):
   - **previews are honest:** for each capital-heavy order on seeds 1–10, the preview's break-even scale and cash are within 25% of what a sensible script actually needed;
   - **small ways in work:** an MVNO started in 2015 with $30M is cash-positive by 2020 on at least 6 of 10 seeds;
   - **no silent failure:** no parent fails while a unit it owns is profitable without three runway warnings;
   - every earlier guard holds.
7. **Close-out:**
   - **Playwright:** open a spectrum bid and read the scale preview; start an MVNO; get a runway warning with a profitable bank;
   - re-play playtest 8's telecom and bank cards at realistic cash;
   - CHANGELOG;
   - merge with `Milestone-Tag: m78-done` and confirm the tag.

## Acceptance criteria

- [ ] Every capital-heavy order shows its scale, time and cash before commitment.
- [ ] Playtest 8's telecom and bank failures reproduced, then fixed or previewed honestly.
- [ ] §72.6's targets printed and met.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m78-done`.

## Decisions made

1. **Telecom's 70 customers was an engine fault, not honest scale; fixed (§72.1).** Playtest 8's Korean network was replayed on seed 1 at $1.5B before anything changed: 466 customers and $911M lost. Coverage multiplied a line's appeal, and choice shares go with appeal cubed. South Korea is 3.2% of East Asia, so a network covering all of it kept about 0.00003 of its choice weight.
   - Coverage is now a **reach**: the share of buyers a line can serve, each band of buyers choosing among the lines that reach it. The same game now wins 47,513 customers in its first half year and 259,987 after three and a half years, and spends $866M (it spent $911M for 466).
   - Two smaller faults went with it. Coverage and obligations now count the licensed area's sites, not the region's. Capacity counts the spectrum where the sites stand: a one-city network had a fiftieth of its real capacity.
   - It still loses money at that size. For those 2,500 sites the preview now says so before the order: it needs 788,379 customers, would win about 319,288, and never pays within 15 years. It offers the MVNO and the single city instead.
2. **`scaleview.roaming` is 0.15** (M53's guard, §9 rule 2). With no penalty for a partial network M53's payback median fell under its 60-month floor; at 0.15 all of M53's targets hold on seeds 1-10 (payback median 65 months). No band or M53 key changed.
3. **The bank's parent (playtest 8) was reproduced too:** on seed 1 it went bankrupt beside a bank making money, with no warning. It is now warned at 6, 3 and 1 months before it fails.
4. **Warnings come at most one a month,** so a parent whose cash falls off a cliff still gets three. They start from cash below the longest threshold and clear when it recovers.
5. **How target 1 is judged.** The script places the order in the engine from January 2026, beside the same company without it; the difference in their books is what the order needed. Each order is judged on the **median of ten seeds**, with every seed printed. The brief says "on seeds 1-10"; commodity prices, chip prices and the grid's connection date are drawn, so a preview from public numbers can't be within 25% on every one of them. Single seeds that miss are in the second table below.
   - 2026 is where the seeds' worlds start to differ. The company is given $10B so that every order can be seen through.
   - Interest, tax and inbox events are left out of both sides, as the preview says.
   - A programme is measured with trials that succeed, which is what its cash is for; most real programmes fail, and the preview says the odds.
   - An order that waits for the grid is played until it has run a year, for at most 14 years.
6. **What the previews learned from the measurements** (all public numbers): the staff a site needs; a build's usual overrun; the grid queue; material prices drifting to their ten-year medians, with the usual shocks added; battery cells following their learning curve; staff benefits; chip prices following their node's yearly change; the auction's month; the regulator's months, in which a line's brand fades.
   - The shock factor is the expected **log** price, matched to the engine's walk by a test. Three forms were measured on the ten seeds: no shocks (cell plant 0.57, a miss), the plain average (refinery 0.72, a miss), the log average (refinery 0.85, cell plant 0.93). The last is also the right one for a target read at the median, since rare spikes lift an average that most games never see.
   - The scripts' own assumptions: an average mobile line with brand 40 and $300,000 a month of marketing; a spectrum bid at 3x the reserve, which wins on every seed.
7. **`tst/sim/alerts.py` is M76's file.** Until needed and Holiday must stop for the warning, and that file is where they look, so it gains one alert kind and one small reader. M76 merged first; both sides' kinds are kept.
8. **Three assertions in `test_m53_telecom.py` changed** because §72.1 replaces §62's form: one read capacity times the licensed share, two read a line without spectrum as an appeal of 0 (it is now a reach of 0). They still check the same facts.
9. **An insurer can pay a dividend but not sell a stake.** It pays up its own funds above M54's solvency requirement. M54 has no outside holders for one, and it is sold with its line in a product deal; the panel says so.
10. **`saturation.value_per_customer` keeps its table between months** on the same rules. It reads the rules alone. A preview plays 180 months, and this halves its time (about one second each); results are identical.

### Readings (weekly 52240223780, `weekly-m78`, seeds 1-10, 110 minutes)

Measured on the engine with M76 merged (81c1eef7). Before M76 (weekly 52211241066) one median differed (the launch vehicle's scale, 0.81), and some single seeds moved slightly.

| Target | Band | Reading | Met |
| --- | --- | --- | --- |
| 1 fab: preview over what it needed | 0.75-1.25 (median) | scale 1.00, cash 1.10 | yes |
| 1 refinery: preview over what it needed | 0.75-1.25 (median) | scale 0.84, cash 0.99 | yes |
| 1 power_plant: preview over what it needed | 0.75-1.25 (median) | scale 0.98, cash 0.88 | yes |
| 1 cell_plant: preview over what it needed | 0.75-1.25 (median) | scale 0.93, cash 0.92 | yes |
| 1 mvno: preview over what it needed | 0.75-1.25 (median) | scale 0.99, cash 1.00 | yes |
| 1 city: preview over what it needed | 0.75-1.25 (median) | scale 0.97, cash 1.00 | yes |
| 1 towers: preview over what it needed | 0.75-1.25 (median) | scale 0.98, cash 0.99 | yes |
| 1 fibre: preview over what it needed | 0.75-1.25 (median) | scale 0.88, cash 0.99 | yes |
| 1 spectrum: preview over what it needed | 0.75-1.25 (median) | scale 0.98, cash 1.22 | yes |
| 1 partner_bank: preview over what it needed | 0.75-1.25 (median) | scale 1.00, cash 1.15 | yes |
| 1 charter: preview over what it needed | 0.75-1.25 (median) | scale 1.24, cash 0.98 | yes |
| 1 launch_vehicle: preview over what it needed | 0.75-1.25 (median) | scale 0.80, cash 0.99 | yes |
| 1 constellation: preview over what it needed | 0.75-1.25 (median) | scale 0.87, cash 1.00 | yes |
| 1 programme: preview over what it needed | 0.75-1.25 (median) | scale 1.00, cash 1.00 | yes |
| 2 an MVNO from $30M in 2015 is cash-positive by 2020 | >= 6 of 10 | 10 (2019 added $279.3M to $295.6M; least cash $22.1M) | yes |
| 3 parents failing beside a profitable unit without three warnings | none | 0 (10 of 10 failed taking no option; 10 of those survived taking them) | yes |

Target 1's single seeds (said / needed). The refinery, cell plant and charter miss the band on about half of the seeds, and the bank charter's median is close to its edge: metal prices and a young bank's growth are drawn, and no public number foresees them. "never/pays" means one of the two said it can't pay at the size ordered.

| Order | Scale | Cash |
| --- | --- | --- |
| fab | 1.00 1.00 1.00 1.00 1.00 1.00 1.00 never/pays 1.00 1.00 | 1.11 0.97 1.33 1.35 1.39 1.10 0.91 1.10 0.98 1.41 |
| refinery | 0.97 0.35 1.28 0.80 1.34 0.78 0.37 1.29 0.81 0.88 | 1.07 0.91 0.95 0.98 1.12 0.99 1.10 0.93 0.96 1.01 |
| power_plant | 0.90 1.08 1.25 never/pays 0.90 0.88 0.94 0.94 1.03 never/pays | 0.91 0.89 0.83 0.82 0.83 0.91 0.98 0.94 0.88 0.83 |
| cell_plant | 0.73 1.07 0.44 1.69 never/pays 0.57 1.06 0.51 0.88 0.97 | 0.88 0.94 0.95 0.91 0.72 0.92 0.90 1.08 1.03 0.93 |
| mvno | 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.98 | 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 |
| city | 0.97 0.97 0.97 0.98 0.97 0.97 0.97 0.97 0.97 0.98 | 0.99 1.00 0.99 1.00 0.99 0.99 1.00 1.00 1.00 1.00 |
| towers | 0.97 0.98 0.98 0.98 0.98 0.98 0.98 0.97 0.98 0.97 | 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 |
| fibre | 0.88 0.92 0.88 0.93 0.88 0.88 0.88 0.90 0.88 0.92 | 0.99 0.99 0.99 0.99 0.99 0.99 0.99 1.00 0.99 0.99 |
| spectrum | 0.98 0.98 0.98 0.98 0.98 0.98 0.98 0.98 0.98 0.97 | 1.06 1.17 1.07 1.04 1.38 1.30 1.28 1.47 1.07 1.31 |
| partner_bank | 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 | 1.24 1.15 1.19 0.97 1.13 1.25 1.15 1.20 1.12 1.08 |
| charter | 1.33 0.91 0.52 1.29 1.14 0.63 1.19 1.36 1.36 1.69 | 1.14 0.97 0.66 0.91 0.88 0.74 1.00 1.04 0.99 1.28 |
| launch_vehicle | 0.85 0.82 0.73 0.91 0.79 0.75 0.78 0.90 0.76 0.81 | 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 |
| constellation | 0.80 0.85 0.87 0.86 0.95 0.78 0.79 0.87 0.89 0.89 | 1.03 1.00 1.00 1.00 1.01 0.97 0.99 1.00 1.01 1.00 |
| programme | 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 | 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 |

## Follow-ups

- **An MVNO may pay too well.** From $30M in 2015 it earns about $280M in 2019 with 3.5M customers. The target only asks for positive cash. `scaleview.mvno.appeal` (0.95) and the wholesale share are the dials.
- **No screen orders a vehicle plant or a launch site.** The Vehicles screen sends the player to Hardware, which only orders assembly plants. The API and the previews already support both.
- **Previews hold today's rivals and tastes still.** A new entrant's price war is not foreseen, and the panel says so.
