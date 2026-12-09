"""M62 sub-tasks 3-4 (docs/formulas.md 67.4-67.5): price wars, copies, buying a threat, and the
relations memory with its effect on reactions and negotiations."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.products.models import Product, ProductSegment
from tst.sim.rivals.decisions import _rivals_in
from tst.sim.rivals.models import SegmentShare
from tst.sim.rivals.setup import main_category
from tst.sim.rivals.strategy.archetypes import levers
from tst.sim.rivals.strategy.ledger import (
    SCALE,
    decay_year,
    in_war,
    observed_score,
    relate,
    score,
    stance,
)
from tst.sim.rivals.strategy.models import CopyLaunch, StrategyState
from tst.sim.rivals.strategy.reactions import (
    copy_source,
    plan_copy,
    react,
    relation_factor,
    start_price_war,
    war_target,
)
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState, with_product_segment, with_segment_shares

JAN_2026 = 192
WINDOW = 6


def _co(state: GameState, name: str) -> CompanyState:
    return next(c for c in state.companies if c.name == name)


def _undercut(
    loaded: LoadedData,
) -> tuple[GameState, CompanyState, Product, ProductSegment, Product]:
    """Dell's first priced product in its core category, undercut by 30% by a competitor that
    gained two share points over the window while Dell's share stood still."""
    state = fresh_game(loaded).evolve(turn=JAN_2026 + 1)
    dell = _co(state, "Dell")
    core = main_category(state, dell.id)
    assert core is not None
    for product in sorted(state.company_products(dell.id), key=lambda p: p.id):
        if product.category != core or product.status != "live":
            continue
        for seg in state.segments_of(product.id):
            others = [
                (o, s)
                for o, s in _rivals_in(state, core, seg.segment)
                if o.company_id != dell.id and s.price_cents is not None
            ]
            if seg.price_cents is None or not others:
                continue
            other, oseg = others[0]
            state = with_product_segment(
                state, replace(oseg, price_cents=seg.price_cents * 7 // 10)
            )
            flat = SegmentShare(product.id, seg.segment, (0.3,) * (WINDOW + 1))
            rising = SegmentShare(
                other.id, seg.segment, tuple(0.10 + 0.004 * i for i in range(WINDOW + 1))
            )
            keep = [
                s
                for s in state.segment_shares
                if (s.product_id, s.segment)
                not in {(product.id, seg.segment), (other.id, seg.segment)}
            ]
            state = with_segment_shares(state, [*keep, flat, rising])
            return state, dell, product, seg, other
    raise AssertionError("Dell has no undercut-able product")


# --- Price war (67.4) -------------------------------------------------------------------------


def test_an_undercut_cost_leader_finds_its_war(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell, product, seg, other = _undercut(loaded)
    target = war_target(state, dell, b, data)
    assert target is not None
    assert (target.product.id, target.segment.segment, target.other.id) == (
        product.id,
        seg.segment,
        other.id,
    )


def test_no_war_while_its_own_share_rises(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell, product, seg, _ = _undercut(loaded)
    up = SegmentShare(product.id, seg.segment, tuple(0.3 + 0.01 * i for i in range(WINDOW + 1)))
    keep = [
        s for s in state.segment_shares if (s.product_id, s.segment) != (product.id, seg.segment)
    ]
    state = with_segment_shares(state, [*keep, up])
    assert war_target(state, dell, b, data) is None


def test_a_price_war_cuts_toward_the_rival_and_sours_the_relation(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell, product, seg, other = _undercut(loaded)
    target = war_target(state, dell, b, data)
    assert target is not None
    after, move = start_price_war(state, dell, target, b, data)
    new = next(s for s in after.segments_of(product.id) if s.segment == seg.segment)
    assert seg.price_cents is not None and new.price_cents is not None
    # at most price_war.floor of the old price in one move
    assert new.price_cents == max(
        target.other_price, int(seg.price_cents * b.strategy.price_war.floor)
    )
    assert in_war(after, product.id, seg.segment)
    assert score(after, dell.id, other.company_id) == b.relations.events.price_war
    assert move.action == "price_war" and "price war" in move.detail
    # and no second war within the cooldown
    assert war_target(after, dell, b, data) is None


def test_reactions_are_seeded(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell, *_ = _undercut(loaded)
    arch = levers(state, dell, b, data)
    assert arch is not None
    one = react(state, dell, arch, RngFactory(3), {}, b, data)
    two = react(state, dell, arch, RngFactory(3), {}, b, data)
    assert one[1] == two[1] and one[0].rival_strategy == two[0].rival_strategy


def test_a_sure_war_fires_and_a_grudge_raises_the_chance(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell, _, _, other = _undercut(loaded)
    arch = levers(state, dell, b, data)
    assert arch is not None
    sure = arch.model_copy(update={"price_war": 1.0})
    _, moves, _ = react(state, dell, sure, RngFactory(3), {}, b, data)
    assert [m.action for m in moves] == ["price_war"]
    bitter = relate(state, other.company_id, dell.id, "hostile_bid", b)
    assert relation_factor(bitter, dell.id, other.company_id, b) == pytest.approx(
        1 + b.relations.grudge * 0.4
    )
    friendly = relate(state, other.company_id, dell.id, "joint_venture", b)
    assert relation_factor(friendly, dell.id, other.company_id, b) == pytest.approx(
        1 - b.relations.ally * 0.25
    )


# --- Copy (67.4) ------------------------------------------------------------------------------


def test_a_copy_launches_within_its_delay(loaded: LoadedData) -> None:
    b = loaded.balance
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    company = _co(state, "Zoho")
    lo, hi = b.strategy.copy_.delay.lo, b.strategy.copy_.delay.hi
    for u, want in ((0.0, lo), (0.999999, hi)):
        planned = plan_copy(state, company, (1, "smb"), u, b)
        (copy,) = planned.rival_strategy.copies
        assert copy.launch_turn - state.turn == want and copy.product_id is None


def test_no_copy_while_one_is_under_way(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    company = _co(state, "Zoho")
    pending = CopyLaunch(company.id, None, 1, "smb", state.turn, state.turn + 12)
    state = state.evolve(rival_strategy=StrategyState(copies=(pending,)))
    assert copy_source(state, company, b, data) is None


# --- Relations (67.5) -------------------------------------------------------------------------


def test_a_hostile_bid_is_remembered_three_years_later(loaded: LoadedData) -> None:
    """67.8 target 3 by the formula: -40 x 0.75^3 = -16.9, still cool."""
    b = loaded.balance
    state = fresh_game(loaded).evolve(turn=JAN_2026 + 3)
    a, o = _co(state, "Oracle").id, _co(state, "Zoho").id
    state = relate(state, a, o, "hostile_bid", b)
    for year in range(1, 4):
        state = decay_year(state.evolve(turn=JAN_2026 + 12 * year), b)
    s = score(state, a, o)
    assert s == pytest.approx(b.relations.events.hostile_bid * (1 - b.relations.decay) ** 3)
    assert stance(s, b) == "cool"
    assert observed_score(state.rival_strategy.events, o, a, state.turn, b) == pytest.approx(s)


def test_old_events_fade_from_memory(loaded: LoadedData) -> None:
    b = loaded.balance
    state = fresh_game(loaded).evolve(turn=JAN_2026 + 1)
    state = relate(state, 1, 2, "licence", b)
    for year in range(1, b.relations.memory_years + 3):
        state = decay_year(state.evolve(turn=JAN_2026 + 12 * year), b)
    assert state.rival_strategy.events == () and score(state, 1, 2) == 0.0


def test_stances(loaded: LoadedData) -> None:
    b = loaded.balance
    assert [stance(v, b) for v in (-80, -20, 0, 20, 80)] == list(
        ("hostile", "cool", "neutral", "warm", "allied")
    )


@given(
    st.lists(
        st.sampled_from(
            ["hostile_bid", "poaching", "price_war", "joint_venture", "licence", "supply_deal"]
        ),
        max_size=30,
    )
)
def test_relations_stay_on_their_scale(loaded: LoadedData, kinds: list[str]) -> None:
    b = loaded.balance
    state = _base(loaded)
    for i, kind in enumerate(kinds):
        state = relate(state, 1 + i % 2, 2 - i % 2, kind, b)  # type: ignore[arg-type]
        assert -SCALE <= score(state, 1, 2) <= SCALE
        f = relation_factor(state, 1, 2, b)
        assert 1 - b.relations.ally <= f <= 1 + b.relations.grudge


_CACHE: dict[int, GameState] = {}


def _base(loaded: LoadedData) -> GameState:
    if id(loaded) not in _CACHE:
        _CACHE[id(loaded)] = fresh_game(loaded).evolve(turn=JAN_2026)
    return _CACHE[id(loaded)]


# --- Negotiations (67.5) ----------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["joint_venture", "hostile_bid"])
def test_a_relation_moves_an_acquisitions_terms_by_at_most_four_percent(
    loaded: LoadedData, kind: str
) -> None:
    from tst.sim.mna import valuation
    from tst.sim.negotiation import deals

    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded)
    target = next(
        c
        for c in state.rivals()
        if c.alive and c.parent_id is None and not valuation.is_listed(state, c.id, data)
    )
    rich = {(1, "cash", "USD"): 10**14}
    params = {"target_id": target.id, "mode": "brand"}

    def price(s: GameState) -> int:
        deal = deals.deal_for(s, "acquisition", params, RngFactory(1), rich, b, data)
        return deal.ref.medians[0]

    later = state.evolve(turn=JAN_2026)
    base = price(later)
    # before 2026 a relation changes nothing
    assert price(relate(state, state.player.id, target.id, kind, b)) == price(state)  # type: ignore[arg-type]
    moved = price(relate(later, state.player.id, target.id, kind, b))  # type: ignore[arg-type]
    s = getattr(b.relations.events, kind)
    assert moved == round(base * (1 - b.relations.negotiation * s / 100))
    assert abs(moved - base) <= b.relations.negotiation * base + 1


# --- Research programme (67.1) ----------------------------------------------------------------


def _programme_domains(loaded: LoadedData, margin: float) -> list[tuple[str, str]]:
    """(rival, domain) for each research programme started in January 2026 when every
    research-led start is sure, with research_margin `margin`."""
    from tst.sim.research.rivals import research_needs
    from tst.sim.rivals.strategy.reactions import research_programme

    data = loaded.game_data
    strategy = loaded.balance.strategy.model_copy(
        update={"research_rate": 10.0, "research_margin": margin}
    )
    b = loaded.balance.model_copy(update={"strategy": strategy})
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    started = []
    for company in sorted(state.companies, key=lambda c: c.id):
        arch = levers(state, company, b, data)
        if arch is None or arch.research <= 1 or not research_needs(state, company, b, data):
            continue
        _, moves = research_programme(state, company, arch, RngFactory(5), b, data)
        started += [(company.name, m.segment or "") for m in moves if m.action == "research"]
    return started


def test_a_research_programme_stops_short_of_the_next_era(loaded: LoadedData) -> None:
    """67.1 (M62 decision 19): a programme starts only where the rival's level is more than
    strategy.research_margin below its domain's next era's threshold, so it never pulls an era
    (a dynasty-years one included) forward itself; a domain with no era left is unbounded."""
    from tst.sim.research import levels

    state = fresh_game(loaded).evolve(turn=JAN_2026)
    open_eras = {
        d
        for d in levels.domain_keys(loaded.game_data)
        if any(state.era_arrival(e.key) is None for e in levels.eras_in(loaded.game_data, d))
    }
    free = _programme_domains(loaded, 0.0)
    assert {d for _, d in free} & open_eras  # rivals with room start toward an era
    bounded = _programme_domains(loaded, 1e6)
    assert not {d for _, d in bounded} & open_eras  # none with an era still to come
    assert set(bounded) <= set(free)
