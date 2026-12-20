# M50c: The 1995 start (lane B)

**Goal:** the player can found the company in **January 1995**: before Google, before broadband, in the year of Windows 95 and Netscape's IPO. They play through the dot-com boom into the bust that the 2000 start begins at the top of. A 2000, 2008 or 2010 game is unchanged.

**Formulas:** §60 (extend it as §60.8–§60.11 for 1995) · **ADRs:** 0024 (start years; offered only when every system's data covers them) · **Precedents:** M50 (2008) and M50b (2000: `docs/tasks/M50b-the-2000-start.md`, `docs/v6-research/start-2000-dossier.md`) · **Depends on:** `m67-done` · **Lane:** B, alongside M68 (lane A) and review 12.

## Defaults for 1995 (product manager, 2026-12-12)

1. **History, not hindsight:**
   - the web is new (Netscape's IPO, August 1995; Amazon launches July 1995; eBay September 1995; Yahoo incorporated March 1995; Google founded September 1998);
   - mobile phones are voice (no smartphones until BlackBerry's email devices from 1999);
   - dial-up, not broadband;
   - PCs and enterprise software are the big markets;
   - there is no cloud, social network or e-book category until its era opens.

   Categories open at their dates as eras, as M50b did.
2. **The boom:** venture funding and IPO windows rise from 1995 to the March 2000 peak (§11.8, §16), then M50b's bust takes over. A 1995 start's capital is cheap and getting cheaper; the danger is staying public on a business that can't survive 2001.
3. **Rivals at their 1995 values, among others:**
   - Microsoft (Windows 95, August 1995; *US v. Microsoft* filed May 1998), Intel, IBM, Oracle, Sun, Novell, Netscape (bought by AOL, March 1999), AOL, Compaq, Dell, Gateway, HP, Apple (near its low: Jobs returns in 1997, the iMac in 1998), Motorola, Nokia, Ericsson, Lucent (spun off 1996), Nortel and Cisco;
   - entrants at their founding dates: Yahoo, Amazon, eBay, Google (1998), PayPal (1998), Salesforce (1999);
   - exits at their real dates (Netscape into AOL, Compaq into HP in 2002, and M50b's later exits).
4. **Telecom:** the US Telecommunications Act (February 1996); 2G GSM spreading; the first spectrum auctions (the US PCS auctions from December 1994).
5. **Chips:** process nodes 350 nm (1995), 250 nm (1997), 180 nm (1999); commodity and power prices extended back from M50b's sources.
6. **Currencies (ADR-0025):** before the euro (January 1999), Europe's basket uses the Deutsche Mark, French franc and pound by the euro's conversion weights; then M50b's series continue.
7. **Founder:** fifteen years younger at the 2010 mark than a 2010 founder of the same age; family and succession (§45) begin earlier. A 1995 dynasty game still ends in December 2069, or continues in sandbox.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m50c-start-1995` from `main`.
- **Owns:**
  - every data series' 1995–1999 years;
  - `START_YEARS` and `HISTORY_START_YEAR`;
  - the 1995 eras and entrants, and the start-year code;
  - `docs/v6-research/start-1995-dossier.md` (new), formulas §60.8–§60.11;
  - `tst/balance/m50c.py` (new), its practice save and its scenario.
- **Shared files** with M68 (`balance.yaml`, `incumbents.yaml`, `eras.yaml`): keep both sides on a merge.
- **Guard:** 2000, 2008 and 2010 games identical to `main` (state cache, golden snapshots, M50's and M50b's fixtures).
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

1. **Research dossier:** every series' 1995–1999 values with sources, tagged S/D/R/A as M50b's was (en.wikipedia.org and FRED's public series where reachable; record what couldn't be checked). It covers:
   - rivals' 1995 revenue, employees and cash;
   - market sizes for every category open in 1995;
   - the NASDAQ path and venture funding by year;
   - macro, commodities, power, process nodes, currencies (pre-euro) and regulation.
2. **Data and the loader:** every series back to January 1995 (the loader rejects gaps); categories with open dates; `START_YEARS` gains 1995.
3. **The boom in capital markets,** joining M50b's bust without a seam at January 2000. **Test:** a 1995 game's January 2000 state is continuous with its December 1999 (no jump in any series).
4. **Rivals, exits and entrants,** with M28's history fingerprint recorded for 1995–2009 on seeds 1–10.
5. **The start and its scenario:**
   - "The web arrives, 1995" on the new-game screen;
   - the guided first year (M65's cards) with 1995's categories;
   - an M51 scenario, "Cash out before the crash": take the company public before March 2000 and still be solvent in December 2002, tuned with M51's method.
6. **Targets** (§60.8–§60.11, printed):
   - history holds (1995–2009 rivals and markets within their bands);
   - the boom lifts (a sensible script raises at rising valuations to 2000 on at least 7 of 10 seeds);
   - the bust bites (a script that lists in 1999 on a loss-making plan fails by 2003 on at least 6 of 10 seeds);
   - a 1995 campaign runs to December 2024 on seeds 1–3 with no error and every month under 1,000 ms;
   - 2000, 2008 and 2010 games unchanged.
7. **Close-out:**
   - **Playwright:** start a 1995 game and advance into 1996;
   - a practice save `pt-1995` with `tools/e2e_m50c_save.py`;
   - CHANGELOG, data dictionary, README index row;
   - merge with `Milestone-Tag: m50c-done` and confirm the tag.

## Acceptance criteria

- [ ] Every series covers 1995–2009 with a cited source; the loader rejects gaps.
- [ ] 2000, 2008 and 2010 games identical to `main`.
- [ ] §60's 1995 targets printed and met, or carried with a recorded decision.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m50c-done`.

## Decisions made

Readings (`uv run python -m tst.balance.m50c --report`, seeds 1-10; T4 alone, one game at a time):

| Target (§60.11) | Reading | Band | Result |
|---|---|---|---|
| 1 category sizes, January 2000 / 2008 / 2010 | 1.000x / 1.000x / 1.000x | 0.7-1.3x | ok |
| 1 named rivals' customers, January 2000 | 2.824x | 0.7-1.3x | **carried** (decision 12) |
| 1 named rivals' customers, January 2008 | 1.453x | 0.7-1.3x | **carried** (decision 12) |
| 1 named rivals' customers, January 2010 | 1.138x | 0.7-1.3x | ok |
| 2 the boom raiser's rounds rise to March 2000 | 9/10 | >= 7/10 | ok (seed 2: its B priced below its A) |
| 3 the loss-making lister fails by December 2002 | 0/10 | >= 6/10 | **carried** (decision 13) |
| 4 1995 campaigns to December 2024, no error | no error on any run; seed 1 to December 2024, seeds 2 and 3 bankrupt (May 1998, February 2003) | 3/3 | **reported** (decision 17) |
| 4 the slowest month, ms | 988 (seed 1, alone on a 4-CPU cloud container) | < 1000 | ok |
| 5 2000, 2008 and 2010 games unchanged | identical | identical | ok (decision 14) |

1. **The floor gains 2000** (`history_floor_year`): a read at or after January 2000 sees nothing dated before it, so 2000, 2008 and 2010 games read what they read on `main`. `START_YEARS = (1995, 2000, 2008, 2010)`; code that took `START_YEARS[1]` to mean 2008 now names `START_2008` (products, rivals and finserv setup).
2. **The boom is the venture climate,** (NASDAQ Composite / 758)^0.35 by month from FRED's NASDAQCOM (1.00 in January 1995, 1.75 in December 1999), joining M50b's capped 1.8 in January 2000 with a step smaller than the boom's largest month. The exponent is the one that makes the join seamless; the unit test reads every macro and currency series across the join.
3. **Europe before the euro:** Deutsche Mark, French franc and pound weighted 0.485 / 0.306 / 0.209 (their shares of the euro's conversion basket among the three), scaled to join January 1999's euro; the policy rate weights Germany and France 0.613 / 0.387.
4. **Process nodes 350/250/180 nm are not added:** `nodes.yaml` starts at 65 nm as generation 0 and older nodes would renumber every generation, which needs code (the same cause as M50b's 180-90 nm follow-up). Foundry capacity and equipment do go back to 1995.
5. **Rivals the brief names but not added:** Novell, Gateway, Lucent, Nortel and Amazon (no category in the game for each one's business, or each would need a new company and products in every later start's share check); Netscape is added as the 1995 world's own company (`history_only`, `world_before: 2000`, exits into AOL in March 1999); Compaq's 2002 exit stays as M50b has it. Yahoo!, eBay, Cisco PIX, Kaspersky, Google Search, QQ, Salesforce (March 1999, the Sales Cloud's first sale; the brief's 1999) and PayPal (October 1999) take `launched` at their real months and join empty. Entrants: VeriSign, Excite, Inktomi, Ask Jeeves and E-Loan, appended to `entrants.yaml` (the list index is the stored `rival_key`, `(1, i)`, so earlier entrants keep theirs; the `entrants` stream is keyed by `text_key(name)` since M67r-A, not the index; corrected by M71r-B, review 12 R12-34).
6. **The loader's share check is per start year:** with Netscape in 1995's consumer apps, the old all-products sum passed 100%; it now sums each segment over the products a game begun that year starts with (`on_sale_at_start`).
7. **B2B software opens in March 1999** in a 1995 world (new era `hosted_software`, Salesforce's month); a 2000 world has it from its first month as before. The guided first year's launch card names the categories open in the start month.
8. **The 1995 scripts start in developer tools** (`WEB_FIRST`), not b2b_saas, which is closed until 1999 (the steady scripts went bankrupt in 1995 building a product they could not launch).
9. **Cash out before the crash** (January 1998, a funded spin-out at stage 3, developer tools): a new goal kind `listed_solvent` (`GoalSpec.by`: listed by the end of February 2000, cash at least zero at the deadline, December 2002; judged only at the end). Tuned with M51's method (sensible / passive wins on seeds 1-10): cash $10M with the small team and 1,500 SMB customers 8/0; cash $6M 8; 1,300 customers 6; doubled team with 1,300 8; **doubled team (40 mid and 10 senior engineers, 5 PMs, 20 sales, 8 AEs, 10 marketers, 2 finance) with 1,150 SMB, 230 mid-market and 30 enterprise customers: 7/0** (kept: losing money at the start, so the IPO is the point; `sensible_wins: 7`). The editor's `start_years` widen to [1995, 2030] so it accepts the 1998 start.
10. **Achievements:** the scenario's win achievement takes the count to 51; M25's bound becomes 50 plus one for each historical scenario beyond M51's twelve, rather than dropping the achievement.
11. **The founder:** the brief says "fifteen years younger at the 2010 mark"; the code (unchanged: age is set at the start month) makes a 1995 founder fifteen years *older* at 2010 than a 2010 founder of the same starting age, which is the brief's evident meaning. §60.10 says it that way.
12. **Target 1's named rivals at January 2000 and 2008 are carried** (2.82x and 1.45x; January 2010 1.14x in band; category sizes exact). Per rival on seed 1 at January 2000, a 1995 world over a 2000 world: Fiserv 173x (778,396 customers against 4,495: five years of rival entry into consumer and SMB segments abroad from its 1995 position), Kaspersky 20x, Salesforce 16.8x, Foxconn 9x, Pegatron 7.4x, Tencent 6.8x, Supermicro 4.8x, PayPal 2.4x, Check Point 2.3x, HPE 2.2x, Intel 1.3x; Symantec, Dell and McAfee 0.7-1.0x; Infosys 0.2x. It is the rivals' entry dynamics over five years from small positions (M50b's decision 13 for eight years from 2000), not a 1995 key: lowering a 1995 `early_scale` widens the unserved share they enter. Owned by v8's balance pass with M68 (the rivals' keys are M57's/M68's).
13. **Target 3 is carried** (0/10): the lister lists in 1999 with $67M-$358M of cash and its revenue keeps growing through 2001-2002, because the engine's bust (§60.5) closes capital, not customers. Burning faster until it fails would tune the measurement, not the game. Owned by v8's balance pass: the bust should bite demand in internet categories.
14. **2000, 2008 and 2010 games unchanged:** M50c's identity fixture (2000 games, 120 months, seeds 1-3) was recorded on `main` (9b79e27) before any change and matches; M50b's 2008/2010 fixture, the golden snapshots and M30's state cache are unchanged and untouched.
15. **The roadmap fix on `docs-v8-round1`:** PR #143 failed `test_known_misses.py::test_owners_are_unmerged_milestones` (v8 unknown); I pushed a docs-only commit (a290d7b) adding round 1's table to `docs/roadmap.md`, its checks went green, and it merged as 8664ebe.
16. **M28's history fingerprint for 1995** is recorded in `tests/fixtures/m50c_history_1995.json` (seeds 1-10, 1995-2009) and checked nightly with M28's comparison.
17. **Target 4 is reported, as M50b's target 3 was (its decision 14).** No run errored. The campaign founder is M50b's (steady, cutting when short) with a developer-tools first product (decision 8): seed 1 plays to December 2024 (slowest month 988 ms, one game at a time); seeds 2 and 3 go bankrupt in May 1998 and February 2003, a founder's result. The boom founder (`boom_sensible`, the first choice) errored on no seed either, over seeds 1-6, but none of its games reached 2024 (seed 1 founder removed May 2008; seeds 2, 3, 4, 5 and 6 bankrupt May 1998, February 2003, July 2010, May 2011 and September 1999; slowest month alone 709 ms).
18. **The local e2e run** (`make e2e`, all 215 tests serially on a 4-CPU cloud container, 1.6 h): 212 passed. M51's spec found "Cash out before the crash" as a second "The crash" row; its locator now matches the row's own title (`/^The crash/`), which is no looser. Three failed: M14 (d) and M65 (b) pass alone on this branch (11 of 12 in their files); M7c (e) (statements 1,186 px wide against 1,153) fails the same way on `main` 8664ebe in this container (1,189 px) and passes in CI on `main`, so it is this container's fonts, not M50c (rule 3). CI's e2e on the pull request is the gate.

## Follow-ups

- The rivals' 1995 positions and entry pace so a 1995 world arrives at 2000 within band (decision 12).
- A bust that bites revenue (internet advertising and consumer apps) so a loss-making 1999 listing fails (decision 13).
- Process nodes before 65 nm (decision 4), with M50b's 180-90 nm.
- Novell, Gateway, Lucent, Nortel and Amazon as 1995 companies when their categories exist (decision 5).
- The 1995 series marked "could not check" in the dossier (MoneyTree quarters, ITU, SIPRI, IFR, OICA regional tables, USGS prices other than copper, nickel and tin).
