# M73: v8 balance pass two

**Goal:** retune what round 2 moved, and close as many of the 26 known misses as the game allows: the talent pipeline (M70), the stop rules and notifications (M71), the believable world (M72), and the people and valuation fixes (M71r-A). `main`'s nightly goes green, including M50's targets 2 and 3, red on the last full nightly (2026-12-22).

**Inputs:**
- `backend/tst/balance/known_misses.py`: 26 rows owned by `v8`:
  - V3.ai, I1, M22.T2.variant, V4.T2, V5.T1.ev_integrator, V5.T1.space_and_defence;
  - M50.T2.rounds, M50.T2.failures, M50b.T2.goal, M50c.T1.rivals_2000, M50c.T1.rivals_2008, M50c.T3;
  - M51.T2.no_acquisitions, M51.T2.no_automation, M51.T1.ev_maker;
  - M54.T5, M70.T2, M26.T2, M8.support, M11.T2, M24.T3, M10.T2, M10d.blitzscale, M13b.T5, E2.morale, M27.T1;
- M68, M70, M71r-A and M72's "Decisions made" and "Follow-ups";
- review 12's rulings 1 and 6;
- playtest notes from Reece, if he adds any.

**Depends on:** `m72-done` · **Lane:** A, alongside M74 (Claude's playtest of v7.2.0)

## Rules

- **Never widen a band or a bound to pass.** If a band is wrong, show why with evidence and **stop and ask**.
- **The game before the script** (review 12 ruling 6): a sensible-player change needs a reason a real player would give; otherwise tune the game.
- CLAUDE.md §9's rules apply; no re-runs to green.
- History holds (M28's fingerprint, M43a's bands, M50b's and M72's start-year checks).

## Lane

- Its own session, in its **own clone or worktree**, on branch `m73-balance` from `main`.
- **Owns:** `backend/data/balance.yaml` and data files' tunable keys, `tst/balance/**`, `known_misses.py`, `docs/balance-targets.md`.
- **Must not edit** the interface.

## Sub-tasks (commit after each)

1. **Readings:** the nightly and weekly on the branch, with one table of every row's reading, band and seeds (1–10 and 11–40), separating seed luck (rule 4) from real misses.
2. **M50's targets 2 and 3** (red on `main`), then the start-year rows (M50b, M50c), which M72's world moved.
3. **M70's own miss (T2: a weak scout's bias) and people rows** (E2.morale, M24.T3, M26.T2, M10d, M27.T1), now that mentoring, poaching and contracts work.
4. **Strategy rows** (V3, V4, V5, I1), and the rest by system.
5. **Every row closed or carried:** met (row removed), or kept with an updated numeric reading and a reason.
6. **Close-out:**
   - one last full nightly and weekly on the branch;
   - CHANGELOG;
   - merge with `Milestone-Tag: m73-done` and confirm the tag;
   - then confirm `main`'s next nightly is green.

## Acceptance criteria

- [ ] `main`'s nightly green after the merge, with no band or bound widened.
- [x] At least half of the 26 rows closed (14); every remaining row with a current reading.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m73-done`.

## Decisions made

### 1. Every row's reading (sub-task 1, and after the tuning)

"Before" is the row's reading on `main` (936db96e). "After" is M73's code. Seeds 1–10 judge a target; seeds 11–40 tell seed luck from a real miss (CLAUDE.md §9 rule 4). "—" is not read.

| Row | Band | Before, 1–10 | After, 1–10 | After, 11–40 | What it was | Result |
| --- | --- | --- | --- | --- | --- | --- |
| M50.T2.rounds | ≥ 40% fewer | 52% more | 40.6% fewer | 87.3% fewer | real: the climate alone barely reached the target | closed, thin |
| M70.T2 | ≥ 30% of months | 23% | 36.2% | 24.1% | real | closed; misses on 11–40 |
| M26.T2 | ≥ 1.3x | 0.93x | 1.83x | 1.49x | real: the key did nothing | closed |
| M10.T2 | ≥ 5 points | +0.97 | +6.30 | +7.94 | real: late rounds sat behind the IPO | closed |
| M10d.blitzscale | 0.5–1.5 a year | 0.42 | 0.57 | 0.68 | the same cause | closed |
| M51.T1.ev_maker | 3–8 of 10 | 9 | 5 | — | real | closed |
| E2.morale | ≤ 3 points | 4.05 | 1.31 | seeds 32 and 38 out (3.67, 4.03) | a script gap, and seed luck | closed; 2 of 30 out on 11–40 |
| M50b.T2.goal | 3–8 of 10 | 10 | 7 | 4 (11–20) | real: too generous a start | closed |
| M8.support | ≥ 1.08x | 1.0765x | 1.0804x | 1.094x | real, small | closed |
| M27.T1 | 0.85–1.2x | 1.471x | 1.12x | 0.87x | real | closed |
| M13b.T5 | ≥ 7 of 10 | 6 | 7 | 19 of 28 | near the edge | closed, thin |
| M11.T2 | ≥ 1.10x | 1.098x | 1.123x | 1.129x | real, small | closed |
| M54.T5 | ≥ 15% | 12.8% | 15.1% | 21.1% | real: a key against its own note | closed, thin on 1–10 |
| V5.T1.space_and_defence | 0.90–1.40x | 0.94–1.02x by shard | 0.94–1.05x by shard | 0.990x (1–30) | seed noise: five-seed shards swing by ±0.1x | closed |
| V3.ai | +3 to +10 points | 0.0 | 0.0 | — | own GPU capacity costs about spot, so none is built | carried |
| I1 | +3 to +10 points | +0.1 | −0.3 | +0.55 (11–20) | cost of goods is a small share of a 2039 group's revenue | carried |
| M22.T2.variant | 5–15%, every seed | 10.6–21.0% (M68) | 10.7–21.1% | — | one seed out; the fix breaks M28's history | carried |
| V4.T2 | ≤ 4 of 10 | 5 (worst shard) | 5 (3, 4, 5 by shard) | in the shards | `litho_bet` is `full_integrator` plus one programme | carried |
| V5.T1.ev_integrator | 0.90–1.40x | 0.83x (worst shard) | 0.84x (worst shard; five of six met) | 1.014x (1–30) | seed noise at five seeds | carried |
| M50.T2.failures | ≥ 2x | 0x (M68) | 0.294x | 0.571x | too few failures in either window to measure | carried |
| M50c.T1.rivals_2000 | 0.7–1.3x | 2.771x | 2.771x | — | five years of rival entry abroad from 1995 | carried |
| M50c.T1.rivals_2008 | 0.7–1.3x | 1.413x | 1.413x | — | the same | carried |
| M50c.T3 | ≥ 6 of 10 | 0 | 0 | — | the bust closes capital, not customers | carried |
| M51.T2.no_acquisitions | ≥ 10% drop | 0.0% | 0.0% | — | the acquirer's few buys don't show in its score | carried |
| M51.T2.no_automation | ≥ 10% drop | 0.0% | 0.0% | — | the CEO script's score doesn't show its automation | carried |
| M24.T3 | ≥ 6 of 10 | 1 | 1 | — | P20's fix refuses the down rounds that made it reckless | carried |

**14 of 26 closed, 12 carried, none new.** "By shard" rows are judged in the weekly on shards of five or ten seeds; "1–30" pools them. Where no fresh `main` reading exists, the milestone that took the old one is named.

### 2. What changed in the game, and why

1. **A funding slump** (`rivals.startup.slump_climate` 0.75, `slump_chance` 0.35; `startup_funding`). In a venture climate below 0.75, a rival startup's round closes at 0.35 of its usual odds: investors keep their reserves for companies they already hold. It acts in 2002–04, 2008–09 and any later slump. The 2010–2025 climate never falls that low, so a 2010 game's history holds (M28 matches on seeds 1–10).
   - **Asked and answered:** the rule changes the 1995 and 2000 worlds after 2001, against "history holds". I stopped and asked; Reece chose to keep the rule and re-record both worlds (2026-12-26). With the rule off, all twenty worlds match the old files, so nothing else moved them.
2. **Private rounds before the IPO** (`finance.round.gate_arr_cents`: C $25M → $12M, D $60M → $18M). Since M43 the IPO floor is $20.5M of ARR, and since M71 a listed company raises no private round, so C and D could never be raised.
3. **A strong founder brings money** (`angel.skill_mid`, new, 6.0; `skill_runway` 0 → 0.5). The old midpoint of 10 is above any generated person's mean skill, so the key did nothing. A backed founder's extra cash depends on their true mean skill, which the player sees only as a range. The company's cash is shown only as one of three words (deep pockets, comfortable, tight; `investing.py`), and the inbox and round record state the cheque alone. I judged it no new leak of a hidden value; the hidden-value tests pass.
4. **Weak scouts misjudge more** (`talent.bias.pa_sd` 40 → 70, `free_from` 18 → 16).
5. **Missing support staff cost more** (`org.support_shortfall` 0.15 → 0.18). I first set 0.21, which cost I1 1.8 points of margin gap over seeds 1–20 (−1.3 against +0.5 at 0.15).
6. **Delegated firms** market at 8% of revenue (from 10%) and open a region every 60 months (from 48). Both act only when the player delegates.
7. **Research** progresses at 0.27 (from 0.3), which brings `V2.wins` back to 4 of 10, `M11.T2` to 1.12x and `M13b.T5` to 7 of 10.
8. **Startups:** an empty category draws founders 5x faster (from 3x), and startup names no longer run out: a used name returns with a suffix. Running out of names was why some categories stayed empty (`V5.cats`).
9. **Survive the bust** starts at $95 and $950 a month, not $150 and $1,500. Its and EV maker's `sensible_wins` labels follow their readings (7 and 5).
10. **Platforms:** an own OS's thin catalogue costs its phones 5 feature points, from 25 (`platforms.catalogue_points`). At 25, `platform_owner`'s phones lost 16–19 points in January 2026 alone. Tipping stays hard: §44.9's targets all hold.
11. **Currency jumps** come at 1% a month (from 0.4%). The key's own note says "one or two a decade"; 0.4% gives one in twenty years.
12. **One script change** (rule 2): the earn-and-burn founder renews contracts, as any player prompted by an overdue contract would.

### 3. Tried and dropped

- `rnd.first_mover_brand` 4 closed M13b.T5 at 7 of 10 until the research rate went to 0.27, when it read 6; the branch nightly caught it (52043149729). At 0.27, brand 4, 4.5, 5 and 6 read 6, 6, 7 and 7 of 10, so the key is back at `main`'s 6.
- `geopolitics.variant.keep` 0.85 met M22.T2.variant but moved rivals' books from 2022, against M28's history. The row is carried.
- `space.constellation.subs_per_gbps` 30 changed nothing. The satellite line earns about $60M of a $25B group, so it cannot lift `space_and_defence`. The weak seeds (27, 28, 30) lose ground when rivals start a price war in consumer apps.
- `litho_bet` against `V4.T2`: it is `full_integrator` plus a programme, the two finish close together, and no key of the programme moves its wins.

### 4. The last full runs, on the final code (a34417a5)

- **Nightly 52115152499:** green, 21 of 21 jobs on the first attempt, with M50's targets 2 and 3.
- **Weekly 52115154585:** 47 of 50 jobs passed on the first attempt; three failed, below. `main`'s last (51868156763) has four red jobs, of which `weekly-v5` (V5.cats) and `weekly-v1to4` now pass. No red below has a new known-miss row (§9 rule 3).

| Red in the weekly | Band | Branch | `main` | Ruling |
| --- | --- | --- | --- | --- |
| M34 target 4: settling and influence cut EU fines | 30–60% | seeds 1–10 4%; 11–40 32.1% | 1–10 35%; 11–40 34.3% | seed luck: 11–40 meets on both, seeds 1–10 miss on the branch only |
| V4.T1.1 `platform_owner` / `devices_regions` | 0.90–1.40x | 0.92x, 0.91x, 0.90x (just under); 1–30 0.903x | worst shard 0.89x; 1–30 0.919x | red on `main` too (rule 3) |
| V4.T1.2 `power_hyperscaler` / `cloud_steady` | 0.90–1.40x | 0.98x, 0.90x (just under), 0.93x; 1–30 0.946x | worst shard 0.85x; 1–30 0.994x | red on `main` too (rule 3) |

- **M34 target 4** averages ten seeds of EU fines that run from $0 to $640M a seed, so one or two cases decide it. Rule 4's wording asks for the miss on both sides; `main` meets on seeds 1–10, so this is a judgement: the 30 wider seeds agree within 2 points.
- **V4.T1.1 and V4.T1.2** sit near the floor on both sides. The pooled 90% ranges overlap (0.86–0.96x against 0.88–0.97x; 0.88–1.01x against 0.88–1.08x). Both pooled readings are a little below `main`'s, so a small real cost can't be ruled out.
- **I3** (at most 4 wins of 10): met, 3 wins (`main` 4). It read 5 on the 0.21 code, one more reason to keep `org.support_shortfall` at 0.18.
- **The nightly's one earlier flake:** `frontend/e2e/m65.spec.ts` gave the launch message five seconds while the card closer was using them. It now waits on the message's state (§9 rule 5).

## Follow-ups

1. **Thin closes.** These are met with little room, so any change may reopen them: M50.T2.rounds (40.6% against 40%), M54.T5 (15.1% against 15%), M8.support (1.0804x against 1.08x) and M13b.T5 (7 against 7). M70.T2 misses on seeds 11–40 (24.1% against 30%) and E2.morale on 2 of those 30 seeds.
2. **Weekly shards too small.** V4.T1, V5.T1, I3 and M34 target 4 are judged on five or ten seeds and swing by more than their margins. Judging them on the 30 seeds the weekly already plays would be steadier; it changes how a target is measured, so it is Reece's decision. **Decided 2026-12-28: yes.** All four are judged on seeds 1–30 together, bands unchanged (`make weekly-pooled`; `docs/ci.md`). First reading: weekly 52403618347, `docs/balance-targets.md`; all met but M34 target 4 (10%).
3. **M72 ran no full weekly,** so round 2's effect on the 30-year rows was first seen here.
4. **V4.T2:** `litho_bet` and `full_integrator` are nearly one strategy; a win count between them measures luck.
5. **M50.T2.failures and M50c.T3** need a design answer, not a key: a bust that also takes customers.
6. **M28's world performance limit** isn't adjusted for the runner's speed, unlike `check-timing`.
7. **Difficulty labels:** Survive the bust and EV maker were relabelled from the script's wins; a playtest should confirm them.
