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

(filled in by the session)

## Follow-ups

(filled in by the session)
