# M70: The talent pipeline (v8, Football Manager depth)

**Goal:** finding and growing people becomes a game of its own, as scouting and the youth academy are in Football Manager. A **scouting network** watches people over time and narrows their hidden ratings; **universities** feed a stream of prospects through partnerships, internships and graduate intakes; **training** raises your own staff's skills as an alternative to hiring. Good scouts, good partnerships and good mentors (M63) find and make the stars a chequebook can't buy.

**Builds on:**
- hiring's channels (`network`, `job_post`, `recruiter`, `poach`; formulas §7, §15.6, §29.5);
- revealed ranges (formulas §4, ADR-0007, stream `reveal`: a stranger's potential half-width is 66 CA points; each action removes a share scaled by the actor's judgement);
- people's growth (§6) and potential;
- M63's mentoring and ambitions (§68);
- M62's poaching appetite;
- the regions and countries data.

**Depends on:** `m68-done` · **Lane:** A, alongside M69 (Claude's playtest) and review 12 (read-only)

## Reece's decisions

- v8 leans toward Football Manager depth (his standing preference: "that is what makes FM fun"; PM default, 2026-12-18, pending playtest 7). This milestone is the part that is low-risk whatever the playtest finds.
- Defaults below for everything else.

## Design (defaults; write formulas §69 from this as sub-task 1)

### 1. The scouting network

- **Scouts** are people in a new role (`talent_scout`, beside `recruiter`) with attributes that matter: **judgement** (how much one look narrows a range, and how often it's wrong), **network** (how many people they can find), and **specialism** (skill families they read best). Each is assigned to **regions** and, optionally, **skill families**.
- **Assignments:** a scout watches a region and family and, each month, **finds** people there: employed people at rivals, freelancers, students and graduates. Found people enter the **talent pool** (a shortlist screen), with ranges as wide as a stranger's.
- **Watching:** a shortlisted person can be **watched** by a scout for months. Each month removes `scout.watch_strength` × judgement factor of each range's half-width (formulas §4's model). Potential narrows slowest, and attributes in the scout's specialism fastest. A weak scout's reports carry a **bias**: a seeded offset drawn once per (scout, person), stream `talent`, that the player can't see. That means a scout can be confidently wrong, and two scouts' reports can disagree.
- **Reports** show the range, the scout's confidence and a one-line recommendation (templated, never LLM), with the scout's name, so the player learns whom to trust.
- **Cost:** scouts' salaries plus a travel budget by region; watching costs scout time (each scout watches up to `scout.capacity` people).
- **Rivals scout too:** M62's strategies set a scouting appetite. A rival may shortlist the same person, and a contested prospect is a race (offers through the contract talks, §68).

### 2. Universities as the academy

- **Universities** from data (`universities.yaml`, about 40 real ones by region, each with a **strength** by skill family and a **prestige** that sets graduates' potential distribution: Stanford, MIT, Carnegie Mellon, Berkeley, Tsinghua, IIT Bombay, ETH Zürich, Cambridge, Toronto, Waterloo, KAIST, the Technion and others; strengths tagged with sources, as earlier dossiers were).
- **Partnerships** (yearly fee): a research grant raises the university's goodwill and the player's visibility; a careers partnership gives first look at each year's graduating class (found automatically, with narrower starting ranges).
- **Internships:** the player takes interns each summer, with a cap by office size and partnership. An intern works for three months at low pay; their ranges narrow as an employee's do, and they grow by the usual rules. At the end the player can offer a **graduate place** for next year. Interns who had a good summer (morale, mentor, project) accept more often.
- **The graduate intake:** each September, accepted graduates join as juniors. Their potential follows the university's distribution, and the best become the stars of the 2030s. This is the youth academy.
- **Reputation:** a company that develops people well (graduates who grew, promotions, low turnover) gains an **employer reputation** by region. It raises acceptance from graduates and scouts' finds, and falls with layoffs and broken promises (§68).

### 3. Training

- **Courses** (by skill family and level, with a cost and a duration in months) raise skills toward potential, faster than on-the-job growth, while taking a share of the person's time.
- **A training budget** per department, which the area's delegate (§40) can spend automatically under its money limit.
- **A training facility** (late game, a facility kind) lowers course costs and raises their effect for the whole group.
- Training interacts with ambitions (§68): people with the `learning` ambition gain morale from it; people with `money` or `title` ambitions don't.

### 4. What stays hidden (CLAUDE.md §8)

True attributes, potential, scouts' biases and rivals' shortlists never reach the API or a prompt. The player sees ranges, confidence and recommendations only. Every new hidden field is marked with `hidden_field()` and covered by M67r-B's **generic harness** automatically; add the new fields' arms and check they can fail.

### 5. Stream

`talent` (80):
- `(0, scout id, person id)`: a scout's bias, drawn once;
- `(1, scout id, month)`: finds;
- `(2, university key, year)`: a graduating class;
- `(3, company id, person id, month)`: an intern's or graduate's decision;
- `(4, company id, month)`: rivals' scouting.

Keyed by stable ids and keys (review 10 ruling 3), with the ADR-0013 row.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m70-talent` from `main`.
- **Owns:**
  - new `tst/sim/talent/` (scouts, the pool, watching, universities, internships, intake, reputation, training);
  - `universities.yaml` and its dossier (`docs/v8-research/universities-dossier.md`);
  - the `talent_scout` role and the training facility kind;
  - the Talent screens (on M64's components: Scouting, Shortlist, Universities, Training, under the People group);
  - formulas §69, `tst/balance/m70.py`.
- **Shared:** `roles.yaml`, `balance.yaml`, `regions.yaml`, ADR-0013, CHANGELOG (keep both sides).
- CLAUDE.md §9's decision rules apply; no re-runs to green.

## Sub-tasks (commit after each)

1. **Formulas §69, data and research:** the universities dossier (en.wikipedia.org and the universities' own pages where reachable, each value tagged S/R/A); `talent.*` keys; stream `talent`; migration; data dictionary.
2. **Scouts and the talent pool:** the role, assignments, finds, watching, biased reports. **Tests:** ranges narrow as specified; a biased scout's centre is off by the bias; a seeded test.
3. **Universities, partnerships, internships and the graduate intake.**
4. **Employer reputation.**
5. **Training:** courses, budgets, the delegate and the facility.
6. **Rivals:** scouting appetite by strategy (M62), contested prospects, and poaching of the player's best graduates.
7. **Screens and hidden values:**
   - Scouting (assignments and reports);
   - Shortlist (compare ranges, watch, approach);
   - Universities (partnerships, interns, intake);
   - Training;
   - M29 unlocks and M65's first-unlock cards for each;
   - glossary entries and Explain.

   The generic harness covers every new hidden field (show it fails on a planted leak).
8. **Targets** (formulas §69.7, printed):
   - **scouting pays:** a player with a good scout (judgement 15 or more) watching for six months hires people whose true potential is at least 15% higher on median than a player hiring by job posts at the same salaries (seeds 1–10);
   - **bias bites:** a weak scout's top recommendation is wrong (true potential below the pool's median) at least 30% of the time;
   - **the academy grows stars:** with a top-tier partnership from 2012, at least 2 of the player's top 10 people by 2025 are its own graduates on at least 6 of 10 seeds;
   - **training is a real alternative:** a sensible training budget closes at least half the skill gap that hiring a senior would, at lower cost, for a department of 10;
   - **no strategy breaks:** V1–V5's bands and every earlier guard hold (rules 1–4);
   - **turn time** stays under 1,000 ms a month to 2100.
9. **Close-out:**
   - **Playwright:** assign a scout and see a range narrow over three months; take an intern and offer a graduate place; book a course;
   - a practice save `pt-talent`;
   - CHANGELOG, README index row;
   - merge with `Milestone-Tag: m70-done` and confirm the tag.

## Acceptance criteria

- [ ] No true attribute, potential, bias or rival shortlist reaches the API or a prompt; the generic harness covers every new field and fails on a planted leak.
- [ ] §69.7's targets printed and met; every earlier guard holds, or is explained under rules 1–4.
- [ ] Old saves load (new state defaults to empty), and 2010 games without the new systems are otherwise unchanged before the first scout, partnership or course.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m70-done`.

## Decisions made

1. **Stream `talent` is 81** (80 is M62's `strategy_guess`), drawn only through `tst/sim/talent/draws.py`; ADR-0013's table. The `talent_scout` role is appended to roles.yaml, so no earlier draw moves.
2. **When it runs (69.8):** the talent month runs at the end of phase 8 only while the company holds a pipeline record. Proof that a 2010 game without it is unchanged: golden snapshots unchanged, and M30's nine games, M50b's eight and M50c's six with the new `talent` field left out of the digest equal the old fixtures in every month (M30 checked over 360 months on integrator/1, research_heavy/2 and full_integrator/3; M50b and M50c over all their jobs, below). The recorded digests change only because `talent` is a recorded state field, as M63's `careers` did: re-recorded, reason in CHANGELOG.
3. **Rivals' scouting rates were per rival without the rival count** (about 190 eligible): `talent.rivals.shortlist` 0.04 -> 0.002 and `graduate_poach` 0.02 -> 0.001 (rule 1). Before, every prospect had 6-16 rival shortlists within two months and was signed away almost at once.
4. **Target 1, Reece's ruling (2026-12-19).** On the formulas as first written, target 1 could not be met by any `talent.*` key: scout finds were generated exactly as job-post candidates, and a job post shows about 12 candidates of a role and level on the shelf (with M9's city talent bonus) against a scout's 1-3 finds a month. Readings, seeds 1-10, target 1 / target 2: built keys -14.6% / 38%; 3 finds a month -12.2% / 30%; plus watch 0.4 and 6 slots -6.2% / 26%; 6 finds a month, watch 0.5, 10 slots +3.4% / 4%; each find the true best of 6 +2.4%, of 20 +7.4% / 22%. Asked, Reece chose both: **(a)** 69.2: a generated find is the best of `talent.find.looks` people by the scout's own read (true potential + `N(0, pa_sd x w(j))`); **(b)** 69.10: the job-post player fills each seat from the first batch holding a candidate of that role and level (best displayed potential after an interview), not the best of six months' shelf.
5. **Target 1-2 tuning (rule 1),** before -> after: `talent.find.looks` (new) 10; `find.base` 1.0 -> 2.0; `find.rival_share` 0.3 -> 0.15 (rivals' employees are not looked over, and capped the median); `scout.capacity` 4 -> 6; `watch.strength` 0.25 -> 0.4; `watch.potential` 0.6 -> 0.8 (still the slowest for a judgement-15+ scout: 0.8 x 1.0 against skills' 1.0 x 0.875+); `bias.pa_sd` 30 -> 40. The sweep (seeds 1-10, target 1 / target 2): looks 5 +1.1% / 38%; looks 10 +14.1% / 32%; looks 12 +8.3% / 34%; looks 15 with 6 slots +9.6% / 36%; looks 20 +8.4% / 30%; looks 10, find 3 a month +11.4% / 20%; with watch 0.4 and 6 slots +13.2% / 38%; with rival share 0.15 +16.2% / 30%; with rival share 0.2 +12.2% / 40%; with bias 50 +14.1% / 30%; with potential 0.8 (chosen) +17.3% / 34%. The median of about 28 hires moves several points with any change of draws. **Seeds 11-20 on the chosen keys read +12.4% / 11.4%** (both below their bars): recorded as information (69.10 judges seeds 1-10) and as a follow-up for the next balance milestone.
6. **The targets script (`tst/balance/m70.py`)** plays the steady script and forks it, a fork playing months without the script. T1-T2: the scout is planted (senior, judgement 16 or 5) and assigned to the founder's region, technical family; the player shortlists every find, keeps the scout watching to capacity (newest unreported first) and drops a watched person after 2 months unless among the 3 best reports; the 3 best report midpoints are the hires, compared seat by seat (same role and level) with the job-post player's. T2 counts each month from the second. A planted scout can be poached (an approach they don't tell of can't be countered): seed 10's was, in month 2, and it stays in the reading. T3: a careers partnership with the region's top-prestige university from January 2012; interns each May (best displayed potentials), places to the 4 best graduates each summer and to every intern in their last month; **an academy develops its own: every own graduate on staff is kept on advanced courses in their role's family** (without it, seed 1's graduates were still juniors at CA 74-134 in 2025 against a top 10 of 162+). T4: the department is the first 10 non-founder staff, topped up with planted mid software engineers when the company is smaller (seed 2 had fewer than 10 in January 2013); the delegate's rule spends $60,000 over 12 months; the measure is the department's summed true CA over the untrained fork against what one senior (mean of 5 generated) adds in place of its weakest member, at that senior's salary premium for a year.
7. **Unlocks (M29) 44-47 at stage 2 or first use** (Scouting: stage 2 or a scout on staff; Shortlist: a scout or a pool entry; Universities: stage 2, a partnership or an intern; Training: stage 2, a course or a budget), so no screen waits on an action only it offers. M65 cards for each.
8. **Screens are tabs of the Recruitment destination** (Hiring, Scouting, Shortlist, Universities, Training), so M64's map keeps its 30 destinations; inbox link kinds `shortlist`, `universities`, `training`.
9. **API names:** `capacity` is a forbidden key in `tests/integration/test_api.py`, so the scout's is `watch_limit` and a centre's `places`; schema classes are `TalentScreenOut`, `TalentScoutOut`, `ScoutReportOut`, `TrainingUnitOut` (the plain names exist in the OpenAPI). Explain metric `training_spend` (course fees from the books).
10. **Hidden harness:** the plant has a scout watching three freelancers (one prospect was signed by a rival in the base month, leaving the report arms without an instance), an own graduate and rivals' shortlists; every new hidden field is an arm and `rival shortlists` an entity arm; a planted leak of a report's bias or of the shortlists fails it.
11. **Practice save `pt-talent`** is stage 3 (M23c's fixture test checks a CTO, and executive seats open at stage 3); the talent systems open at stage 2 either way. The spec's time in `frontend/e2e/durations.json` is the local reading (126 s) until a nightly measures it.
12. **Rule 3:** `tests/unit/test_m29_unlocks.py` run alone fails `test_a_new_game_shows_only_the_stage_one_screens` on a circular import (`tst.sim.fx.cfo` -> `fx.actions` -> `tst.sim.actions`); clean `main` fails the same ("1 failed, 7 passed", worktree at origin/main). It passes in the suite (another module imports `tst.sim.actions` first). Not this milestone's; follow-up.

13. **Targets' readings** (`python -m tst.balance.m70`, seeds 1-10, final keys): 1. +17% median true potential over 28 hires (at least +15%); 2. 34% of 47 months (at least 30%); 3. 9 of 10 seeds (in the top 10 / employed: 2/20, 4/21, 5/24, 4/23, 4/31, 8/25, 4/27, 3/25, 6/26, 0/29); 4. 1.15 of a senior's gain, $600,000 of courses over 10 seeds against $6,439,155 of senior premiums. 5 and 6: the nightly and `make check-timing`, below.
14. **Identity proof (decision 2):** with `talent` skipped, M50b's eight jobs (2008 and 2010, full_integrator and research_heavy, seeds 1-2; 120 months each, 21 for 2010/research_heavy/2) and M50c's six (2000; 28-120 months) equal the old fixtures in every month; then re-recorded with `talent` included.

15. **Target 5 and rule 3:** the nightly on the branch (run 50524288926, a3d8f83; M70's own targets test passed in it) fails three earlier guards, each with exactly `main`'s reading in `main`'s nightly (run 50470449949, 2df3c38, the same engine as 47e366d):

    | Guard | `main` (2df3c38) | `m70-talent` (a3d8f83) |
    | --- | --- | --- |
    | M10 target 2, debt saves dilution | 4.92 (at least 5) | 4.92 |
    | M13b.T5 (§27.5) | 6/10 seeds | 6/10 seeds |
    | M27 §40.10 targets (`test_40_10_targets`) | 1.3562086180098394 (at most 1.2) | 1.3562086180098394 |

    Not M70's (rule 3); owned by the next v8 balance pass, not added to `known_misses.py`. The nightly's two `durations (check)` failures were the three tests fixed in 4937e10 (the run predates it).
16. **Local e2e:** `make e2e` here passed 214, with m34 (b) (a page crash while `make check` ran beside it and the container ran out of memory) and m65 (b) (passes alone) failing under load, and m7c (e) reading 1186 px against 1153 on this container's fonts on clean `main` too; CI's `e2e` (four shards) is green on c0b0f97.

## Follow-ups

- **Target 2's seed sensitivity** (the next balance milestone): on the chosen keys the weak scout's wrong rate is 34% on seeds 1-10 but 11.4% on seeds 11-20, and target 1's lift 17.3% against 12.4%. The rate is taken over a handful of months and finds per seed, so one seed's pool moves it by several points; 69.10 judges seeds 1-10, but a 40-seed reading would steady it.
- **Three inherited nightly misses** (decision 15): M10 target 2, M13b.T5 and M27 §40.10, red on `main`'s nightly too, for the next v8 balance pass.
- **A find has no city:** a scout's generated find carries the assignment's region but no city, so M9's hub talent bonus that job posts get does not reach scouting. Worth a look when cities gain more weight.
- **`tests/unit/test_m29_unlocks.py` run alone** hits a circular import (`tst.sim.fx.cfo` -> `fx.actions` -> `tst.sim.actions`), on `main` too (rule 3); it passes inside the suite. A small import-order fix for whichever milestone next touches FX.
- **`m70.spec.ts`'s duration** in `frontend/e2e/durations.json` is a local reading; the next nightly's measurement should replace it.
- **Planted scouts can be poached** in the targets script (seed 10's was, in month 2), because poaching is offer-to-salary and an untold approach can't be countered. A loyalty or contract mechanic for scouts would be a design question for Reece, not a key.
