# M67r-B: Review 11's hidden values, conversations and guards (lane B)

**Goal:** end the hidden-value leaks for good, with one generic harness that checks every route, inbox item and prompt against every hidden field. Close review 11's conversation, tutorial and balance-guard items. **No new features.**

**Findings:** `docs/reviews/review-11-consolidated.md` items **1–7, 8 (`contracts.py` and `deals.py`), 9, 15 (API and engine), 16–19, 22, 23, 27, 30, 31, 34, 38 (after Reece's answer) and 39 (the CLI)** · **Rulings:** 1, 2, 3, 6, 7, 8 · **Depends on:** `m62-done`, `m63-done`, `m65-done` · **Lane:** B, alongside M67r-A, M66 and M59b

## Authority

These P1s (items 1–6, 8 and 9) are reported and ruled: **fix them; don't stop for them.** Every fix here strengthens CLAUDE.md §8's guarantee. Stop only for a new P1 the reviews didn't name.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m67r-b` from `main`.
- **Owns:**
  - `tst/sim/people/`, `tst/sim/negotiation/`, `tst/sim/talks/`, `tst/sim/media/actions.py`;
  - `tst/conversations/`, `tst/api/` (except M67r-A's item 29 views), `tst/events/service.py`, `tst/cli.py`;
  - `tst/sim/modes/tutorial.py`, `data/tutorial.yaml`, `tst/sim/modes/world.py`'s tutorial start;
  - `known_misses.py`, `tests/balance/`, the hidden-value tests and harness;
  - the `CHANGELOG` correction (item 27).
- **Must not edit** M67r-A's files (see its brief), M66's front end, or M59b's workflows.
- **Item 15's button** is M66's; this lane provides the API.
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

1. **The generic harness first** (ruling 1, item 22):
   - every hidden field marked with `hidden_field()`;
   - the harness derives its arms from `hidden_names()` and runs on a played late save (with rivals' strategies, people's ambitions and loyalty, chemistry, relation scores, a pending untold approach and a media lead);
   - for each field it varies the value, plays a month, then compares byte for byte: every GET route, every action's refusal message, every inbox item and every prompt (template and mock modes).

   Commit it with the failing arms listed, then fix them.
2. **Hidden-value fixes** (items 1–7, ruling 2):
   - untold approaches filtered everywhere (`visible_moves` in intelligence, headlines and the CLI), with the stance event recorded only on disclosure;
   - the poaching offer, contract openings, ranges, Skip prices, previews and deal shifts from public projections;
   - Skip rounded to the shown step;
   - morale terms from label points, rounded, with ambition reasons under a neutral key (ruling 3; correct formulas §68.8);
   - the lead's fee from `offer_fee_cents` in the check, refusal and inbox;
   - one-to-one effects in words in the inbox and reasons.
3. **Exact money in contracts and deals** (item 8's part): rational reservation and counter floor, the offer band in integers, the `DEFERRED` row cleared.
4. **Stable key** for the told-or-not draw (item 9): `stream_key(rival.id, rival_key)`.
5. **Conversations** (items 15–18, 31, 38):
   - contract talks for hire and poach through the API (M66 wires the button);
   - the budget's reservation and charge in one transaction with the reservation's month, idempotent settlement, and the folder lock for `add_spend`;
   - Skip never fails (a refused Skip rolls back, stays open, and energy is checked at opening);
   - raise requests cleared by a satisfying raise, with the cooldown scoped to the deal key;
   - crash and race tests for `contract`;
   - the reply validator widened;
   - ruling 6 for expired contracts, as Reece answers it.
6. **Tutorial** (items 19, 30, 34):
   - chapter 3 names the undercut rival;
   - the hint is reworded, with one single-answer script per chapter;
   - chapter 5 requires an acquisition reached through the conversation;
   - funding histories match the ledger, and ARR is seeded at start;
   - an API-level test per chapter, asserting five.
7. **Balance guards** (item 23, rulings 7 and 8):
   - unmeasurable rows fail;
   - owners only from unmerged milestones, with every row numeric;
   - `M51.T2.hard_rivals` re-read and removed or re-owned;
   - rows for M46's listed capital and M31 T3;
   - a nightly `test_m62_balance.py` for §67.8, and exit codes for the target tools.

   Also correct item 27's CHANGELOG line and M61's decision 6.
8. **Close-out:**
   - the harness green;
   - re-record what moves, with reasons;
   - fill in the Resolution column for lane B's items;
   - CHANGELOG;
   - merge with `Milestone-Tag: m67r-b-done` and confirm the tag.

## Acceptance criteria

- [ ] The generic harness covers every hidden field and is green; a planted leak on any route makes it fail (a test of the harness).
- [ ] Every P1 here fixed with its reproduction as a test.
- [ ] Skip always available; the budget never loses or misdates a charge.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt (ruling 5); merged with `Milestone-Tag: m67r-b-done`.

## Decisions made

Sub-task 1, the harness (ruling 1, item 22):

1. **The hidden marker.** Fields are marked `field(metadata=HIDDEN)` (`tst/sim/hidden.py`), sim-core's `hidden_field()` metadata spelled as a plain `field()` so mypy keeps seeing a field specifier; `hidden_names()` reads it. The marks on `rivals/strategy/models.py` and `mna/models.py` (M67r-A's folders) are metadata only, and so is the told-key change in `approaches.py` (item 9, this lane's by the brief).
2. **One planted late save** (January 2027, M62's strategies on) carries every kind of hidden value the ruling names; each arm varies its field or record, plays a month and compares, byte for byte, every GET route, every action's refusal or inbox lines, every conversation (open, read, Skip; template and mock modes, with the prompts recorded) and every event and text prompt. A test plants a leaking route and asserts the harness fails on it.

Sub-tasks 2-4 (items 1-9, rulings 2 and 3):

3. **Public projection.** A deal that prices from a hidden value carries public medians or a public zone (`DealRef.public_medians`, `public_zones`) priced the same way from what the player sees: stated wishes for ambitions, their morale if they work here (55 for a candidate), the middle of the shown loyalty range (10.5 with none), the shown offer band's middle for a rival's offer, and the score of the observed stance events for a relation. The opening, the revealed range's centre and Skip read the public side; the true reservation is the acceptance check's only, and never harder than the public median (`_no_harder`), so Skip always closes.
4. **Skip's rounding:** to the shown step, in the counterpart's favour, for every zone kind, acquisitions included. Talks opened before this change keep their stored exact median.
5. **Ambition reasons** are stored under the neutral `wishes` unless the kind is among the stated wishes; the morale page shows terms from label points, rounded (ruling 3; formulas §68.8 corrected to §68.10).
6. **Exact money (item 8, this lane's part):** the reservation and counter floor are `ceil(V x share)` in rationals; the offer band is integer; the `DEFERRED` row is cleared.
7. **Told or not (item 9):** keyed by the rival's stream key (`stream_key(rival.id, rival_key)`), not its storage id.

Sub-task 5, conversations (items 15-18, 31, 38; ruling 6):

8. **Ruling 6 (Reece's default; no other answer received):** an expired contract rolls on at current pay. Each month past its end costs `careers.contract.overdue_morale` 1.0 to `overdue_morale_max` 6.0 on the morale target, shown as "Contract ran out". The resignation chance is multiplied by `1 + careers.contract.overdue_leave` (0.1) x the months, capped as the morale is (up to 1.6x). The term's key is `overdue`, not `contract`, which is already a reason key.
9. **The leave multiplier waits for lane A.** The resignation chance lives in `tst/sim/hiring/phases.py`, M67r-A's folder. `contracts.overdue_leave_factor` is built and tested, and the three-line hunk that applies it to the player's people is kept for after M67r-A merges (CLAUDE.md §9 rule 8). Until then an overdue contract costs morale only, and morale itself raises the leaving chance.
10. **Skip never cuts pay:** for a renewal, a raise or a counter, the public reservation is at least the current salary. A Hypothesis property covers it.
11. **Energy** is checked when contract talks open (a raise's, plus a promotion's with a title; an offer's for a hire or poach). A Skip the rules still refuse (energy spent elsewhere since) raises a rule error, the turn's transaction rolls back, and the talks stay open.
12. **The cooldown is keyed by the deal** (`deal_key`: the occasion and the person), so a walked renewal doesn't block the raise talk.
13. **A satisfying raise** is pay at or above `careers.raise_request.below` (0.95) x the market mid. Any raise reaching it answers an open raise request.
14. **Hire and poach contract talks** open through the existing negotiations route (`kind: contract`, occasion `hire` or `poach`). The API needed no new field; M66 wires the button.
15. **The reply validator** refuses:
    - currency words and symbols, and numbers in words, unless the allowed text says the same;
    - more agreement claims ("done deal", "you've got yourself a deal", "Sold!");
    - more walk-away claims ("I quit", "I resign", "my notice", "I'm leaving/out/done", "I'll leave", "I'm walking").

Sub-task 6, the tutorial (items 19, 30, 34):

16. **Chapter 3's rival is named in data** (`undercut.company: Zoho`, the company the engine already chose on every seed). The coach names it. The hint's single answer is marketing; a price cut alone is no longer offered.
17. **Each chapter has one single-answer script** ("coached"): an alias of the sensible script except chapter 3, which only markets. The nightly asserts every chapter, script and seed ran (`m65.coverage`).
18. **Chapter 5 counts a negotiated acquisition only.** Agreeing an acquisition in talks applies `AgreeAcquisition` and records the target in `GameMode.talked_targets`. That field is `compare=False`, so M30's digest is unchanged; `sync_modes` compares the full mode key, so it is still saved. Modes are stored as JSON, so no migration is needed. The scripts negotiate and Skip, as the hint now says.
19. **Funding history matches the ledger** in tutorial starts. Preferred equity is the smaller of the cash and what the closed rounds raised; the rest is common equity. ARR is seeded from the live products at the start.
20. **The e2e smoke** (`m65.spec.ts`) answers blocking events at the top of each month; PR #133's flake was a "Critical decision" modal covering Launch.

Sub-task 7, guards (item 23, rulings 7 and 8; item 27):

21. **M50:**
    - an unmeasurable reading fails with an infinite score;
    - the failures clause gets its own row, `M50.T2.failures`, owned by M67 and bounded at M57's 0.276x on seeds 11-40 (score 1.724);
    - on seeds 1-10 it is unmeasurable, so `test_m50_balance.py` fails in the nightly until M67 re-measures it on seeds 1-30 (ruling 7). On `main` the row was dropped and passed.
22. **The owner check reads the roadmap.** A milestone is merged when its row in the current phase's table reads `done`. The roadmap now marks M61-M65 and M59b done; the tags `m61-done` to `m64-done` exist, while `m65-done` and `m59b-done` are not on the remote yet (reported).
23. **Every row carries a number,** taken from the latest printed reading. CI's parallel runs drop the printed tables, so each known miss's xfail message now carries its score (`known_text`).
24. **New rows,** each owned by M67 and bounded at its reading:
    - `M46.listed_capital`: 0.01918 lift, score 0.0309;
    - `M31.T3`: 4.1%, score 0.009. M31's row is renamed from `3` so the known miss applies.
25. **Exit codes:** the M31, M33, M34, M38-M44 and M62 target tools exit 1 when any line reads FAIL, MISS or MISSED and is not a known miss within its bound (`report.exit_code`).
26. **Item 27:** the CHANGELOG line and M61's decision 6 (and its table row) name M57's MTN incumbent; M56 is no longer blamed.
27. **Review 11's Resolution column for lane B** is a section of its own at the end of `docs/reviews/review-11-consolidated.md`, so it doesn't conflict with M67r-A's.

Close-out:

28. **The morale page's "Other"** is what the company can see: the workload term and the month's event modifiers. An unnoticed tag's effect no longer shows there. Formulas §9's note had put it in "Other", but rulings 1 and 3 require the page to read the same whatever a hidden value holds. `test_hidden_teammate_tag_shows_only_as_other` now asserts that "Other" is unchanged by the tag, and the 12-report manager term reads −3.7 as shown (−3.68 unrounded).
29. **Re-records, all for ruled result changes:**
    - Items 1, 9 and 18 and rulings 3 and 6 change results. Each difference in M50b's 2008 and 2010 runs was traced against `main`, field by field.
    - The first difference is the reason key (`ambition:learning` becomes `wishes`, same points).
    - With the key, the overdue term and the raise answer patched back, the runs still diverge. The cause is item 9's draw: one approach told on `main` is untold here, so item 1 holds its stance event and relation back.
    - Re-recorded: M50b's identity fixture, plus M30's state cache, M37's and M45's fixtures and M32's history from the weekly's `record-fixture` parts on this branch (run 48002910883). M30's runs first differed at months 2 to 24; with the three behaviours patched back, at months 26 to 56 (one job not within 60), item 9's draw again (CHANGELOG).
    - Golden snapshots are unchanged.
30. **Turn time:** the first `check (timing)` on this branch failed (`test_mna_perf`'s integrate case at 1013 ms). That runner ran every test about twice as slow as `main`'s: the product test took 738 ms against 373. Run alone locally and alternated with `main`'s worktree, the case reads 824 and 818 ms here against 821 and 819 on `main`. The next commit's `check (timing)` passed. `main`'s own timing job is red on `test_m60_perf[2069]` (run 47983519627), which is not this lane's.
31. **M47's e2e flow (c) picks a target with room.** Its third target, a private seller whose first counter is its reservation (a zero-width zone: $60.018B both), Skips at the $61B opening under decision 4's rounding. On `main` it Skipped at the exact $60.018B, below the rounded opening only because the exact median gave the reservation away. The assertion (Skip closes below the opening) is unchanged. `tools/e2e_m47_save.py fresh` now lists first the targets whose talks Skip below their opening, checked by the same read-only opening the API runs. The new third target Skips at $76B against an $82B opening.
32. **Check runs in eleven shards** (`docs/ci.md` rule 4). The first push with the harness had `check (shard 1/8)` cancelled at the 30-minute limit: its 52 arms had no measured times, so the split counted each as the mean (4.4 s) and put them together. The arms now load each save state once per distinct content (`fast_loads`, test-side only; 71 s to 42 s an arm, output unchanged), and the 139 new tests' times are in `tests/durations.json`, measured alone on 4 cores (14.7 minutes in all). On eight shards the guard then predicted 26.6 of 30 minutes (89%, a warning); on eleven, 20.0 (67%). Limits are unchanged.
33. **The balance scripts renew contracts** (CLAUDE.md section 9 rule 2). The nightly on this branch missed M24's target 3 (5 of 10 seeds, at least 6) and M27's target 1 (1.34, band 0.85-1.2); `main` passed both. With ruling 6's overdue term patched off, M27's target 1 on seeds 11-40 equals `main`'s exactly (1.0634), so ruling 6 is the whole cause. No script renewed a contract, so every scripted company's staff sat at -6 from month 24. `Game.renew_contracts` now renews each due contract by Skip after the script's own actions. (M47's sensible script was tried and closes within 1% of Skip, so the simpler Skip stays.)

    | Guard | Seeds | Branch, no renewals | Branch, renewals | `main` |
    |---|---|---|---|---|
    | M27 target 1 (0.85-1.2) | 1-10 | 1.34 | 1.085 | passed |
    | M27 target 1 | 11-40 | 1.229 | 1.115 | 1.063 |
    | M24 target 3 (>= 60% of seeds) | 1-10 | 5 | 6 | passed |
    | M24 target 3 | 11-40 | 20 of 30 | 18 of 30 | 17 of 30 |
    | V4 CEO / steady_regions ARR (<= 1.4x) | weekly | 1.40x (miss) | passes | passes |
    | M52 to 2100 | weekly | seed 2 ends Feb 2097 | passes | passes |
    | V3.margin, integrator - steady_regions (>= -1 pt) | 1-10 | passes | -1.9 | passes |
    | V3.margin | 11-40 | - | -1.67 | -0.03 |

34. **Settled by Reece (2026-12-08), asked under CLAUDE.md section 9 ("always stop and ask"):** keep the Skip renewals with V3.margin a known miss owned by M67 at its reading (`V3.margin`, score 0.0189 = -1.89 pts on seeds 1-10), and merge with the determinism job red, its fix (inverse-CDF normals) going to a later milestone. The two findings:
    - **V3.margin** is worse than `main` on 30 seeds with the renewals (-1.67 against -0.03 points), and passes without them. A Skip renewal pays at least about 5% over the higher of today's pay and the public reservation every 24 months, and the integrator carries more staff. Rules 1-4 do not settle it: ruling 6's keys do not move the renewal's cost, and the renewal is what brings M24 and M27 back.
    - **Determinism** (Linux against Windows) fails on `full_integrator/2` after turn 97: one generated person's skill differs in the last bit (12.828603174169382 against 12.82860317416938). The draws are NumPy's normals, whose ziggurat tail calls the platform's `log1p`: the risk M35a's brief recorded, with its fix (inverse-CDF normals, a result change on every stream, in lane A's stream code). The renewals changed that run's path onto such a draw; the code is the same on `main`.

35. **Turn time on the pull request's head (3fbef2b5)** (CLAUDE.md section 9 rule 6). Its two `check (timing)` jobs failed on different guards: the push run on M60 (runner-adjusted median 1,014 and 1,058 ms), the pull-request run on `test_mna_perf`'s integrate case (1,009 ms raw). Between b061b344, whose timing job passed (M60 785 and 837 ms), and 3fbef2b5 no code the turn runs changed (only `tst/balance/known_misses.py`, tests and docs). Integrate / product reads 1.32-1.37 on every branch runner against 1.50 on `main`'s, and the failing runner ran the product test at 746 ms against `main`'s 373. Run alone locally, one after the other: integrate 823 ms here against 832 on `main`, product 661 against 644, both under budget. Not re-run; the next commit's jobs read afresh.

## Follow-ups

- **Determinism (Reece, 2026-12-08: a later milestone):** NumPy's normals call the platform's `log1p` in the ziggurat's tail. `full_integrator/2` now differs between Linux and Windows after turn 97, by one bit of a generated person's skill (decision 34). Fix: draw normals through an inverse-CDF on `rng.random()`, as M35a's brief named; a result change on every stream, so lane A's stream code and every fixture.
- **V3.margin (M67):** a renewal by Skip pays about 5% over the higher of pay and the public reservation every 24 months; M67 tunes that cost (decision 34).
- **Check shard 1** ran 24 of 30 minutes on CI against the guard's 20.0 predicted: refit `CHECK_FACTOR` from the nightly's CI durations.

- **After M67r-A merges:** apply ruling 6's leave multiplier in `tst/sim/hiring/phases.py` (decision 9); the hunk calls `contracts.overdue_leave_factor` for the player's people.
- **M67:** re-measure M50's failures clause on seeds 1-30 and ask Reece for a re-band if it is still unmeasurable (ruling 7). Close or re-read every known miss above with its nightly or weekly reading.
- **M51's historical scenarios** may start with the same mismatch between funding history and ledger as the tutorial chapters had (decision 19); they were not checked here.
- **Weekly and nightly printed tables** are lost under xdist. Every balance test could print through the xfail or assertion message, as M50, M51, M52, M46 and V1-V4 now do.
- **The re-record rule** (CLAUDE.md §6) could require the first commit at which a fixture fails, as review 11 R11-18 suggests; not changed here.
