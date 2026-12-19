# Review 12: reproduction scripts

Scripts behind the findings in `docs/reviews/review-12.md`. They are not tests, and nothing in
`make check` runs them. Run each from `backend/` with `uv run python ../docs/reviews/review-12-scripts/<name>.py`.
They read and write only under `R12_WORK` (default `/tmp/r12/work`) and `R12_1995` (default
`/tmp/r12/det/a`).

| Script | What it does | Finding |
| --- | --- | --- |
| `base.py` | Builds the generic harness's planted save (`tests/hidden/harness.py`'s `build_base`) once, and records what it shows (`shown.json`). Run it first; about 1 minute. | all |
| `bigarms.py K N` | Every harness arm again with a **large** step (part K of N; four parts take about 12 minutes on 4 cores). It writes `bigK.json` with each arm's differences. | R12-02, sound list |
| `plant.py` | Plants three leaks of person a's potential on GET routes: exact, rounded to tens, and on a route with an unfilled path parameter. It then varies the field with the harness's step and with a large step. | R12-02, R12-03 |
| `monthend.py` | Plays the base month with an inbox line that prints person a's true potential. It then varies the potential and compares, as the harness does. | R12-01 |
| `extra.py WHICH` | Paired checks the harness doesn't make: a candidate's potential (`cand_pa`), a candidate's skills (`cand_skills`) and the poach candidate's potential (`poach_pa`). Reveal offsets are moved so the shown ranges stay put. | sound list |
| `tags.py` | Adds three hidden tags to person b (an unmarked field) and compares everything shown. | R12-04, sound list |
| `search.py` | Runs search with and without the untold approach. | sound list |
| `banks.py` | Prints each bank's balances, net cash and reservation in the planted save. | sound list |
| `s95.py`, `s95b.py` | Lists rivals and search hits for companies not yet founded, in a 1995 game at January 1997. | R12-08 |
| `digest.py SAVE_DIR NAME` | Full-state and ledger digest of a save (M30's `Digester`). | determinism check |

The 1995 save for `s95*.py` and the warm/cold/hash-seed check:

```bash
D=/tmp/r12/det; mkdir -p $D/a $D/b
PYTHONHASHSEED=1 TST_SAVE_DIR=$D/a uv run tst new-game --seed 7 --name g --company-name Co --start-year 1995
PYTHONHASHSEED=1 TST_SAVE_DIR=$D/a uv run tst advance --save g --turns 24
PYTHONHASHSEED=999 TST_SAVE_DIR=$D/b uv run tst new-game --seed 7 --name g --company-name Co --start-year 1995
for i in 1 2 3; do PYTHONHASHSEED=$((i*77)) TST_SAVE_DIR=$D/b uv run tst advance --save g --turns 8; done
uv run python ../docs/reviews/review-12-scripts/digest.py $D/a g   # -156 c3b5d5b01d8d4a1c
uv run python ../docs/reviews/review-12-scripts/digest.py $D/b g   # the same
```
