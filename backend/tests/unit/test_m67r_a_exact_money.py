"""M67r-A sub-task 4 (review 11 #8's engine part, #39): payroll by cumulative entitlement, M62's
January repricing in integers with an explicit tie rule, and the price-war threshold compared
in integers."""

from __future__ import annotations

import math
from fractions import Fraction

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.hiring.formulas import month_pay_cents
from tst.sim.hiring.phases import monthly_cost_lines
from tst.sim.ledger import SALARIES
from tst.sim.rivals.strategy.phase import stepped_price_cents
from tst.sim.state import with_employment


def test_a_ten_million_and_one_cent_salary_books_exactly_that_over_a_year() -> None:
    """C05/F30: 12 rounded twelfths booked 9,999,996 cents."""
    for start in (-24, 0, 5, 200):
        assert sum(month_pay_cents(10_000_001, t) for t in range(start, start + 12)) == 10_000_001


@settings(max_examples=300, deadline=None)
@given(
    salary=st.integers(0, 10**12),
    start=st.integers(-240, 1200),
    change=st.integers(0, 11),
    new=st.integers(0, 10**12),
)
def test_any_twelve_months_at_one_salary_pay_it_exactly(
    salary: int, start: int, change: int, new: int
) -> None:
    """Any twelve months in a row at one salary pay exactly it, including the twelve after a
    change (the sum restarts), and a month never differs from a twelfth by a cent or more."""
    assert sum(month_pay_cents(salary, t) for t in range(start, start + 12)) == salary
    at = start + change
    assert sum(month_pay_cents(new, t) for t in range(at, at + 12)) == new
    for t in range(start, start + 12):
        assert abs(Fraction(month_pay_cents(salary, t)) - Fraction(salary, 12)) < 1


def test_payroll_posts_the_months_entitlement(loaded: LoadedData) -> None:
    """Phase 6's salary lines over a year at a 10,000,001-cent salary (the founder here)."""
    from dataclasses import replace

    state = fresh_game(loaded)
    staff = state.staff(1)
    assert staff
    for e in staff:
        state = with_employment(state, replace(e, salary_cents=10_000_001))
    total = 0
    for turn in range(12):
        lines = monthly_cost_lines(state.evolve(turn=turn), 1, loaded.balance, loaded.game_data)
        total += sum(x for _, account, x, _ in lines if account == SALARIES)
    assert total == len(staff) * 10_000_001


def test_the_halfway_price_is_exact_and_ties_go_to_the_even_cent() -> None:
    """C05: reference 1 cent, old price 27 cents, factor 0.75, step 1/2: exactly 4.5 cents,
    which the float path set at 5."""
    assert stepped_price_cents(27, Fraction(3, 4), Fraction(1, 2)) == 4
    assert stepped_price_cents(1, Fraction(9, 4), Fraction(1, 2)) == 2  # exactly 1.5: to 2
    assert stepped_price_cents(100, Fraction(100), Fraction(1, 2)) == 100
    assert stepped_price_cents(100, Fraction(400), Fraction(1, 2)) == 200


@settings(max_examples=300, deadline=None)
@given(
    old=st.integers(1, 10**9),
    target=st.fractions(min_value=Fraction(1, 100), max_value=10**9),
    step=st.sampled_from([Fraction(1, 2), Fraction(1, 4), Fraction(7, 20), Fraction(1)]),
)
def test_a_stepped_price_is_the_nearest_cent(old: int, target: Fraction, step: Fraction) -> None:
    n = stepped_price_cents(old, target, step)
    p, q = step.numerator, step.denominator
    power = Fraction(old) ** (q - p) * target**p
    assert Fraction(2 * n - 1, 2) ** q <= power <= Fraction(2 * n + 1, 2) ** q if n else True
    low, high = sorted((Fraction(old), target))
    assert math.floor(low) <= n <= math.ceil(high)


def test_the_price_war_threshold_is_compared_exactly(loaded: LoadedData) -> None:
    """#39: a competitor at exactly own x (1 - undercut) qualifies; one cent above does not.
    Dell's price is set to 10,000 cents so the threshold (8,800 at undercut 0.12) is whole."""
    from dataclasses import replace

    from tests.unit.test_m62_reactions import _undercut
    from tst.sim.rivals.strategy.reactions import war_target
    from tst.sim.state import with_product_segment

    b, data = loaded.balance, loaded.game_data
    state, dell, _, seg, other = _undercut(loaded)
    oseg = next(s for s in state.segments_of(other.id) if s.segment == seg.segment)
    own = 10_000
    edge = Fraction(own) * (1 - Fraction(str(b.strategy.price_war.undercut)))
    assert edge.denominator == 1
    state = with_product_segment(state, replace(seg, price_cents=own))
    at = with_product_segment(state, replace(oseg, price_cents=int(edge)))
    above = with_product_segment(state, replace(oseg, price_cents=int(edge) + 1))
    assert war_target(at, dell, b, data) is not None
    assert war_target(above, dell, b, data) is None
