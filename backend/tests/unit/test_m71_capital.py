"""M71 sub-task 5: capital markets in the interface (playtest 7 bugs 20 and 21).

Bug 20: after listing, Series A and a SAFE stayed on offer, and the dividend's share count
differed from "shares after listing". Bug 21: with no guidance set, every quarter read as a
missed guidance (the report called the consensus "guided", and "missed its guidance" fired).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

import tst.sim.actions  # noqa: F401  (import order: the actions package first)
from tests.unit.test_m13_ipo import LOADED, MRR, OP, eligible, month, step
from tests.unit.test_m13_public import CID, ipo_history, listed
from tst.api.finance_views import rounds_out
from tst.api.public_views import ipo_out
from tst.sim.actions.finance import RaiseSafe, raise_safe
from tst.sim.errors import SimError
from tst.sim.finance.fundraising import LISTED, series_problem
from tst.sim.markets_public import ipo
from tst.sim.markets_public.models import Guidance
from tst.sim.markets_public.public import EARNINGS_MISS, consensus, outstanding_shares
from tst.sim.state import GameState, guidance_for, with_guidance


def test_listed_company_has_no_private_round() -> None:
    state = listed()
    assert series_problem(state, CID, "a", LOADED.balance) == LISTED
    out = rounds_out(state, LOADED)
    assert out.next.series is None and not out.next.allowed and out.next.problem == LISTED


def test_listed_company_cannot_raise_a_safe() -> None:
    state = listed()
    founder = state.founder_of(CID)
    assert founder is not None
    action = RaiseSafe(founder.id, 500_000_00, 500_000_000_00)
    with pytest.raises(SimError, match="listed company"):
        raise_safe(state, action, LOADED.balance)


def test_one_share_count_after_listing() -> None:
    """The IPO panel's issued count is the count the dividend is paid on."""
    state = listed()
    ipo = ipo_out(state, CID, LOADED)
    assert ipo is not None
    assert ipo.issued_after == outstanding_shares(state, CID)
    assert ipo.issued_after <= ipo.shares_after  # fully diluted adds the pool and options


def _quarter(state: GameState, by_player: bool, revenue: int) -> tuple[GameState, list[str]]:
    """A quarter with (or without) the company's own guidance; returns the report's logs."""
    rev, margin = consensus(state, CID)
    state = with_guidance(state, Guidance(CID, state.turn, rev, margin, rev, margin, by_player))
    state, _, logs = month(state, 1, revenue, OP)
    templates = [x.template or "" for x in logs]
    state = ipo_history(state, state.player, revenue, OP)
    for _ in range(2):
        state = replace(state, turn=state.turn + 1)
        state, _, logs = month(state, 1, revenue, OP)
        templates += [x.template or "" for x in logs]
        state = ipo_history(state, state.player, revenue, OP)
    return replace(state, turn=state.turn + 1), templates


def test_no_guidance_is_judged_against_the_consensus() -> None:
    state = listed()
    state, templates = _quarter(state, False, round(MRR * 0.8))  # well below the consensus
    g = guidance_for(state, CID, state.turn - 3)
    assert g is not None and g.result == "miss" and not g.by_player
    assert "earnings_report_consensus" in templates and "earnings_report" not in templates
    assert EARNINGS_MISS not in [q.template_id for q in state.queued if not q.done]


def test_own_guidance_missed_still_reads_as_a_miss() -> None:
    state = listed()
    state, templates = _quarter(state, True, round(MRR * 0.8))
    assert "earnings_report" in templates
    assert EARNINGS_MISS in [q.template_id for q in state.queued if not q.done]


def _roadshow(state: GameState) -> str:
    out = ipo_out(state, CID, LOADED)
    assert out is not None
    return next(s.detail for s in out.steps if s.key == "roadshow")


def test_roadshow_text_has_no_placeholders() -> None:
    """Bug 22: "... ambition, sell ..., ..." the month after hiring the banks."""
    state = ipo.hire_banks(eligible(), CID, "morgan_stanley", LOADED.balance, LOADED.game_data)
    text = _roadshow(state)
    assert "..." not in text and "…" not in text
    assert text == "choose the ambition, the share to sell and the share classes"
    state, _ = step(state, "file")
    state, _ = step(state, "ambition_high")
    text = _roadshow(state)
    assert text == "high ambition; still to choose: the share to sell and the share classes"
    state, _ = step(state, "sell_middle")
    state, _ = step(state, "single_class")
    assert _roadshow(state) == "high ambition, sell 15% of the company, one share class"
