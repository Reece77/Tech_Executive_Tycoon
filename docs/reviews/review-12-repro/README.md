# Review 12 reproductions

Scripts behind the findings in `../review-12.md` marked Reproduced. They are not tests and are not collected by pytest. Run them from `backend/` on `main` at 47e366d9 with `uv run python ../docs/reviews/review-12-repro/<script> [args]`, unless noted otherwise.

| Script | Finding |
|---|---|
| `paired.py skills_employee_b` | R12-01: true skills move a renewal talk; also the candidate, tag, work-style and salary-expectation variations |
| `paired2.py` | R12-05: unmarked tags and work style (no leak found) |
| `test_rounded_leak.py` | R12-04: copy into `backend/tests/hidden/` and run with pytest; `round` passes the harness |
| `all_marked.py`, `routes.py` | R12-06, R12-07: marked fields and arms; GET routes the harness drops |
| `raise_at_close.py 3 18`, `stale_counter.py` | R12-02, R12-10 |
| `old_stake.py` | R12-11 |
| `payroll_prop.py`, `ledger_check.py` | Review 11 #8 and the ledger checks (sound) |
| `medical_repro.py` | R12-15 |
| `shown_turn.py` | R12-16 |
| `zz_plant.py` | R12-18: copy into `backend/tst/sim/` and run `tests/unit/test_m35a_dmath.py` |
| `collide.py` | R12-32 |
| `g_m68_vacuous.py` | R12-25 |
| `m27_ab.py` | R12-21: M27 T1's seed 9 and M68's mentoring keys |
| `U-plant-redirects.diff`, `U-plant-moved-tail.diff` | R12-27: `git apply` in the repository root, then `cd frontend && npx vitest run` |
