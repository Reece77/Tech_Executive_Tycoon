# M63: People depth (v7, lane A2)

**Goal:** the heart of Football Manager. People want things, remember promises, teach each other, work better or worse together, negotiate their contracts and get poached, and their morale always says why.

**Builds on:** `tst/sim/people/` (models, growth, relationships, reveal), `tst/sim/rivals/poaching.py`, M49's one-to-ones (§61), M47's negotiation engine (§58), M27a's delegates, M36's family · **Depends on:** `m61-done`, `m56-done` · **Lane:** A2, alongside M62 (A), M65 (B) and M59b (engineering)

## Design (defaults from the v7 outline; write formulas §68 from this as sub-task 1)

1. **Ambitions:** each person has one or two ambitions, drawn at creation from their personality and career stage: `title`, `money`, `impact` (ship something big), `autonomy`, `learning`, `stability`, `family_time`. Progress toward them each month (a promotion, a raise, a launch they led, fewer direct reports overseen) feeds morale. Ambitions are **hidden**; one-to-ones (§61) reveal them as stated wishes, more clearly as trust grows.
2. **Promises:** in a one-to-one or contract talk the player can promise a role, a raise, a project, a team size or more time off, each with a deadline. A kept promise raises trust and loyalty. A broken one lowers both sharply, and its memory lasts (`promises.memory_years`). Broken promises to a key person show in the inbox with the person's reaction.
3. **Mentoring:** pair a senior with a junior in the same skill family; the junior's growth gains from the mentor's skill and their working relationship, at a cost of some of the mentor's time. A good pair's effect is visible in growth; a poor match (clashing personalities) wastes time.
4. **Chemistry:** each team's chemistry comes from its members' personality pairs (existing relationship data) and time together. It multiplies the team's output (within ±`chemistry.max_effect`, default 10%). Adding a person shows a predicted chemistry change as a band.
5. **Contract talks:** salary, equity, title and term, negotiated through M47's engine as a new conversation kind (`contract`), at hire, renewal, a counter-offer against a poach, and when a person asks for a raise. The person's reservation comes from their market value, ambitions and morale (hidden; the paired-state test applies).
6. **Poaching, both ways** (`poaching.py` moves to M63): rivals approach the player's people with an appetite set by their strategy (M62's `poach_appetite`; until M62 merges, the current behaviour). Whether a person listens depends on morale, ambitions, loyalty and the offer. The player sees an approach when the person tells them (loyal people do) or when they resign. The player can approach rivals' people through the same talks.
7. **Morale reasons:** every morale change has a stated reason in the person's history ("passed over for promotion", "the launch they led succeeded", "promise of a team broken"). The morale screen lists the top three reasons, now and over the year.
8. **Stream:** `careers` (78): `(0, person id)` ambitions at creation; `(1, person id, month, kind)` a reaction or decision draw; `(2, company id, person id, month)` a poaching approach. Keyed by stable ids.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m63-people` from `main`.
- **Owns:** `tst/sim/people/`, `tst/sim/rivals/poaching.py`, the `contract` conversation kind (in `tst/sim/negotiation/` and `tst/conversations/`), the person screen's new sections and the team chemistry view (on M64's components), formulas §68, `tst/balance/m63.py`.
- **Must not edit** M62's rival strategy files or M65's onboarding.
- Shared: `balance.yaml`, `personality.yaml`, `roles.yaml`, ADR-0013, CHANGELOG.
- **No fixed merge order** with M62: if M62 merges first, read its `poach_appetite`; if not, the M62 session will connect it.
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

1. **Formulas §68 and data:** ambitions, promises, mentoring, chemistry, contract talks, poaching and morale reasons; `careers.*`, `promises.*`, `chemistry.*` and `mentoring.*` keys; stream `careers`; migration and data dictionary. Existing people's ambitions are drawn on load from their own stream key, so an old save's other draws don't move.
2. **Ambitions and morale reasons.**
3. **Promises** in one-to-ones (§61) and their consequences.
4. **Mentoring and chemistry.**
5. **Contract talks** as an M47 conversation kind, with template mode and skip (ADR-0023).
6. **Poaching both ways.**
7. **Screens:** the person's ambitions as revealed, promises with deadlines, mentor, morale reasons; the team's chemistry with predicted changes; the contract conversation. **Paired-state hidden-value tests** for ambitions, reservations, loyalty and chemistry.
8. **Targets** (printed, formulas §68.9):
   - **people leave for reasons:** among the player's leavers, at least 70% have a stated reason in their top three over the prior year;
   - **promises matter:** a broken promise to a key person doubles their 12-month leaving rate (seeds 1–10);
   - **mentoring works:** a good mentor pair's junior gains at least 20% more skill in a year than an unpaired one;
   - **chemistry is bounded:** team output moves within ±10%;
   - **talks are fair:** a sensible script's contract talks land within 10% of a person's market value on median;
   - **no strategy breaks:** V1–V5's bands hold.
9. **Close-out:**
   - **Playwright:** a contract talk at renewal; a promise kept and its morale reason;
   - CHANGELOG, README index row;
   - merge with `Milestone-Tag: m63-done` and confirm the tag.

## Acceptance criteria

- [ ] No hidden ambition, reservation, loyalty or chemistry value reaches the API or a prompt (paired-state tests).
- [ ] Old saves load, and their existing draws are unchanged.
- [ ] §68.9's targets printed and met; every earlier guard holds (or rules 1–4).
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green; merged with `Milestone-Tag: m63-done`.

## Decisions made

- **Targets (68.9), seeds 1-10, steady, 72 months** (`python -m tst.balance.m63`): 1. 96% of 84 leavers had a negative reason in their year's top three (>= 70%); 2. a broken promise x2.42 a key person's 12-month leaving rate, median of 26 (>= x2); 3. a good pair's mentee gained x1.52 the unpaired CA in 12 months, 7 pairs (>= x1.2); 4. unit output x0.993 to x1.035 (within +/- 10%); 5. median |agreed / V - 1| 0.06 over 245 renewal talks (<= 0.10). All met at the first reading: no key tuned. Target 6 (V1-V5) is the nightly suites, dispatched on the branch.
- **Target 2's measure** follows M49's 61.3: a hazard ratio from each key person's state with and without a broken promise (the morale cost, its memory and the loyalty cost through the leave formula), not a count of leavers, which ten seeds can't resolve.
- **Target 3's pair** is planted at month 24: the mentee with most room (PA - CA), the best mentor `check_pair` accepts, mentoring 16 and a relationship of 40 (a good pair); the paired and unpaired runs fork from one state.
- **Ambitions** are drawn at turn 0 from `(0, person id)` whenever first needed (a stored record, a candidate or a rival's person), so an old save's people get theirs without moving any other draw.
- **Contract talks** negotiate the salary; equity, title and term are the package the player sets before the talk (they move the reservation, 68.6). A hire or poach talk agrees through the existing offer action with the default term; renewal, raise and counter through `agree_contract`. Skip lands at the zone's midpoint (ADR-0023). `negotiation.spread.contract` is kept for symmetry with the other kinds, but the zone comes from the reservation and `careers.contract.spread`.
- **Poaching both ways:** an approach the person didn't tell of stays hidden everywhere (approaches list, counter preview, rival moves, news, logs) until they resign; the note of whether they told is kept for the person's life. The screen's poach estimate shows only what the player can see (no ambition or memory terms).
- **Chemistry** applies to product teams (units with members) and is shown as a band estimated from the labels the player sees (`chemistry.label_points`), never from relationship values; a mentor pair's effect is a band from its label.
- **A broken promise's reaction** to a key person follows their temperament, so `careers (1, person id, month, 2)` is reserved, not drawn (ADR-0013's row says so).
- **Guards touched (Reece, 2026-12-03):** M63's own additions to the API's forbidden names keep `reservation_share`, `tell_chance`, `chemistry_value`, `pair_factor`, `mentee_factor` and `ca_mark`; `ambitions` (a balance section, which the data editor now withholds) and `market_value_cents` (a public regulation threshold) are not listed, and `tests/unit/test_m63_hidden.py`'s paired states guard the true ambitions and reservation. M56's field-order guard is append-only: the recorded fields first, in order, then sub-states added later (`careers`), listed in the test's `ADDED`; M30's state cache re-recorded for the new order.
- **M47's guard (rule 2):** `tst.balance.m47.play` iterates M47's eleven kinds, so 58.5's bands are measured as M47 defined them (strong 0.1013 on seeds 1-3, as on `main`); with the contract kind in its synthetic harness the strong mean read 0.0967. Contract talks are judged by 68.9 target 5.
- **M48's guard on seeds 1-10 (Reece, 2026-12-04):** the good communicator's sentiment gain read +6.1% on the guard's seeds 1-3 (per seed 6.1, 3.6, 7.0; `main` +3.6%) against 2-6%, while the branch matched `main` over 30 seeds (seeds 1-10: branch +4.8%, `main` +5.0%; seeds 11-40: branch +5.0%, `main` +4.8%): seed variance (rule 4). `test_m48_balance.py` now samples seeds 1-10 (band and measure unchanged).
- **Fixtures re-recorded** (reasons in CHANGELOG.md): golden snapshots, M30's state cache, M50b's identity hashes (locally), and M45's, M37's and M32's (CI weekly `record-fixture`, runs 47240681189, and 47261916757 after the halved poaching pull). M47's guard over its own eleven kinds; the inbox render test exercises M63's four templates; History files the person-promise lines under people and a raise request as a notice.
- **The poaching pull halved (rule 2, M8's support guard):** with the full pull M8's support ratio read 1.0793 on seeds 1-10 (`main` 1.1022) and 1.0955 on 11-40 (`main` 1.112): real. Switching off one M63 mechanism at a time on seeds 1-10 read: ambition morale 1.0945, raise requests 1.0887, chemistry 1.0905, the poaching pull 1.1133, so the pull, which on average raised every approach's chance, was the cause. `careers.poach.money_weight` 2.0 -> 1.0, `title_pull` 0.5 -> 0.25, `stability_hold` 0.5 -> 0.25, `unmet_pull` 0.3 -> 0.15, `promises.memory_pull` 0.75 -> 0.375: M8 support 1.1133 on seeds 1-10; 68.9's targets unchanged (96% of 83 leavers explained, x2.42, x1.52, x0.993-x1.035, 0.06 over 246 talks).
- **M46's listed-capital guard (rule 4, seed variance):** seeds 1-10 read 1.011 on the branch against `main`'s 1.0634 (needs 1.05), but seeds 11-40 read 1.0952 on the branch against `main`'s 1.0662: over 30 seeds the branch is no worse. The poaching pull barely moves it (1.0106 with none, 1.0192 at half). Recorded for the next balance milestone (M67); not added to `known_misses.py` (rule 3).
- **M62's `poach_appetite`:** M62 had not merged when M63 merged; poaching keeps the current appetite and the M62 session connects it.
- **CI shards (`docs/ci.md` step 3; engineering).** `check (shard 3/4)` was cancelled at 30 minutes on M65's merge on `main` (47250422184; shard 2 there too) and twice here, every test passing. The CI run 47289044021 on 66954607 read shards at 13:09, 24:21, at least 26:30 (cancelled) and 25:09 of pytest, against the guard's prediction of 18 minutes each, so the guard never warned. Measuring the 264 `check` ids that had no time (M56's remedy) did not fix it. `CHECK_FACTOR` was refitted on the slowest shard (26.5 / 63.7 = 0.416, from 0.248), and `check` went to six shards, predicted at 20.5 minutes (68%); five shards predicted 24.0 (80%). The required name `check` is unchanged. No test, limit or marker was touched.

## Follow-ups

- M62 to feed `poach_appetite` into `approach_probability` when it merges.
- Equity and title as negotiated terms in a contract talk (now a package set before the talk).
- Chemistry for functions and seats as well as product teams.
- A "predicted chemistry if X joins" preview on the hiring screen (the team view predicts the next year with today's members).
