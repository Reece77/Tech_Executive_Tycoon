"""M50c's guard (docs/tasks/M50c-the-1995-start.md, "Lane"): a 2000 game is identical to `main`
before M50c. M30's strategies full_integrator and research_heavy on seeds 1-3, 120 months from
January 2000, every month's full-state digest equal to the one recorded on `main` before any
M50c change (tests/fixtures/m50c_identity_hashes.json, tst.balance.m50c). The 2008 and 2010
games are M50b's guard (test_m50b_identity.py)."""

from __future__ import annotations

import pytest

from tst.balance import m50b, m50c


@pytest.mark.nightly
@pytest.mark.parametrize("job", m50c.identity_jobs(), ids=m50b.identity_key)
def test_2000_games_identical_to_main_before_m50c(job: m50b.Job) -> None:
    want = m50c.identity_recorded()[m50b.identity_key(job)]
    got = m50b.identity_run(job)
    key = m50b.identity_key(job)
    assert (d := m50b.identity_differences({key: got}, {key: want})) == [], d


def test_the_first_months_of_a_2000_game_match_main() -> None:
    """Fast form (make check): twelve months of a 2000 game."""
    job = ("research_heavy", 2, 2000)
    want = m50c.identity_recorded()[m50b.identity_key(job)][:12]
    assert m50b.identity_run(job, months=12) == want, m50b.identity_key(job)
