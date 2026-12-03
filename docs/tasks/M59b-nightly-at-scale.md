# M59b: The nightly at scale (engineering)

**Goal:** the nightly and weekly suites finish inside their limits again, so v7's lanes can read their guards (CLAUDE.md §9 rules 2 and 7). The same tests run; none is weakened.

**Why (from M61):** nightly shards 1, 5 and 6 were cancelled at the 180-minute limit on M61's runs, so M31's T3 and M51's T2 weren't reached. M61's turn-time readings also sat at the 1,000 ms line (M52's 2101 month 1,006 ms adjusted; the 2039 integrator's worst month about 1.9 s raw), and runner noise decides pass or fail. · **Depends on:** `m61-done` · **Lane:** engineering, alongside M62, M63 and M65 (touches only workflows, the Makefile's test targets and timing harnesses)

## Rules

- M59's rules: the same tests run (counts equal), none skipped, retried or loosened, and no job's limit lengthened.
- Results unchanged: no engine change except where sub-task 3 finds a slow step, and then with identical results (rule 6).

## Sub-tasks (commit after each)

1. **Measure:** each nightly and weekly test's duration on CI from the last five runs, and the slowest 20.
2. **Shard by measured time:** the nightly in as many shards as needed for each to finish under 60% of its limit, balanced as M59's check shards are, with a guard that warns at 70% and fails at 90%. The same for the weekly's long parts.
3. **Timing noise:**
   - the turn-time guards measure on a calibrated runner (M60's factor), taking the median of three repeats for the worst month as well as the median month;
   - if a month is truly over 1,000 ms alone, profile and make the slow step proportional, with identical results (rule 6);
   - the 2039 integrator's worst month first.
4. **Close-out:**
   - a full nightly and weekly on `main`'s code that finishes, with the table;
   - `docs/ci.md`, CHANGELOG;
   - merge with `Milestone-Tag: m59b-done` and confirm the tag.

## Acceptance criteria

- [ ] Every nightly and weekly job finishes under its limit with the same tests.
- [ ] The turn-time guards read the same verdict on three consecutive runs of the same code.
- [ ] `check`, `e2e` and `determinism` green; merged with `Milestone-Tag: m59b-done`.

## Decisions made

(filled in by the session)

## Follow-ups

(filled in by the session)
