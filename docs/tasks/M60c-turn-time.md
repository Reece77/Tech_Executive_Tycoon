# M60c: turn time back under the one-second rule (engineering)

**Goal:** a stable runner adjustment, and every month's worst case under 900 ms adjusted on the
2039, 2069 and 2100 saves, with identical results. Blocks M66 and M67.

## The brief (Reece, 2026-12-11)

Turn time has slipped past Reece's one-second rule:

- the 2069 month reads 904 ms median and 1,025 ms worst on PR #135, with a runner factor that
  swings from x0.90 to x1.39 between runs of the same code (runs 48490549549 and 48490539868);
- M67 measured main's 2039 month at 1,170 ms median, with one late month (likely December) at
  about 1,320 ms on every run.

Work in your own clone or worktree, on branch `m60c-timing` from main.

1. Calibration: make the runner adjustment stable (median of repeated calibration samples around
   each timed save). Show that three runs of the same code agree within 5%.
2. Speed: profile the 2039 December month first, then the 2069 and 2100 months on fresh saves from
   main. Make the slowest steps proportional to what changes, with identical results (state cache,
   golden snapshots, determinism on Linux and Windows). Target: every month's worst case under
   900 ms adjusted.
3. Fix timing-saves' failure to build the 2100 save.
4. The 1,000 ms budget stays. Never re-run a failed check to get green, never lengthen a limit, and
   change no data or balance (M67 owns those).
5. Record readings before and after in CHANGELOG.md. Merge with `Milestone-Tag: m60c-done`, confirm
   the tag, and report.

## Readings

All readings are runner-adjusted milliseconds: wall time over the runner's ratio (decision 1).
"Main" is `main` at acc561ac (M67r-A merged); "branch" is this branch's engine (b1635f7c, unchanged
to the merge). The guards are the tests `make check-timing` and the weekly V6 jobs run:
`test_m60_perf.py` (2069 and 2100, 10 months after 2 warm-up) and `test_m30_perf.py` (the two 2039 saves, 12 months, built
on the runner by `tools/v6_save.py`).

**The brief's readings, re-read.** PR #135's 2069 reading (904 ms median, 1,025 ms worst) and its
x0.90-x1.39 swing were the old workload's: on a fast runner its dict-and-Fraction loop ran 61-69 ms
and the month did not speed up with it, so fast runners read 10-15% high. M67's "1,170 ms" 2039
month is the raw median wall time on a x1.63 runner; adjusted it read 720 ms median and 831 ms worst,
and the late month is January (index 10 of the 12; 2041's first month), not December.

### Calibration (sub-task 1)

The coefficient of variation of a month's wall time over the workload, across 24 runners of six CPU
types (EPYC 7763, 9V74, 9V45; Xeon 8370C, 8573C, 6975P-C; probe runs 48711168243 and 48711710232,
each timing the same 2039 months and every candidate kernel on the same runner):

| Workload | CV across runners |
|---|---|
| M35a's (dicts, tuples, Fractions, hashing; 70 ms) | 4.8% |
| object copies and sorts + in-memory SQLite, 2:1 (adopted; fitted on one round, measured on the other) | 2.4% |
| a cache-missing heap walk (rejected) | 17.8% |

Both rounds fitted the 2:1 mix independently. Guards on the branch, twelve runners of four CPU types
(probe runs 48715674326 and 48717423465, `guards` jobs), median adjusted month:

| Guard | Pooled median | Range | CV | Within 5% of the pooled median |
|---|---|---|---|---|
| 2069 | 704 | 671-746 | 3.1% | 11 of 12 |
| 2100 | 681 | 631-703 | 3.2% | 10 of 12 |
| 2039 full_integrator | 697 | 677-744 | 2.9% | 10 of 12 |
| 2039 research_heavy | 623 | 608-662 | 2.7% | 11 of 12 |

The runner ratio is the median of 36 samples, and its interquartile range is 1-5% of it. What spread
remains is the runner rather than the ratio: an EPYC 7763 reads 2-7% high, and two 9V74s at x1.65-x2.07
read 2069 and 2100 4-7% low. Before, one commit read 785 and 904 ms on two runners (15%). Three
`check (timing)` runs of the final code are in "Three runs of the same code" below.

### Speed (sub-task 2)

Profile (cProfile, `tools/profile_*`-style scripts on saves built here from `main`; differences
against a plain month of the same save):

- **January** (the worst month on every save): the yearly reprice (`stepped_price_cents` in Fractions,
  and one state copy per repriced product), the quarterly world deals and security offtakes
  (`_security` re-summed every good's offtakes for every new one, quadratic), the rivals' M&A, and the
  research rows written through `session.merge` (a SELECT a row).
- **December:** the score snapshot, the annual letter (`read_books`, growing with the years), and the
  first import of `tst.api` (the letter's industry labels lived in an API view).
- **June:** the candidate prune, whose named-people filters read whole history columns every chunk.
- **Every month:** `_sync_research`'s merges.

A/B on one runner (probe run 48717423465's `ab` jobs: main and branch alternating twice on the same saves
in one job, 12 months; 10 for 2069, whose dynasty ends after 14), adjusted, median / worst:

| Save | EPYC 7763: main | EPYC 7763: branch | EPYC 7763: main | EPYC 7763: branch | Xeon 6975P-C: main | Xeon 6975P-C: branch |
|---|---|---|---|---|---|---|
| 2039 research_heavy | 694 / 949 | 678 / 743 | 688 / 804 | 668 / 726 | 714 / 846 | 692 / 761 |
| 2039 full_integrator | 782 / 913 | 759 / 827 | 772 / 897 | 768 / 832 | 804 / 936 | 784 / 855 |
| 2069 | 788 / 912 | 758 / 836 | 793 / 897 | 766 / 843 | 816 / 947 | 784 / 889 |
| 2100 | 769 / 939 | 748 / 833 | 768 / 933 | 739 / 858 | 781 / 956 | 754 / 832 |

(This harness copies, migrates and plays both arms' saves in one job, so it reads 5-10% above the guards; both arms
pay that alike.)

The guards, before and after, each on six runners (before: main's engine with the new calibration,
probe run 48712914765; after: the branch, the twelve runners above):

| Guard | Before: median | Before: worst | After: median | After: worst | Worst month |
|---|---|---|---|---|---|
| 2069 | 709-764 | 798-872 | 671-746 | 748-815 | June / December |
| 2100 | 704-740 | 758-805 | 631-703 | 694-762 | June |
| 2039 full_integrator | 714-754 | 829-876 | 677-744 | 734-813 | January |
| 2039 research_heavy | 640-671 | 750-818 | 608-662 | 670-733 | January |

Every month's worst case is under 900 ms adjusted on every runner (at most 815 ms).

### Three runs of the same code

The `check (timing)` job on the same engine code (adjusted ms; runner factor in brackets):

| Run | Commit | 2069 median | 2069 worst | 2100 median | 2100 worst |
|---|---|---|---|---|---|
| 48717423505 | da9e80e3 | 725 | 801 | 691 | 749 |
| 48725917281 | 9d698ad5 (x1.24 / x1.32) | 727 | 829 | 662 | 743 |
| 48754668307 | 107a6587, push (x1.45 / x1.48) | 714 | 784 | 667 | 738 |
| 48754710780 | 107a6587, PR (x1.70 / x1.70) | 696 | 764 | 675 | 738 |

da9e80e3 differs from 9d698ad5 only in decision 5's `sum` fix, which does not change the work done;
107a6587 changes only docs. Over the last three runs (the same engine) the runner factor ranged from x1.24 to x1.70
(raw wall-time medians 874-1,186 ms). Adjusted, the medians agree within 5%: 2069 696-727 ms (4.4%),
2100 662-675 ms (2.0%). So does the 2100 worst (738-743 ms, 0.7%). The 2069 worst does not: 764-829 ms, 8.2%.
It is one month (June or December), taken as the worst of ten, and it varies more than the median does.
Every reading is under 900 ms.

### The 2100 save (sub-task 3)

`timing-saves` run 48266280889 failed with "FAIL seed 1: the 2100 economy at 3.16 is past its
bound": M52's economy target, a balance reading M67 owns, not a build failure. `timing-save-2100` now
passes `--save-only`. Built here from the branch, the save was written at turn 1092 with the economy printed
as a note.


## Decisions made

1. **The runner's ratio** (`tests/calibration.py`) is the median of every calibration sample taken
   around the timed save: `SAMPLES` (9) before the first run and after each run, pooled (36 for M60's
   three runs). It is one ratio for all runs of a guard, so a noisy sample can't move one run's months alone. Every guard reads
   the same pooled median (M30, M37, M52, M60 through `time_months`; V6 and M&A pool their own blocks' samples).
2. **The workload** is new: frozen slotted dataclasses replaced, grouped and sorted (twice) plus an
   in-memory SQLite pass of inserts, updates and indexed selects (once), the 2:1 mix both probe
   rounds fitted. M35a's dict-and-Fraction loop sped up on the newer CPUs more than a month does.
3. **`REFERENCE_S` = 89 ms**, chosen so that over the probe's 24 runners the geometric mean of the adjusted
   month equals what M35a's workload and its 70 ms gave (new over old 1.2713 of the
   runner's workload). The 1,000 ms budget reads the same on average; only the runner-type bias goes.
   Not a lengthened limit: the reference moves with the workload, and the fleet's mean reading is unchanged.
4. **Exact integer comparison for `stepped_price_cents`**: (2n+1)^q x den >= num x 2^q in place of Fractions. The
   new Hypothesis test (`tests/property/test_m60c_stepped_price.py`) holds it to the old function on
   500 cases and on the ties; M35a's exact-arithmetic guard still passes.
5. **The reprice writes its segments in one `with_segments`** call, not one state copy a product.
   `_security` builds each good's current offtakes, buyers' volumes and sellers' free capacity once
   and updates them as offtakes are added. A buyer's cover is still `sum()` of its volumes in order:
   Python 3.12's `sum` of floats is compensated (Neumaier), so a running `+` differs in the last bit. The
   first version did use a running `+`, and the weekly M45 fixture caught it (run 48717588455: seeds
   1-3 first differ in Januaries 2037, 2041 and 2067). With main's `_security` swapped in, January 2037
   matched the fixture again, and with the fix it matches too.
6. **June's prune** looks each candidate up in the history table's index where one leads with the
   column (`PRAGMA index_list`), and keeps the old whole-column read where none does. The same people
   are removed (494 on the 2039 save; 60 ms to 46 ms there).
7. **The research rows** (leads, projects, era arrivals, licences) go through `state_io._write`'s
   changed-row UPDATEs and INSERTs, like every other v4+ table, in place of `session.merge`.
8. **The letter's industry labels** are `tst.sim.group.conglomerate.industry_labels`, which the API view
   now calls too, so a December turn no longer imports `tst.api` (a cost paid in the first December of
   each process).
9. **`timing-save-2100` uses `--save-only`** (`tools/m52_save.py`): a balance miss (M52's economy
   bound, M67's to tune) is printed as a note; errors, a game that stops short of December 2100 and an
   int64 overflow still fail the build. No balance or data changed.
10. **June's schedule is kept** (the prune still runs in June); only its cost changed.
11. **Identical results:** the golden snapshots (11 passed, unchanged), `TST_STATE_CACHE_CHECK=1` on the
   2039 save, the M30 state cache (nightly 48725920642), M45's dynasty fixture (weekly 48725924691,
   `weekly-m45`) and `determinism` (Linux against Windows; runs 48715674302 and 48717423472) are
   unchanged.
12. **Temporary probe:** `m60c-probe.yml` and `tools/m60c_ab.py` ran the calibration probes, the guards on six
   runners and the A/B; both were removed before the merge.
13. **An inherited nightly failure (rule 3): M51's 63.4 target 1.** Nightly 48725920642 on 9d698ad5 fails
   one test, `test_m51_balance.py::test_63_4_targets_1_and_2`: the sensible script wins The EV maker on
   9 of 10 seeds (band 3-8). `main`'s nightly 48355776920 at acc561ac fails the same way, and the two
   reports (both targets, every row) are byte-identical. Every other nightly shard passes. Not added to
   `known_misses.py`; a balance reading, M67's to tune.

## Follow-ups

- January is still every save's slowest month (750-815 ms at worst). What is left is the quarterly
  world deals' `value_cents` (about 500 calls, 68 ms on the 2039 integrator), the rivals' M&A
  `monthly_costs_cents` (39 ms), hiring's cost-cache misses after the reprice (about 36 ms) and
  writing January's extra rows (about 57 ms). Each could be memoised within the month with the same
  results.
- December's letter `read_books` grows with the years played (about 30 ms at 2039): a running
  total kept with the books would make it constant.
- EPYC 7763 runners read 2-7% high even under the new workload. A third probe round including more of them
  could refit the mix.
