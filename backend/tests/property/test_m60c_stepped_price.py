"""M60c: `stepped_price_cents` compares in integers ((2n + 1)^q x Q >= P x 2^q) what M67r-A's
version compared on Fractions ((n + 1/2)^q >= P/Q); the prices are the same, ties included."""

from __future__ import annotations

from fractions import Fraction

from hypothesis import given, settings
from hypothesis import strategies as st

from tst.sim.rivals.strategy.phase import stepped_price_cents


def _fractions(old_cents: int, target: Fraction, step: Fraction) -> int:
    """M67r-A's version, verbatim but for `**` on Fractions (exact)."""
    p, q = step.numerator, step.denominator
    power = Fraction(old_cents) ** (q - p) * target**p

    def at_least(n: int) -> bool:
        return Fraction(2 * n + 1, 2) ** q >= power

    lo, hi = 0, max(old_cents, -(-target.numerator // target.denominator)) + 1
    while lo < hi:
        mid = (lo + hi) // 2
        if at_least(mid):
            hi = mid
        else:
            lo = mid + 1
    if Fraction(2 * lo + 1, 2) ** q == power and lo % 2 == 1:
        lo += 1
    return lo


@settings(max_examples=500, deadline=None)
@given(
    old=st.integers(1, 10**9),
    target=st.fractions(min_value=Fraction(1, 100), max_value=10**9),
    step=st.sampled_from(
        [Fraction(1, 2), Fraction(1, 4), Fraction(7, 20), Fraction(1), Fraction(3, 5)]
    ),
)
def test_the_integer_comparison_gives_the_fraction_price(
    old: int, target: Fraction, step: Fraction
) -> None:
    assert stepped_price_cents(old, target, step) == _fractions(old, target, step)


@given(half=st.integers(0, 10**6), step=st.sampled_from([Fraction(1, 2), Fraction(1)]))
def test_exact_halves_tie_to_the_even_cent_both_ways(half: int, step: Fraction) -> None:
    # old = target = n + 1/2 exactly lands on a half cent: both versions tie the same way
    target = Fraction(2 * half + 1, 2)
    assert stepped_price_cents(1, target, step) == _fractions(1, target, step)
