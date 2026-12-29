"""M71r-A sub-task 5 (review 12 items 5, 11 and 32; rulings 1 and 6): the tutorial script
decides on what the player sees, mentoring keys sit on the attribute scale, M27's automated
founder only renews contracts, told approaches are countered for key people (a reason as
play, R12-28), and V5.T1's known misses cover only the side they were read on."""

from __future__ import annotations

from typing import Any

import pytest

from tests.unit.test_m71r_a_terms import _allied
from tst.balance import m22


def test_the_tutorial_bid_is_decided_on_the_opening_not_the_hidden_skip_price(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R12-08: `first_acquisition` read Skip's price (the hidden median) before deciding. It
    now decides on the opening the player is shown, and Skip is read only to close."""
    from tst.balance import m65
    from tst.sim.negotiation import engine

    g, target = _allied(0.0)
    calls: list[int] = []
    real = engine.skip_terms

    def skip(neg: Any, b: Any) -> tuple[int, ...]:
        calls.append(neg.opening[0])
        return real(neg, b)

    monkeypatch.setattr(engine, "skip_terms", skip)
    assert not m65._talk(g, target, 1)  # under any opening: refused unread
    assert calls == []
    m65._talk(g, target, 10**15)  # over the opening: closed by Skip
    assert len(calls) == 1


def test_mentoring_keys_sit_on_the_attribute_scale() -> None:
    """R12-29: q_mid was 0, under the floor of 1, and a 6 taught fully."""
    from tst.sim.people.careers_config import MentoringBalance

    m = m22.loaded().balance.mentoring
    assert 1.0 <= m.q_mid < m.q_mid + m.q_span <= 20.0
    for bad in ({"q_mid": 0.0}, {"q_mid": 12.0, "q_span": 9.0}):
        with pytest.raises(ValueError, match="mentoring"):
            MentoringBalance.model_validate(m.model_dump() | bad)


def test_m27s_automated_founder_only_renews(monkeypatch: pytest.MonkeyPatch) -> None:
    """R12-31: 40.10's founder does nothing but approve proposals; with `RENEWALS_ONLY` the
    sensible step holds renewal talks and nothing else."""
    from tst.balance import sensible

    g, _ = _allied(0.0)
    seen: list[str] = []
    monkeypatch.setattr(
        sensible, "_talk", lambda _g, params: seen.append(str(params["occasion"])) or False
    )
    for name in ("store_removals", "keep_promises", "mentoring", "one_to_ones", "price_wars"):
        monkeypatch.setattr(sensible, name, lambda _g, n=name: seen.append(n))
    g.notes[sensible.RENEWALS_ONLY] = 1
    sensible.step(g)
    assert set(seen) <= {"renewal"}


def test_told_approaches_are_countered_for_seniors_and_executives_not_juniors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R12-28, re-tested (ruling 6): countering everyone cost M46's planner its lift and moved
    68.9 T5, as a rival now offers above current pay; the sensible player counters the key
    people (seniors and above, executives included: uncountered, steady_regions lost 14
    executives on seed 3 and V2 read 1.45x) and lets a junior go to be replaced at market."""
    from dataclasses import replace

    from tst.balance import sensible
    from tst.balance.game import PLAYER
    from tst.sim.rivals.models import PoachApproach

    g, rival = _allied(0.0)
    others = [e for e in g.state.employments if e.company_id != PLAYER and e.status == "active"]
    moved = {e.id: lvl for e, lvl in zip(others, ("senior", "exec", "junior"), strict=False)}
    employments = tuple(
        replace(e, company_id=PLAYER, level=moved[e.id]) if e.id in moved else e
        for e in g.state.employments
    )
    assert len(moved) == 3
    senior, executive, junior = (e for e in employments if e.id in moved)
    approaches = tuple(
        PoachApproach(
            id=900 + i,
            rival_id=rival,
            person_id=e.person_id,
            offer_cents=10**7,
            made_turn=g.state.turn,
        )
        for i, e in enumerate((senior, executive, junior))
    )
    g.state = g.state.evolve(employments=employments, approaches=approaches)
    countered: list[int] = []

    def talk(_g: Any, params: dict[str, Any]) -> bool:
        if params["occasion"] == "counter":
            countered.append(int(params["approach_id"]))
        return False

    monkeypatch.setattr(sensible, "_talk", talk)
    sensible.contract_talks(g)
    assert countered == [900, 901]


def test_v5_t1_known_misses_cover_only_the_side_they_were_read_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R12-45: |r - 1.15| let a "too low" row cover an overshoot of 1.45-1.59x. M73's follow-up 2
    closed the last V5.T1 row, so the test brings its own, with the bound that row had."""
    from tst.balance import known_misses, v5
    from tst.balance.known_misses import KnownMiss, verdict

    class R:
        target = "V5.T1.ev_integrator"
        ok = False

        def __init__(self, r: float) -> None:
            self.score = v5.t1_score(r)

    assert verdict(R(0.80)) == "fail"  # no row
    row = KnownMiss(target=R.target, owner="v8", worse_than=0.355, reason="a test's row")
    monkeypatch.setattr(known_misses, "KNOWN_MISSES", (row,))
    assert verdict(R(0.80)) == "known"
    assert verdict(R(0.79)) == "fail"
    assert verdict(R(1.50)) == "fail"
