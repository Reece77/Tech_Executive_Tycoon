"""M78's targets (docs/formulas.md 72.6, tst.balance.m78, tools/m78_targets.py) on seeds 1-10,
weekly (`make weekly-m78`); in the regular suite, the rules the targets are judged by."""

from __future__ import annotations

import os

import pytest

from tst.balance import m78


def _reading(said: float | None, needed: float | None, limit: float = 100.0) -> m78.Reading:
    return m78.Reading("x", 1, "affordable", said, needed, 90, 100, limit)


def test_a_scale_past_the_limit_is_no_scale() -> None:
    assert _reading(50.0, 40.0).scale_ratio == pytest.approx(1.25)
    assert _reading(200.0, None).scale_ratio == 1.0  # both say never
    assert _reading(200.0, 40.0).scale_ratio is None  # only the preview says never
    assert _reading(50.0, 300.0).scale_ratio is None
    assert _reading(0.0, 0.0).scale_ratio == 1.0
    assert _reading(50.0, 40.0).cash_ratio == pytest.approx(0.9)


def test_a_disagreement_counts_as_the_largest_miss() -> None:
    assert m78.middle([None, 1.0, 1.1]) == pytest.approx(1.1)
    assert not m78.within(m78.middle([None, None, 1.0]))
    assert m78.within(0.75) and m78.within(1.25) and not m78.within(0.74)


def test_a_silent_failure_is_one_without_three_warnings() -> None:
    three = ((1, 30), (3, 20), (6, 10))
    assert m78.Parent(1, False, 40, True, three).met
    assert not m78.Parent(1, False, 40, True, three[1:]).met
    assert not m78.Parent(1, False, 30, True, three).met  # the last came as it failed
    assert m78.Parent(1, False, 40, False, ()).met  # nothing profitable beside it
    assert m78.Parent(1, True, None, True, ()).met


@pytest.mark.weekly
def test_72_6_targets_1_to_3() -> None:
    text = m78.report(m78.run(m78.SEEDS, os.cpu_count() or 1))
    print(text)
    assert "| no |" not in text, text
