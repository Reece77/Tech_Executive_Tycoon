"""The two money helpers sim-core 0.3 lacks (M56, decision 2; raised as Reece77/Sim-core#2 for
0.4). Everything else in money is `simcore.kernel.money`; this module defines nothing sim-core
has (tests/unit/test_m56_kernel.py). Delete it when TST pins a sim-core that has both.

`times_over` was `tst.sim.money.times_over` (M57r-A, review 10 item 8): the same exact value,
rounded half to even once, read through sim-core's `exact_product`."""

from __future__ import annotations

from fractions import Fraction

from simcore.kernel.money import exact_product, round_half_even

from tst.sim.errors import InvalidMoneyError


def times_over(amount: int, divisor: int, *rates: float | int | Fraction) -> int:
    """amount x rates / divisor (divisor > 0) in exact rational arithmetic, rounded half to even
    once: a yearly rate's month (divisor 12) without rounding the year first (M57r-A, review 10
    item 8)."""
    if divisor <= 0:
        raise InvalidMoneyError(f"divisor must be positive, got {divisor}")
    product = exact_product(amount, *rates)  # type: ignore[arg-type]  # Fractions: exact
    return round_half_even(product.numerator, product.denominator * divisor)


def ceil_div(numerator: int, denominator: int) -> int:
    """numerator / denominator rounded up (denominator > 0), in integers."""
    return -(-numerator // denominator)
