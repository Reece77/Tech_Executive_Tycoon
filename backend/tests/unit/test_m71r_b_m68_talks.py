"""M71r-B sub-task 3 (review 12 R12-25): M68's 68.9 target 5 (contract talks within 10% of
market value) can fail. It read "met" with no talks at all: `met()` skipped a strategy with none
closed, so a sensible step whose talks stopped closing kept the nightly green."""

from __future__ import annotations

from tst.balance import m68
from tst.balance.m68 import Run


def _talks(raise_n: int = 8, counter_n: int = 47, renewal_n: int = 176) -> tuple:
    return (
        (("renewal", 1.05),) * renewal_n
        + (("raise", 1.09),) * raise_n
        + (("counter", 1.08),) * counter_n
    )


def _runs(**talks: tuple) -> list[Run]:
    mentoring = (10, 13.0, 10.0)  # x1.3
    out = [Run("do-nothing", 1, 0, 0.0, 0.0, ())]
    for s, t in talks.items():
        out.append(Run(s, 1, *mentoring, t))
    return out


def test_talks_within_10_percent_on_every_occasion_meet_t5() -> None:
    assert m68.met(_runs(steady=_talks(), blitzscale=_talks()))


def test_no_talks_is_a_miss() -> None:
    """The review's plant: talks=() with mentoring at x1.3 read `T5 ... n/a ... 0 talks`, met."""
    assert not m68.met(_runs(steady=(), blitzscale=_talks()))


def test_too_few_of_one_occasion_is_a_miss() -> None:
    assert m68.met(_runs(steady=_talks(raise_n=m68.T5_MIN_TALKS)))
    assert not m68.met(_runs(steady=_talks(raise_n=m68.T5_MIN_TALKS - 1)))
    assert not m68.met(_runs(steady=_talks(counter_n=0)))


def test_a_wide_gap_is_still_a_miss() -> None:
    wide = tuple((occ, 1.2) for occ, _ in _talks())
    assert not m68.met(_runs(steady=wide))


def test_the_passive_strategy_needs_no_talks() -> None:
    assert frozenset({"do-nothing"}) == m68.NO_TALKS
    assert "do-nothing" in m68.STRATEGIES
