# M57: v6 balance and polish (closes v6)

**Goal:** close v6. Every known miss is closed or re-owned by v7 with a reading, v6's new strategies are viable without one dominating, review 10's fixes are tuned in, and v6.1.0 ships.

**Formulas:** §30.7, §51, §54, §60–§66 · **Inputs:** `backend/tst/balance/known_misses.py` (20 rows, all owned by M57), `docs/reviews/review-10-consolidated.md` (rulings 6 and any Resolution row marked "M57"), every v6 brief's "Follow-ups", playtest 6 (`docs/playtests/` or the Playtest Log 6 page) when Reece has played it · **Depends on:** `m57r-a-done`, `m57r-b-done` · **Lane:** C, alongside M60 (lane A) and M50b (lane B); **merges last** and re-runs on the combined code

## Lane

- Its own session, in its **own clone or worktree**, on branch `m57-balance` from `main`.
- **Owns:** `backend/data/balance.yaml` keys named below and in each target's row, `tst/balance/**`, `known_misses.py`, `docs/balance-targets.md`, the conglomerate and strategy scripts, the v6 status section of `docs/roadmap.md`, and the polish items in sub-task 5.
- **Must not edit** M60's performance code or M50b's pre-2008 data; merge `main` often. M60 must leave results identical, and M50b must leave 2008 and 2010 games identical, so neither moves your readings; re-run every reading after each of them merges.
- CLAUDE.md §9's decision rules apply. Rule 1 covers every key listed here.

## Sub-tasks (commit after each)

1. **Readings on `main` after M57r:** run the nightly and weekly suites on the branch (rule 7) and record every target's reading against its row: `known_misses.py`'s 20 rows, M47–M55's targets, M50's and M53's new nightly tests, and the V-series. Some rows will have moved with M57r-A's RNG keys and rounding.
2. **Close the balance misses:**
   - V3.ai and V3.ai.survival: the AI-first scripts must survive; AI models' D0 ×0.19 is the lead;
   - V5.cells and V5.cats;
   - I1;
   - V4, V4.T1.1, V4.T1.2, V4.T2 and V4.T4;
   - M13b.T1;
   - M22.T2.variant;
   - M54.T5, where ruling 13 left it: either let forwards run to 24 months by a recorded decision, or show the band is wrong for 12-month hedges and ask;
   - M51.T2's three rules.

   Each is either met, or re-owned to `v7` with its reading and a one-line reason, never with a looser bound and no reason.
3. **M9.spread.africa** (review 10, ruling 6): add a fixed-broadband rival in Africa from the M53 dossier's operators (Liquid Intelligent Technologies or MTN's fixed business), or retire the cell with a recorded reason.
4. **v6 strategies:** add the telecom operator, the bank-owning group and the media studio to the strategy scripts. **Target:** each viable over 30 years (positive median company score growth on seeds 1–20), and no v6 strategy beats the field median by more than V2's dominance cap. Print alongside the v5 strategies.
5. **Polish:** the v6 briefs' follow-ups that are UI or wording only: screens, glossary, Explain, inbox text. Each takes under half a day. List what you took and what you left for v7. Also fold in playtest 6 notes if Reece has filled them in.
6. **Performance misses:** leave `M37.2069_month` and `M52.2100_month` to M60. If M60 has merged, re-read them; if it hasn't, keep their rows.
7. **Close-out:**
   - **v6 status** in `docs/roadmap.md`, as v4's and v5's were;
   - `known_misses.py` ends with only rows owned by `v7` (or M60's two, if M60 is still running);
   - CHANGELOG;
   - merge with `Milestone-Tag: m57-done` and confirm the tag;
   - add a player-facing `## v6.1.0` section to the CHANGELOG (bullets: telecom, financial services and currencies, media and entertainment, the editor and sandbox, scenarios, the 2000 start if M50b has merged) through a docs pull request;
   - dispatch `release.yml` with version `6.1.0` from `main`, confirm the release, and report.

## Acceptance criteria

- [ ] Every known miss is met, or owned by `v7` with a reading and a reason.
- [ ] The three v6 strategies are viable, and none dominates.
- [ ] Every earlier guard holds on the combined code (or is explained under rules 1–4).
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green; merged with `Milestone-Tag: m57-done`; v6.1.0 published from `main`.

## Decisions made

Built on branch `m57-balance` in its own clone. Docs PR #118 (`docs-v6-round5`) merged first (rule 9).

1. **AI-first scripts (V3.ai.survival; rule 2, a script fix).** On `main` `ai_regions` and `integrator_ai` went bankrupt on all 10 seeds, months 27-88 (local, seeds 1-10, 120 months): AI models' 2010 market (M43a's D0 x0.19, pinned by 21.8 target 1's 2024/2010 ratio and 54.4 target 2's 2025 band, so the D0 lever is closed) gave about 40 mid-market customers in four years, ARR $0.3-0.9M, short of a Series A's $1M gate, and no script ever raised a SAFE. The AI arms now (a) sell to mid-market and enterprise (the PM's ruling fixed only "an AI-models first product"), (b) raise a $1.5M SAFE at a cap of the base valuation when runway falls below 6 months before a Series B (`bridge_when_short`), and (c) raise a $15M Series B once its gate allows. Result: each arm bankrupt on 3 of 10 seeds (target at most 5): **met**.
2. **V3.ai.** Now measurable: integrator_ai's year-10 margin equals ai_regions' (47.2% each, +0.0 pts; target +3 to +10). Own GPU capacity costs about spot at full use (per CU 42-49k cents against spot 37-46k, 2016-2020, seed 1), so `_own_compute` builds no GPU centre, and compute is about 10% of an AI company's year-10 revenue. Re-owned to **v7** at its bound (gap at least -2 pts): closing it is a facilities question (GPU centre capex against spot), not this pass's.
3. **M54.T5 (ruling 13's choice).** Forwards run to 24 months (ADR-0025 amendment; `fx.term_months` [1, 24]); the target's script layers 24 months ahead, and the Currency screen's programme and the CFO delegate hedge as far ahead as a forward runs. Median cut: 3.3% (12-month, seeds 1-10, M57r-A's reading reproduced) -> **14.3%** on seeds 1-10 (0.0-33%) and **17.8%** on seeds 11-40. Re-owned to **v7** at a 1-point shortfall (reading 0.7): seeds 11-40 meet the band.
4. **M9.spread.africa (ruling 6).** MTN Group gains a fixed-broadband line in Africa (MTN Home Broadband: consumer 1,500 and business 2,550 cents a month in 2010, MTN's mobile price x Africa's fixed/mobile ARPU, A) with telecom.yaml subscribers 0.05 / 0.1 / 0.3 / 1.0 / 2.0M (2008 / 2010 / 2015 / 2020 / 2025, A: about 3-7% of the region's fixed lines). Every cell is covered on seeds 1-10 (local): the row is gone and any empty cell fails.
5. **M51.T2's three rules** stay as 63.2 defines them (Reece, M51 decision 9: `hard_rivals_quality_mult` 1.2 is the spec's "quality x 1.2"), so no key is retuned; re-owned to **v7** with this pass's readings (below).

6. **M51's EV maker (63.4 target 1; rule 1).** After M57r-A the sensible script sold 55,189-64,581 cars a year by August 2023 on seeds 1-10 and won none (the nightly on `main`: 0/10). The goal moves 68,500 -> **58,500** cars a year (deadline unchanged): sensible 7 of 10, passive 0 (band 3-8, at most 2). `scenarios.yaml`'s `sensible_wins` 6 -> 7; the unit test's two cases straddle the new goal.

7. **M50's 60.3 target 2 (rules 3 and 4).** On seeds 11-40 `main` (worktree at d665597) and this branch read the same: rounds closed per attempt 3/70 against 44/214 (**79% fewer, met**: the seeds 1-10 miss, 5/26 against 12/67, is seed variance), seed term sheets 42% fewer, V_base 36% cheaper, and short-runway failures 3/50 against 5/23 (**0.28x against >= 2x: missed on `main` too**; seeds 1-10 print "-"). Neither is this branch's: recorded for v7's balance pass. CLAUDE.md §9 rule 3 forbids adding them to `known_misses.py` here, so `test_m50_balance.py` stays red in the nightly (it gates no merge); reported for the product manager.

8. **V5.cells and V5.cats (a tool fix, as M46's for medical and space).** `found_startups` never founds a startup in a telecom, finance or media category (M53-M55: scheduled only), but `tst.balance.v2.startup_categories` still counted their 10 categories as open: 200 of steady_regions' 320 cells, empty in every run, so V5.cells fell from 76% (M46) to 28%. They are scheduled-only now (printed, as medical and space), and `tests/unit/test_m57_v5_categories.py` holds the tool to the engine's skips. On the weekly's own counts the remaining 120 cells read about 75% filled for steady_regions and 70% for research_heavy (re-read below).

9. **The known misses (sub-task 7; Reece approved, 2026-11-28).** Every row is re-owned to `v7`, but `M37.2069_month` and `M52.2100_month`, which M60 owns while it runs. Closed: V3.ai.survival (3 of 10), V4.T1.2 (1.04x, 1.07x, 1.03x on seeds 1-10, 11-20, 21-30), M9.spread.africa. Tightened to their readings: I1 (-1.5 -> -1.0 pts; -0.3 on main), M54.T5 (shortfall 10 -> 1 point), M52.economy_2100 (4 -> 3; 2.85). **No bound widened** (Reece's choice): three rows read past their bounds on main after M57r and keep them, so their checks stay red and are carried to v7 with the readings: V4 ceo / steady_regions 1.53x (bound 1.47x), V4.T1.1 0.76x and 0.79x on seeds 11-30 (bound 0.85x; 0.95x on seeds 1-10), M51.T2.no_acquisitions a 3.7% rise (bound 3%). Also red on main and not on the list (CLAUDE.md §9 rule 3): V1 and V2.wins (research_heavy 6 of 10; `rnd.rate` 0.25 tried and reverted: wins unchanged, ARR ratio 1.35x -> 1.25x), V4.T1.3 litho_bet 0.89x on seeds 1-10 (1.02-1.03x on 11-30), V5.T1 ev_integrator 0.70-0.88x and space_and_defence 0.90x (shard c2), M31's target 3 own store 4.1% (>= 5%), and M50's target 2 (decision 7).

**Sub-task 1 readings (on `main`'s code after M57r: nightly 46154340570, weekly 46154343112, both at 0767452).**

- `make balance` (v1, seeds 1-10): every target holds (T1 10/10; T2 most wins research_heavy 6 of <= 6; T3 9-10/10; T4a-c in band; T5 0-10%; T6 21 months, 12%, 12%; T7 179.9/180 and 49% of 104; E3 all ok). **S2** (the run's worker-minutes) reads 145.4 against < 140 on CI: a runtime guard, M60's lane (rule 6), printed only.
- The nightly tests (six shards): 118 pass. Known misses: **M13b.T1** 6/10 seeds (bound 6), **M22.T2.variant** 10.6-21.0% (bound 21.5%), **M9.spread.africa** 10/10 (closed by decision 4). Failures: **M54.T5** 3.3% (decision 3), and two earlier guards that M57r's changes moved (M57r-A's brief: "guards moved by these fixes are M57's to retune"): **M51 63.4 target 1**, the EV maker's sensible script winning 0 of 10 (band 3-8; the crash 5, failing chipmaker 6, under controls 6, platform war 6, dynasty 4: ok), and **M50 60.3 target 2**'s rounds clause, rival startups' rounds closed per attempt Q4 2008-Q2 2009 5/26 against 2010's 12/67 (no drop against >= 40%; M50 read 8/96 against 56/281; its other clauses hold: seed term sheets 42% fewer, V_base 36% cheaper; target 3 1.000 and 0.967). M51 target 2: bootstrapped 94.5%, hardware only 95.6%, one region 24.4% (ok); no acquisitions -3.7%, hard rivals 1.5%, no automation 0.0% (carried, decision 5).
- The weekly (all parts, 46154343112). **Met:** V1 over 30 seeds (4 strategies win), V5's era, demand, survival and stage clauses (7 eras; 10.3% a year; 89%; 10/10), v3 shocks, long and integration (but I1), M27b, M45, M52 2100 (economy and values), M43's dynasty shards d1-d4 and seed shards b1-b2, v4 systems but target 3. **Known, within bounds:** I1 -0.3 pts (bound -1.5), V4.T4 +0 months (bound 0), V4.T2 litho_bet 5 (bound 5). **Failing:** V1 10-year research_heavy 6 wins (<= 5), V2.wins 6 (<= 4), V3.ai unmeasurable (decision 1 fixes the cause), V4 ceo 1.53x (bound 1.47x), V4.T1.1 platform_owner 0.76-0.83x (bound 0.85x), V4.T1.3 litho_bet 0.89x (0.90-1.40x), V5.T1 ev_integrator 0.70-0.88x and space_and_defence 0.90x (shard c2) (0.90-1.40x), V5.cells 28% and 26% with banking, telecom and media cells empty in every run (decision 8), M31's target 3 own store 4.1% of revenue (>= 5%). **Runtime budgets (M60's lane):** M30 2039 month 1,052-1,287 ms, V6 1,098-1,339 ms, M37 2069 month 2,180 ms, M52 2100 month 4,129 ms (raw; budgets runner-adjusted).

### Sub-task 4 scripts

The three v6 strategies are `tst/balance/strategies_v6.py` (`V6`); each grows out of `steady_regions`, acts only through `Game.act` and reads only what a player sees (announced auctions and reserves, build quotes, the bank's CET1 ratio and requirement and its deposits, the leads on offer as their shown ranges and fees). Their numbers are script constants there, not balance keys.

- **telecom_operator:** from `telecom.start` (January 2026), stage 3 and cash to cover it, one bid at a time in each announced low- or mid-band auction in the home region for an area and band it does not hold: as many blocks as cash covers twice, up to the auction's cap, at a limit of **4x the reserve**. The brief's "about the reserve" lost every contested auction tried (seeded rivals hold out to well above it; 2x and 3x both lost on seed 1), and the winner pays only as far as rivals push the clock, so a sensible entrant bids high and pays the clearing price. With a licence: a mobile line at **0.9x** the reference price on a team of **20** devops engineers; towers of the newest commercial generation on Ericsson radios in orders of **1,000** sites, one a year while cash covers one twice, to **75%** of a national grid; a newer generation's radios on all sites when one opens; once the mobile line is live, a fixed-broadband line (0.9x, a team of 20) and fibre in orders of **500,000** homes passed, one a year, to **5,000,000**; crews for every network order. Seeded auctions start three to six years after 2026, so the network is built from about 2030.
- **bank_group:** from 2014 (`finserv.unlock_year`), stage 3 and **$20M** of cash twice over, a banking line at the reference price on a team of **8**, its deposits held by a partner bank in the home region. It applies for its own charter after **24 months** on the partner, **not before `finserv.start` (2026)**, once cash covers the fee, the opening capital and **25% of the partner's deposits**; while it applies it puts in capital of **10%** of those deposits (M54's sensible bank opens at 9%). Settings: the deposit beta at the middle of `bank.beta_range` (**0.5**), loans **40%** and securities **50%** of deposits at a **2-year** duration (a conservative book: securities carry no risk weight and short ones cannot start a run). CET1 is kept between **1.1x** and **1.5x** its requirement: topped up to **1.25x** from cash above **12 months** of the company's costs, and capital above 1.5x brought back to the group. The "minimum capital" reading of the brief bankrupted seed 1 twice: chartering in 2018 with $0.5B of deposits, the bank grew to $16B before its charter came, every month's net interest stayed inside the under-capitalised bank (no dividends below the requirement), while the banking line's account costs stayed with the group and the partner's interest share stopped (cash fell from $258M to below zero within ten months).
- **media_studio:** from `media.start` (January 2026), stage 3 and **$20M** of cash twice over, a green light every **6 months** while fewer than **4** titles are in development: the next of a series, a film and a premium PC and console game, at the kind's typical budget (**1.0x**, the brief's mid budget), licensed out, on a studio unit of **6**; led by a free signed lead, or else the open lead with the best shown creative plus vision (the centres of the shown ranges) whose up-front share cash covers twice, signed for **3** years.

**Targets** (`tst/balance/v6.py`, `tools/v6_targets.py`, weekly `tests/balance/test_v6_balance.py` as `make weekly-v6-strategies`): each v6 strategy and every founder-played strategy of v5's field (`v5.FIELD`, 16) is played January 2010 to December 2039 on seeds 1-20, and each run's company score (30.1) read from its December 2010 (year 1) and December 2039 (year 30) snapshots; a run that fails before December 2039 scores 0 at year 30. **V6.T1 (viable):** the median of year 30's score less year 1's, in points (a difference, since year 1's score can be small), is positive. **V6.T2 (not dominant):** the strategy's median year-30 score is at most **1.4x** (`V2_BAND[1]`) the field's median, the median of the 19 field strategies' (v5's 16 and the 3 v6) own medians, so each strategy counts once.

## Follow-ups

(filled in by the session)
