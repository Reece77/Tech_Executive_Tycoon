# Review 12 (read-only)

**Scope:** `git log 2ddd9935..main`, reviewed at `main` = `2df3c38`. Its code is the same as v7.1.0 (`47e366d9`); the three merges since then change docs only. The milestones in scope:

- M67r-A, M67r-B, M59b, M60c, M66, M67, M68 and M50c, with each brief in `docs/tasks/`;
- the v7.0.0 and v7.1.0 release notes, and their `release` workflow runs.

**Method:**

- I read every milestone brief, `docs/reviews/review-11-consolidated.md`, the ADR index and CLAUDE.md §2, §7, §8 and §9.
- I ran paired-state checks on the generic harness's own planted save (`tests/hidden/harness.py`): first every arm with a large step, then arms the harness doesn't have.
- I planted leaks against the harness.
- I played a 1995 game warm and cold, under different hash seeds.
- I read the CI and nightly logs through the API.

The scripts are in `docs/reviews/review-12-scripts/`, and their README says how to run each.

**Severity:**

- **P1:** breaks a save, determinism, exact money or a hidden value.
- **P2:** wrong behaviour a player would see, or a guard that can't fail.
- **P3:** code health.

**Status:**

- **Reproduced:** a script or run showed it.
- **Read:** confirmed by reading the code path.
- **Plausible:** one step not traced.

**Headline.** I found no P1.

- **Hidden values:**
  - Varying every hidden field the harness lists, by a large step, moves nothing on screen except the reveals the design intends: a creative lead's ranges, the poaching offer band, and a talk's public side.
  - A candidate's potential and skills, three hidden tags and the untold approach move nothing either.
- **Money:** acquisitions can no longer create cash or negative goodwill, and payroll slices sum to the salary exactly.
- **Determinism:** Linux and Windows agree on every push to `main`, and my 1995 game was identical warm, cold and under different hash seeds.

The weak point is the generic harness itself. It is green, but it can't fail on three whole classes of leak:

- a value written at month end (R12-01);
- a value that reaches the screen rounded (R12-02);
- anything on a route, action or meeting the planted save doesn't reach (R12-03).

Review 11's #5 and #7 were the first and second kinds. Two review 11 items are also still open:

- the scheduled nightly still reads success when it skips (#21), and `main`'s nightly has been red since M68;
- ruling 6's leave multiplier was never applied (#38).

## Findings

| Id | Sev | File:line | Failure scenario | Suggested fix | Status |
| --- | --- | --- | --- | --- | --- |
| R12-01 | P2 | `backend/tests/hidden/harness.py:40` (the docstring says "the comparison is immediate"); `build_base` at :226 | The harness plays its one month **before** it varies anything, then compares the two copies at once. A hidden value written into a month-end record therefore reads the same in both copies, and the harness can't see it. Such records are inbox lines, morale reasons, the timeline, texts and event bodies. `monthend.py` plants an inbox line that prints person a's true potential: it appears on `/inbox`, `/overview` and `/history/timeline`, yet varying the potential leaves **every surface identical** (`differences: []`). Review 11's #5 (stored `ambition:<kind>` reasons) and #7 (a one-to-one's exact morale change in the inbox) were both this kind of leak. | Add a month-end mode. For each arm, vary the field **before** the base month in two copies and play the month in both. Then compare every month-end record that has a template, reason key or text, allowing only an explicit list of outcome fields to move (counts and amounts that hidden values legitimately drive). | Reproduced |
| R12-02 | P2 | `harness.py:482` (`vary`: a 0.1% step); `tests/hidden/test_harness.py:90` | Each arm moves its field by 0.1%, so any leak that goes through rounding, a band or a label passes. `plant.py` adds a route returning `round(potential / 10)`: the harness step finds only the exact-leak route, while a +30 step finds both. The same blind spot is live in real code. `Hidden.public_reservation`, a marked field, flows straight into a talk's shown range (`negotiation/engine.py:236`): a large step moves Madison Smith's renewal range from $106,000–$142,000 to $232,000–$268,000, yet the arm is green at 0.1%. (That field is the public projection, so this is not a leak; it shows the harness can't fail on such a path.) | Give each arm a second, large step that crosses a display edge (±10%, ±1 scale point). Move the observers' reveal offsets with it, as `_vary_trait` already does. Mark the fields whose shown range is a designed reveal (for example a `reveals=` metadata key), so the comparison knows which differences are allowed. | Reproduced |
| R12-03 | P2 | `harness.py:533` (`options = []`); `tests/hidden/surfaces.py:213`; `NOT_PLANTED` at :352 | The harness reaches much less than ruling 1's "every route and every action's refusal". **1. Unfilled path parameters.** 11 of the 130 save GET routes take a parameter missing from `values`, so they are dropped silently: `inbox/{item_id}`, `events/{event_id}`, `events/{event_id}/item`, `negotiations/{negotiation_id}`, `talks/{talk_id}`, `meetings/{meeting_id}`, `finance/term-sheets/{sheet_id}/preview`, `contracts/{contract}/{contract_id}/quote`, `scaleup/seats/{seat}/candidates`, `power/plants/{facility_id}` and `vehicles/cars/{car_id}`. `plant.py`'s `leak-deep/{item_id}` route is never crawled. **2. Required query parameters.** Seven routes answer 400 or 422 in both copies, so they compare equal without being tested: `search`, `explain/morale`, `fabs/quote`, `refineries/quote`, `power/quote/plant`, `power/quote/ppa` and `power/siting`. **3. Actions.** 227 of the 243 actions are refused on placeholder ids before any check that reads a hidden value; one crashes (`build_fab`, swallowed). Two of them are paths a review 11 resolution names. `bid_for_company` stops at "too big to integrate" and never reaches its price check. `sign_lead` stops at "not on offer", because the planted lead is already signed, so #6's fee check is never run, although the resolution cites the arm `CreativeLead.vision`. **4. Conversations.** The board meeting can't open (there is no board). **5. Unplanted fields.** 22 marked fields have no carrier in the save (`NOT_PLANTED`): meetings, `TargetFile.counter_exact`, `PublicCompany.value_cents`, mines, litho, pharma and robotaxi. | The harness should fail when a GET route is skipped, or answers 4xx in the base copy, unless a reason is listed for it. Give the actions planted targets (a lead on offer, a target small enough to integrate, the player's product and unit ids), and assert a minimum share of actions reach a rule past their id checks. Plant the missing carriers, or use a late save (the 2069 timing save has most of them). | Reproduced |
| R12-04 | P2 | `tst/sim/people/models.py:102`; `regulation/models.py:72`, `:112`; `medical/models.py:45`, `:86`; `pharma/models.py:93`, `:132`; `exploration/models.py:157` | Several hidden values are not marked, so they have no arm. `Person.tags` is commented "true behavior tags (hidden until revealed per observer)". Seven due turns are each commented "drawn; never shown" or named hidden: `Case.due_turn`, `Order.appeal_until`, `Submission.due_turn`, `Coverage.due_turn`, `Review.due_turn`, `Hta.due_turn` and `Project.hidden_due_turn`. All are reachable from `GameState`. Robotaxi's `Zone.decision_turn`, the same kind of field, is marked. My own paired check on tags (`tags.py`: three hidden tags on person b) moved nothing today; but a future leak through any of these fields would pass the harness. | Mark them with `HIDDEN`, and give `test_every_hidden_field_has_an_arm` a second guard: fields whose name or comment says hidden, never shown or true must be marked. | Read |
| R12-05 | P2 | `tst/sim/people/contracts.py:88`; `tst/sim/hiring/phases.py:576` | Ruling 6, Reece's default: "an expired contract … raises the leaving chance". `overdue_leave_factor` is built and unit-tested, but only `tests/unit/test_m67r_b_conversations.py:138` calls it. The resignation roll (`phases.py:576`) never applies it. M67r-B decision 9 deferred the hunk until M67r-A merged, and review 11's #38 resolution says it would then be applied in `hiring/phases.py`. M67r-A merged on 2026-12-09 and M67 and M68 followed, but it was never applied. A contract six months overdue costs −6 morale, but the leaving chance multiplier is 1.0 where the ruling gives 1.6. | Apply decision 9's hunk with a seeded test. It changes results, so re-record and name the reason in the CHANGELOG. Record it in review 11's resolution row. | Read |
| R12-06 | P2 | `.github/workflows/nightly.yml:17-33` | **Review 11's #21 is still open.** No M59b resolution is recorded, and the 25-hour window is unchanged. The scheduled nightly on 2026-12-14 (run 49374583643, head `47e366d9`) **failed** on shards 4, 7 and 8. The next four scheduled runs (49673487136, 49821249044, 50027001944, 50269848133, 12-15 to 12-18) skipped every job and conclude **success**, so the Actions page read green for four days on a red `main`. GitHub also started the 03:17 cron anywhere between 04:30 and 23:24 UTC. The gap from the 12-14 run (19:36) to the next (12-15, 23:24) was 27.8 hours, so a commit landing early in that gap falls outside both 25-hour windows. | Compare `main`'s head with the head SHA of the last completed scheduled run (`gh api`) instead of a time window. When nothing has changed, finish with that run's conclusion (fail if it failed), or skip as `neutral`, never as success. | Reproduced |
| R12-07 | P2 | `backend/tests/balance/test_m13b_balance.py` (`test_27_5_targets`), `test_m27_balance.py` (`test_40_10_targets`), `test_m10_balance.py`; M68 decision 7 | `main`'s nightly has been red since M68. The failures are M10 target 2 (4.92 against ≥ 5), M13b.T5 (6 of 10 seeds) and M27 40.10 T1 (1.356 against ≤ 1.2), carried as seed luck with no row (runs 49374583643 and 50470449949). Each test stops at its first failed assertion, so the targets after it are not judged on any night. M68 closed `M13b.T3` on a local run at `1b47e56`, not on the merged engine ("the test fails first on M13b.T5"). v7.1.0 shipped on this red nightly, because the release gate reads only `check` and `e2e`. With the nightly permanently red, a new regression in those three tests can't be told apart from the known red. | Make these tests collect every target and assert at the end, as M50's, M51's and V1–V4's already do. Then either add bounded non-strict rows for the seed-luck readings (Partner Track's CLAUDE §12.2 does exactly that) or stop calling the nightly a guard while it is red. Ask Reece which. | Reproduced |
| R12-08 | P2 | `tst/api/routers/onboarding.py:286` (palette and search); `tst/api/routers/rivals.py:41` | In a 1995 game at January 1997 (seed 7), `/rivals`, the palette and search list **62 companies not yet founded**, each with a staff estimate and "deep pockets". They include Facebook (founded 2004), Google (1998), Tesla, SpaceX, Amazon Web Services, Microsoft Azure, Alibaba and Tesla Optimus (founded 2021, rival score 220). This contradicts M50c's defaults 1 ("history, not hindsight") and 3 ("entrants at their founding dates"). A fresh 2010 game shows 13 such companies (Snap, NIO, Stellantis, Tesla Optimus, Figure AI …), so the behaviour predates M50c; the 1995 start makes it five times larger. I did not trace whether these companies also act before their founding month. | Leave out companies whose `founded_turn` is after the current turn: from the rival list, the palette, search, intelligence and news filters, and from rivals' move eligibility. Add a test that a 1995 game's January 1997 rival list holds no company founded after 1997. | Reproduced (listing); Plausible (acting) |
| R12-09 | P2 | `backend/tst/balance/m50c.py`; `tests/balance/` (no `test_m50c_balance.py`); `tst/balance/known_misses.py` | M50c's §60.8–§60.11 targets are only printed. No nightly test judges them, `make balance` doesn't read them, and `known_misses.py` has no row for them. Two misses are carried with no number anywhere a guard reads: target 1, the named rivals at 2.82x (2000) and 1.45x (2008) against 0.7–1.3x; and target 3, the loss-making lister failing on 0 of 10 seeds against at least 6 of 10. Target 2 (9 of 10) could regress silently. This misses ruling 8 ("every row carries a number"). | Add a nightly `test_m50c_balance.py` judged through `judging.py`, with rows owned by v8 and bounded at the recorded readings. | Read |
| R12-10 | P3 | `.github/workflows/tag-milestone.yml:17` | Ruling 5 says `tag-milestone` tags only off the first attempt's success, and #36 asks that it tag only a push to this repository. The job's condition checks only `conclusion == 'success'` and `head_branch == 'main'`. | Add `github.event.workflow_run.run_attempt == 1 && github.event.workflow_run.event == 'push' && github.event.workflow_run.head_repository.full_name == github.repository`. | Read |
| R12-11 | P3 | `Makefile:51-56`; `backend/tests/integration/test_m60_perf.py:60`; `.github/workflows/check.yml:91-103` | Review 11's #20 is partly resolved. The verdicts held: `check (timing)` passed on all 8 `main` pushes, every run on its first attempt, at an adjusted 733–743 ms median and 808–824 ms worst against 1,000 ms. January is timed. But a missing late save still **skips** and the job passes. CI also restores the saves by key prefix from an older commit: M68's merge was timed on M50c's saves (run 49178421105). | In CI, fail when `TST_M60_2069_SAVE` or `TST_M60_2100_SAVE` is unset. Print in the job summary which commit's save was timed. | Read |
| R12-12 | P3 | `CLAUDE.md:101`, `:117`; `Makefile:7`; `docs/roadmap.md:145-161` | Docs drift. CLAUDE.md §5 and §6 still describe four `check` shards, while CI runs 11; this is review 11's #37, M59b's part. In the roadmap, M68 and M50c still read round "1" although both merged and were tagged. `unmerged_milestones` therefore treats them as open, so a row owned by M68 would pass the owner check. There are also two "## Phase 7: v8" headings. The `m65-done` tag still doesn't exist (M67r-B decision 22 reported it). | Update the counts and the roadmap rows; ask Reece to dispatch the tag. | Read |
| R12-13 | P3 | `backend/tests/unit/test_m35a_dmath.py:83`; `.github/workflows/determinism.yml` | Two guards have limited reach. **The draw guard** scans only `tst/sim` and `tst/events`, but `tst/conversations/{service,talks,meetings}.py` and four API views take streams. No direct normal or Poisson draw exists there today; the guard wouldn't catch one. **The platform comparison** plays only 2010 games, in memory, for 120 months. A 1995, 2000 or 2008 start (negative turns) and a save round trip are never compared between Linux and Windows. On Linux, my 1995 game (seed 7, 24 months) gave the same digest (`c3b5d5b01d8d4a1c`) in one 24-month run and in three 8-month runs with reloads, under five different hash seeds. | Widen the guard's roots to every package that takes a stream. Add one 1995 job (and one save/reload) to `platform_digests.py`. | Read |
| R12-14 | P3 | `backend/data/entrants.yaml`; ADR-0013 amendment | Some streams are still keyed by list position: `entrants` (M50c decision 5 appended five entrants **because** the list index is the stream key), and M67r-A follow-ups 2 and 3 (`era_window`, dynasty successors, telecom's area index, platforms' OEM key, `lead_reveal`'s database ids, stored positional `rival_key`s). No milestone owns them. | Name an owner. Move `entrants` to `text_key` with the same once-only re-record as M67r-A's sub-task 6. | Read |
| R12-15 | P3 | `frontend/src/screens/MedicalScreen.tsx:130`; `PharmaScreen.tsx:728`; `RegulationScreen.tsx:111`; `GovernmentScreen.tsx:267`; `components/ScaleupPanels.tsx:167`; `tst/api/routers/onboarding.py:279` | Raw keys are still on screen (M66's "labels instead of raw keys"). Status badges print the API's raw status: pharma's `Literal["review", "approved", "crl", "withdrawn"]` shows "crl", and the government screen's bid status shows `submitted`, `won`, `lost`, `disqualified` or `withdrawn` as typed. The palette builds mine labels with `commodity.replace('_', ' ').capitalize()` instead of the data's label. | Have the API send `status_label` (via `tst/api/labels.py`) and render that. | Read |
| R12-16 | P3 | `backend/tests/hidden/test_harness.py:90` | The harness's own planted-leak test plants one exact leak on a GET route. Nothing shows that the conversation, action, prompt or CLI surfaces can fail. | Add one planted leak per surface, each asserting the harness fails on it. | Read |
| R12-17 | P3 | `backend/tst/balance/sensible.py` (`MENTOR_MARGIN`, `q_mid`) | The sensible player pairs a mentor only when their shown mentoring is at least `balance.mentoring.q_mid + 2`, which reads a tuning constant the player can't see. M68 lowered `q_mid` from 2 to 0, which also lowered the script's mentor bar from 4 to 2. M68's §68.9 T3 reading (x1.06 to x1.258) therefore moved for two reasons at once: the game's teaching curve, and the script choosing weaker mentors. | Use a fixed shown threshold in the script, and re-read T3. | Read |

## Review 11's resolutions

The consolidated file records resolutions for lanes A and B only. **No resolution is recorded for M66's items (#13, #14, #32, #33) or M59b's (#20, #21, #36, and #37's counts).**

| # | Verdict | Evidence |
| --- | --- | --- |
| 1 | Holds | The large-step arms on both `PoachApproach` instances and the harness's own untold-approach arm move nothing; search with and without the untold approach is identical (`search.py`). |
| 2 | Holds | A large change to the told offer moves only the shown band (120–140k to 250–300k), and every shown number follows the band. That is the reveal the design intends. |
| 3 | Holds at the moment of the change | Large steps on `CareerRecord.ambitions`, `Person.personality` (loyalty, offsets kept) and the stored `Hidden.reservation` move nothing. |
| 4 | Holds | A large step on `Relation.score` moves nothing. |
| 5 | Holds at the moment of the change; not guarded | The neutral `wishes` key is read. The harness can't fail on this class of leak (R12-01). |
| 6 | Code fixed; not exercised | `sign_lead` uses `offer_fee_cents` (`media/actions.py:379`), but the harness never reaches it (R12-03). |
| 7 | Not re-checked | I read the resolution only; this is a month-end write (R12-01). |
| 8 | Holds | `month_pay_cents` telescopes to exactly the salary over any 12 months (`hiring/formulas.py:98`). The reservation is computed in rationals. |
| 9 | Holds (read) | `stream_key(rival.id, rival_key)`. |
| 10 | Holds | Net-cash floor, bargain gain to 4900, goodwill ≥ 0 (property test). A bank's deposits post to reserves (1060), not cash, so neither the floor nor the brand sweeps can hand depositors' cash to a buyer. |
| 11, 12 | Holds (read) | `p7_stakes`; `_clear_rows`. |
| 13 | Partly | The palette routes facilities by `FACILITY_SCREENS`. Not checked further. |
| 14 | Holds | Every pre-M66 route has a live route or a redirect (checked by script against `App.tsx` at 2ddd9935). `Moved` keeps the query and the hash. |
| 15 | Holds | Hire and poach contract talks open with 200 through `/negotiations` in the harness's conversation surface. |
| 16–19 | Not checked | — |
| 20 | Partly | R12-11. |
| 21 | **Not resolved** | R12-06. |
| 22 | Partly | Fields are marked and the harness is green, but see R12-01 to R12-04 and R12-16. |
| 23 | Partly | Every row has a number and the owner v8. M50c's targets have no rows (R12-09), and the roadmap is stale (R12-12). |
| 24–26, 28 | Not re-run | — |
| 29 | Holds | No `x_turn or …` truth test found outside the exempt `or 0` form. |
| 33 | Holds | `CareerPanel` reads the equity steps and terms from the API. |
| 35 | Partly | R12-14. |
| 36 | Partly | `tag-milestone` is unchanged (R12-10). The other two parts were not checked. |
| 37 | Partly | ADR-0027 and the index rows are present; CLAUDE.md's counts are not fixed (R12-12). |
| 38 | Partly | The morale term and Skip's pay floor are built; the leave multiplier is missing (R12-05). |
| 39 | Holds | — |

## Balance scripts: would a real player do it?

| Change | Milestone | Verdict |
| --- | --- | --- |
| Close every contract talk by Skip | M67r-B, M67 | A fair simplification, but it is biased: Skip rounds in the counterpart's favour, so scripted payroll runs high (M67 decision 5: renewals at a median 1.10x market value). M68 then tuned `careers.contract.spread` (0.10 to 0.06) until **Skip** lands within 10% of V. That is a game key tuned against the script's own way of closing talks. |
| Counter only seniors and above | M67 (decision 3) | The reason given is plausible: juniors are replaced at market. But it was chosen after the nightly, and it took M27 40.10 T1 from 1.65 to 1.19 against a band of ≤ 1.2, just inside. **Fitted to a band**, though defensible. M27 is red again (1.356) after M68. |
| One-to-ones only for seniors with shown morale under 60 | M67 | A real player would do this; it spends energy on the people at risk. |
| Mentors only above `q_mid + 2` | M67 | It reads a hidden constant (R12-17). A real player would use a fixed bar on the shown skill. |
| A price war met part way, at most 10% below the pre-war price | M67 | Plausible. |
| Comply with a store removal from the Platforms screen at once | M68 | A real player would. But it works around a game defect M68 names itself: the critical-event queue can hold a removal for two years. It closed V4.T1.1 while the defect stays. M31 needed a `NO_COMPLYING` note to keep measuring. |
| No marketing budget on an operating system | M68 | A real player would not market a product that has no market of its own. |
| 1995 scripts start in developer tools | M50c | A real player would: B2B software is closed until 1999. |

## Checked and sound

- **Large-step paired runs over all 48 harness arms** (`bigarms.py`): only intended reveals moved. Those are a creative lead's ranges, the offer band, and a talk's public range from the stored public fields. `Hidden.reservation`, `Relation.score`, `RivalStrategy.*`, `GeoBlock.true_*`, `CareerRecord.*`, `Protest.sustain`, `ToolOrder.jitter` and every `TalkHidden` field moved nothing.
- **Arms the harness doesn't have:** a candidate's potential and skills, the poach candidate's potential, and three hidden tags (with reveal offsets kept) moved nothing.
- **Search** shows the palette (own people and products, the group's facilities, rivals) plus public world news. It is identical with and without the untold approach.
- **Exact draws:**
  - `ExactGenerator` overrides `normal`, `standard_normal` and `poisson`;
  - no other libm-backed numpy distribution is used in `tst/sim` or `tst/events`;
  - the only normal outside them (`tst/balance/m26.py:272`) is drawn from a factory stream, so it is exact too.
- **Determinism CI:** `determinism` is green on every `main` push since M67r-A, Linux against Windows.
- **The 1995 start:** turns down to −180 are offered. My 1995 game played 24 months with no error and was identical warm, cold and under different hash seeds.
- **Money in new code:** I found no float arithmetic on cents in the diff. `market_cap_cents` uses `exact(sentiment)`; payroll and repricing are integer.
- **Re-runs:** none in the last 60 `check` runs (all first attempts). The v7.0.0 release gate refused the first dispatch (`check` not finished) and built from the second; v7.1.0 built on its first attempt.
- **Redirects** (review 11's #14): covered (above).

## What I could not run

- **Windows.** The determinism comparison was read from CI.
- **The full `make check`, `make e2e`, the nightly and the weekly.** I read CI's results and logs instead: nightly 49374583643 and 50470449949, weekly 49140909165, and the check and timing runs listed above.
- **The late 2069 and 2100 saves.**
- **The harness at its own step,** which is green in CI; I ran the large-step and extra arms only.
- **M30's state cache, golden snapshots and Playwright.**
- **Review 11's items 16–19, 24–26, 28, 30–32 and 34,** beyond reading their resolutions.
- **Whether not-yet-founded companies act before their founding month** (R12-08).

I did not read `docs/reviews/codex-review-12.md`. I also did not read the `review-12.md` another session had pushed to `origin/review-12` before this one (commit `583f2c9`), so this review is independent of both. It is pushed to the branch `review-12-b` instead.
