# M72: A believable world (v8, lane B)

**Goal:** every start year (1995, 2000, 2008, 2010) opens on the world as it was. Companies exist only from their founding, at their real size. The dot-com bust bites. Wages and rivals change over the decades as they did. Negative turns work everywhere. This is playtest 7's second-ranked direction for v8.

**Findings:** `docs/reviews/review-12-consolidated.md` items **21–25** · **Rulings:** 7, 8 · **Depends on:** `m70-done` · **Lane:** B, alongside M71, M71r-A and M71r-B

## Lane

- Its own session, in its **own clone or worktree**, on its own branch from `main`.
- CLAUDE.md §9's decision rules apply. Never widen a band or bound; never re-run a failed check to get green.
- Every playtest bug fixed here first gets a test that reproduces it (ruling 8).
- **No fixed merge order:** the first ready merges first; the others merge `main` and re-run their guards.
- Branch: `m72-world`.
- **Owns:**
  - incumbents' and investors' founding dates and sizes by year (`incumbents.yaml`, `investors.yaml` and their dossiers);
  - entrants (`entrants.yaml`, keyed by name: B14);
  - the capital-markets history (venture appetite and valuations, 1995–2003);
  - wage history (market rates by role and year);
  - the negative-turn fixes in medical, pharma, products and power;
  - `tst/balance/m50c.py`'s tests;
  - the `determinism` job's digest list.
- **Must not edit:** M71's interface files, or M71r-A's people, M&A and harness files.
- Shared: `balance.yaml`, ADR-0013, CHANGELOG (keep both sides).

## Sub-tasks (commit after each)

1. **Who exists when** (item 21, ruling 7):
   - every incumbent has a founding date (sourced), and from 1995 it exists at its start-year size (revenue, staff, cash), or arrives at founding as an entrant;
   - investors likewise;
   - a test lists every company visible in 1995, 2000, 2008 and 2010, and checks each against its founding date and size band.
2. **The bust bites** (item 22): venture appetite, valuations and IPO windows from the dossier. **Test:** the 2000 start's August 2001 offer rate on a 2k-ARR company falls to at most 1 in 4 firms (P12's reproduction), and M50b's bust target holds.
3. **Wages and the long run** (item 23):
   - market rates by role move with history to 2025, then with the economy;
   - incumbents' headcount follows revenue (no SAP with 2 staff in 2026);
   - rivals' leadership in late years makes sense.

   Record readings for 2010, 2019 and 2031.
4. **Negative turns** (item 24):
   - `int | None` for "never" (A15, A37);
   - products' expected features before 2010;
   - the Power screen's month label;
   - stream packing for negative turns made unambiguous in TST's keys (and raised on sim-core for 0.7), with a collision test;
   - entrants keyed by name.
5. **Guards for early starts** (item 25):
   - a nightly test for M50c's §60.8–§60.11 targets, with known-miss rows if any miss;
   - the `determinism` job adds a 1995 and a 2000 start (to 2003) and one month past 2030.
6. **Close-out:**
   - re-play Playtest 7's cards 6 and 7 (2000, 1995, and Cash out) through the interface;
   - re-record fixtures with reasons;
   - CHANGELOG;
   - merge with `Milestone-Tag: m72-done` and confirm the tag.

## Acceptance criteria

- [ ] No company or investor appears before its founding, in any start year; sizes within band.
- [ ] The bust bites on the 2000 and 1995 starts; M50b's and M50c's targets tested nightly.
- [ ] Negative turns correct in every system named.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m72-done`.

## Decisions made

Reece's answers (2026-12-20) to three questions the brief left open: rivals' size **follows revenue**; the bust adds **a traction test while the IPO window is shut**; wages are **one index by role family and year applied to every market rate**, with the guards re-measured afterwards and any miss recorded.

1. **Who exists when (sub-task 1, ruling 7).** Every incumbent has a founding month (`incumbents.yaml founded`, each sourced in `docs/v8-research/m72-world-dossier.md` §1). A game lists only incumbents founded by its first month. Each later one arrives in its founding month (`tst/sim/rivals/arrivals.py`) as a rival with its products on sale, key people, pools and each system's opening capital, in every start year. That covers twelve in a 2010 game (NIO, Xiaomi, Tesla Optimus, Figure AI, Agility, Unitree, UBTech, Eutelsat OneWeb, Amazon Kuiper, Planet Labs, Snap, ByteDance), so a 2010 world opens with 168 established rivals.
2. **Size in each start year.** 24 dossier incumbents carry `early_size`: their start year's share of January 2010's staff and cash (dossier §2), with a floor on the staff ratio. Setup still sizes from the home region's sales, as `main` does: sizing from every region at setup moved 2010 openings and broke M14's M&A tests. From 2010, the pools of incumbents whose costs are 15.1's sizing follow their revenue: `rivals.follow_revenue_share` 0.05 (the gap closes about 5% a month, a 13-month half-life), and `follow_revenue_categories` lists the software, streaming, social and games categories. Without the categories list, system companies (telecoms, carmakers, banks) shed staff and 40 went bankrupt by 2031. The test (`tests/unit/test_m72_world.py`) lists the companies of 1995, 2000, 2008 and 2010, each against its founding date and a 0.5-2x size band.
3. **Investors.** Each investor has a founding month (dossier §3), and `answers_in(turn)` keeps firms out before it. Six 1995-2003 seed and early firms (Band of Angels, Garage, DFJ, Charles River, Mayfield, Battery) stand for that era's market until 2007 (`until_year`). The 2010 sample is unchanged. `group/capital.py` (stake buyers) and `balance/m50.py` (60.3's sheet count) pick only firms founded by the month: two one-line touches in other lanes' files, needed so no founding date leaks in.
4. **The bust (sub-task 2).** The venture climate for December 2000 to June 2004 is re-derived from first-time financings (MoneyTree; `macro_history.yaml`, sourced header). While the IPO window is shut, a seed round on less than `finance.round.bust_seed_gate_arr_cents` ($100,000 of ARR) answers at `heat_seed_bust` 0.5. August 2001 offer rate on a $2k-ARR company over seeds 1-10: 0.2375 (`main` 0.78); with $200k of ARR it is 0.55. March 2000 is still 0.94. A 1995 start gives at most 0.25. Through the interface (seed round opened August 2001, seeds 1-4, 2000 start): `main` gives 10 term sheets, all from firms founded after 2001 (First Round, Union Square, Founders Fund, SV Angel); M72 gives 3 (DFJ, Garage, Band of Angels) at $1.76-1.87M pre-money.
5. **Wages (sub-task 3).** `macro_history.yaml wages` holds five role families (software, sales, marketing, general, industrial; every role in exactly one, checked at load) and their indices at 1995, 2000, 2005, 2010 (=1.0), 2015, 2019, 2022 and 2025. Sources are tagged S (BLS OOH and OEWS for software: $90,530 in 2010, $127,260 in 2022, $135,980 in 2025) or R/D/A. Between anchors the index is linear. After 2025 it grows by GDP growth less `wages.population_growth` (0.005), which is 3.5% a year. `tst/sim/wages.py dated()` returns the game data with the year's bands, rounded to whole $100s. The turn, a player's action and the API's data for a save all read it, so every market rate moves together: offers, raises, rivals' pay and poaching. A 2010 game's bands are unchanged (identity). Dated copies sit in a bounded module memo (256), never on `GameData`.
6. **Readings for 2010, 2019 and 2031** (a 2010 game, seed 1, full integrator, to January 2031). A senior software engineer's mid market rate: $115,000, $136,800 and $212,000 (1995 $73,600; 2025 $172,500). Staff at January 2010 / 2019 / 2031, M72 against `main`:

   | Rival | 2010 | 2019 M72 | 2019 main | 2031 M72 | 2031 main |
   | --- | --- | --- | --- | --- | --- |
   | SAP | 8 | 1,897 | 5 | 30,155 | 4 |
   | Oracle | 751 | 4,781 | 2,524 | 44,395 | 34,459 |
   | Salesforce | 1,637 | 7,386 | 1,701 | 75,622 | 2,349 |
   | IBM | 32 | 277 | 36 | 75,989 | 78 |
   | Microsoft | 378 | 1,492 | 1,950 | 15,421 | 19,960 |
   | Netflix | 2 | 4,970 | 1 | 10,814 | 0 |

   System companies (Verizon, Toyota, JPMorgan) are unchanged. 172 of 180 incumbents are alive in 2031 (`main` 169). 11 incumbents sell AI models in 2031 (`main` 10). No incumbent sells fintech outside its reach (Zynga, Evernote and GitHub no longer do).
7. **Rivals' leadership in late years.** M62's copy reaction (67.4) copies a breakout only in a category related to one the rival already sells (`strategy.copy.related`; b2b_saas, dev_tools, cybersecurity, fintech, consumer_apps and ai_models). That stops "Zynga Fintech". Zynga still reaches AI models through consumer apps (a follow-up).
8. **Negative turns (sub-task 4).** "Never" is `None`: medical designs' `redesign_until` and pharma's `blocked_until`. Migration `0076_m72` turns stored -1 into null. Expected features before 2010 hold at January 2008's. Shown feature scores never fall before the world's first month. Power and car histories carry month labels from the API. Entrants are keyed by name (B14). Streams: a key with a negative turn or part is packed apart from every key from 0, and a 2010 game's draws are unchanged (ADR-0024 amendment, with a collision test). A length-prefixed derivation is raised for sim-core 0.7.
9. **The determinism job (sub-task 5).** `tools/platform_digests.py` adds a 1995 and a 2000 start (M30's full integrator, seed 1) to December 2003, and a 2010 game to January 2031 (one month past 2030), beside M30's runs. Linux and Windows agreed on d4b2820e (run 50579498151; Windows 11 min).
10. **Early starts tested nightly (sub-task 5).** `tests/balance/test_m72_early_starts.py` judges M50b's 60.7 and M50c's 60.11 readings with the known-miss list. An unmeasurable row fails. The campaign rows (reaching the last month) are reported, as M50b decision 14 and M50c decision 17 settled: a scripted founder's bankruptcy is the founder's result, while an exception fails the test. 60.11 T4's slowest month is printed, because turn time is judged alone by `make check-timing`. Readings on seeds 1-10, M72 against `main`:

    | Row | M72 | main | Verdict |
    | --- | --- | --- | --- |
    | 60.7 T1 rivals Jan 2008 | 1.249 | 1.377 (miss) | ok |
    | 60.7 T1 rivals Jan 2010 | 1.159 | 1.150 | ok |
    | 60.7 T2 passive fails | 10/10 | 8/10 | ok |
    | 60.7 T2 sensible survives | 10/10 | 10/10 | ok |
    | 60.7 T2 M51 band | 10/10 | 10/10 | known, M50b.T2.goal |
    | 60.11 T1 rivals Jan 2000 | 2.771 | 2.824 | known, M50c.T1.rivals_2000 |
    | 60.11 T1 rivals Jan 2008 | 1.413 | 1.453 | known, M50c.T1.rivals_2008 |
    | 60.11 T1 rivals Jan 2010 | 1.090 | 1.138 | ok |
    | 60.11 T2 boom raiser | 7/10 | 9/10 | ok (at the edge) |
    | 60.11 T3 lister fails | 1/10 | 0/10 | known, M50c.T3 |
    | 60.11 T4 campaigns | 0/3 (bankrupt 2013-2014) | 0/3 | reported |

    The four rows are new in `known_misses.py`, owned by v8 and bounded at M72's readings. All four are red on `main` too (rule 3); M50b and M50c had carried them with no row. M72 edited `known_misses.py` because the brief asks for these rows.
11. **Replay of Playtest 7 cards 6 and 7 through the API** (`POST /api/saves`, `/rivals`, `/finance/macro`, `/finance/rounds`, `/power`). The 2000 world lists 149 established rivals and none founded later: no Facebook, Zynga, GitHub, Evernote, Atlassian, AWS, Azure or Tesla. Microsoft has 170 staff, Oracle 300 and Apple 630 (2010: 378, 751 and 3,408). IBM has 26 and SAP 8 (2010: 32 and 8). In August 2001 the climate is x0.90, and seed offers are as in decision 4. The 1995 world lists 130 rivals, Netscape among them, and no Salesforce, Amazon or Google. *Cash out before the crash* (January 1998) lists 140 rivals, none anachronistic. The Power screen answers at negative turns with month labels.
12. **M45's dynasty fixture plays seeds 1, 2 and 4** (Reece, 2026-12-20). On M72's world, seed 3's board removes the founder in March 2045 (month 422 of 720), with $248B of cash on $4B a month of revenue: a slow-growth slump holds average confidence at 19-24 against `board.removal_below` 25 for three months. On `main` the same seed dips to 27 in October 2044 and recovers, so it was on a knife-edge already. Seed 4 plays all 720 months on `main` (1,367 s) and on M72 (1,142 s). The board rule, the family script and M45's seeds are outside M72's keys; tuning wages to save one seed would fit the game to the test.
13. **Fixtures re-recorded** (intentional result changes: wages, arrivals, investors, follow-revenue and the bust change games from their first months, and decision 14's two script fixes move the scripted games): golden snapshots, M30's state cache, M32's history, M37's pre-2040 reference and M45's dynasty digests (weekly 50751235201, `record-fixture`, on 5505a8ad, main with M71r-A and M71 merged in), M50b's and M50c's identity digests, M55's consumer-apps digests and M28's history (local, on the same merge). See CHANGELOG.
14. **Two balance scripts lacked what a sensible player does (rule 2).** M62's `place_undercut` copied the largest cost leader's core product; in M72's world that is a devices maker on seeds 3 and 6, and the scripted founder, with no factory, went bankrupt by April 2026 (`GameOverError`). It now copies a software product only, which is what `main` picks on all ten seeds. The sensible player's talks (`tst/balance/sensible.py`) priced asks and market value on 2010's bands while pay follows the year's, so M68's 68.9 T5 talks gap read 0.13-0.145. They now read the year's bands, as the game does: 0.038-0.048 on M72 (nightly 50680812546). No game code changed for either.
15. **The nightly on M72 (50680812546 on c115048f) against `main`'s (50608015677 on 07f9f5c0's code), seeds 1-10, with seeds 11-40 where the branch is red:**

    | Guard | M72 | main | Seeds 11-40 (M72 / main) | Settled |
    | --- | --- | --- | --- | --- |
    | M70.T2 weak scout's top pick below the median (>= 30%) | 23% | 34% | 16% / 21% | known row, v8, bound 0.066 |
    | M24.T3 blitzscale top trait reckless/ruthless (>= 6/10) | 4 | 6 | 12/30 / 15/30 | within M71's reopened row (1 of 10, bound 5.0) |
    | M26.T2 known founders' survival over blind (>= 1.3x) | 0.93x | 1.31x | 1.17x / 1.26x | known row, v8, bound 0.371 |
    | M14b T4 bold steady runs with a rivalry (5-9 of 10) | 10 | 9 | 25/30 / 27/30 (both in band) | seed variance (rule 4) |
    | M50.T2.rounds crisis rounds per attempt (>= 40% fewer) | -52% (score 0.922) | -33% (0.733) | 0.617 / 0.732 (both within the bound) | seed variance (rule 4); row unchanged |
    | M50.T2.failures short-runway failures (>= 2x) | 0.29x | 0x | | known, within its bound (score 2.0) |
    | M13b.T5 (>= 7/10) | 6/10 | 6/10 | | red on `main` (rule 3) |
    | Hidden harness, `Hidden.public_reservation` | red | green | | held for M71r-A (Reece, 2026-12-20); decision 16 |

    The first three move with M72's world and have both sides missing on seeds 11-40. Reece's wage ruling (index all, re-tune, record what misses) records them as rows bounded at M72's reading, owned by v8. M70's and M26's tests now judge that target against the known-miss list and keep their other targets strict. M24.T3 was closed by M68. M72 reopened it at 4 of 10 (bound 2.0), then M71 merged first with its own row at 1 of 10 (bound 5.0, P20's fix), so M72 keeps M71's row and drops its own. `test_m72_rows` pins M72's six rows. The M14b and M50 rows are left red and recorded here. Rule 4 forbids a new row, and their bounds are never widened. `known_misses.py` and `tst/balance/` are M71r-A's lane: M72 adds rows and fixes two scripts there by the brief's and Reece's rulings, and edits nothing else.
16. **The hidden harness after M71r-A merged** (Reece, 2026-12-21). On the merge, M71r-A's reworked harness passes every immediate check, but three arms fail its next-month check. The harness jumps its save to December 2026 (`LATE`) with pay at its first month's bands. With the year's wages, its staff are about 1.5x underpaid, the `underpaid` trigger fires, and hidden values decide that month's public pay events. `CareerRecord.ambitions[b]` decides whether an employee asks for a raise. `Relationship.start` moves morale through the monthly drift (16.7), and so which underpaid event the director picks. `RevealRecord.offset` moves the month's narrowed range, and with it a prompt's list of shown strengths (as `Person.skills`). No hidden value is written into any text. Paying the planted staff the year's rate was tried and rejected: other people events then fire, decided by ambitions and `Relationship.value`/`start`. Reece chose to list the three arms in `OUTCOMES` with their reasons (`tests/hidden/harness.py`). Their immediate checks stay strict, and `OUTCOMES` still fails an arm that changes nothing. Local `pytest tests/hidden`: 102 passed.
17. **After M71r-A and M71 merged** (branch nightly 50757073177 on 0930108d against main's 50757132399 on 082ea249, which is green). Three guards that pass on `main` miss on the merge, and Reece settled them as rows (2026-12-21). M8 support reads 1.0765x (`main` 1.086x; >= 1.08): new row M8.support, bound 0.0035. M11 T2 net reads 1.0979x (`main` 1.12x; >= 1.10): new row M11.T2, bound 0.0021. M27.T1 reads 1.4710x (`main` 1.227x; 0.85-1.2x), confirmed by a local run: M71r-A's row moves from 1.228x to this reading, bound 0.2711. M8's and M11's tests judge that target and keep their others strict; seeds 11-40 were not read for these three. M72's own M50c.T3 row reads 0 of 10 listers failing on the merge (1 of 10 before; `main` 0 of 10) and is bounded there (6.0). M71 reopened M24.T3 at 1 of 10 (P20's fix), so M72 keeps M71's row and drops its own (decision 15). M50.T2.rounds reads as in decision 15 (-52%, rule 4). `check`, `e2e` and `determinism` are green on 0930108d, and the hidden harness passes 102 of 102 locally on each merge.

## Follow-ups

- `holiday.py`'s `max(end.turn - 1, 0)` assumes turns from 0 (M71's file; a 1995 or 2000 holiday that ends before 2010 clamps).
- sim-core 0.7: a length-prefixed stream derivation that new starts opt into (ADR-0024 amendment).
- Staff for system and mixed companies (Cisco, YouTube, Tencent Media) do not follow revenue. SAP and IBM open a 2010 game with 8 and 32 staff (home-region sizing) and grow only from 2010.
- Regional wage indices (the index is North America's, applied to every region's multiplier).
- Verify the R-tagged wage anchors against BLS series for sales, marketing and industrial roles.
- Renamed and merged companies keep their later names in early starts (their former names are not modelled).
- Product prices are nominal 2010 dollars across the decades; wages now move, prices do not.
- Zynga reaches AI models through consumer apps; narrow `strategy.copy.related` if that reads wrong.
- *Cash out before the crash*: Fundraising shows "ARR $0" in a scenario's first month because there is no month-end record yet (`fundraising.arr_cents`; a scenario start in any year).
- No news story marks the March 2000 crash or the 2001 bust; the climate moves silently.
- The hidden harness's base save keeps its first month's pay after jumping to 2026, so the base month fires pay events (decision 16). A base save built by play to `LATE`, or a quieter base month, would let those three arms leave `OUTCOMES`.
- M70.T2 and M26.T2 rows (and M24.T3's 4 of 10 before M71): the next balance pass should find which part of M72's world moves each (decision 15).
