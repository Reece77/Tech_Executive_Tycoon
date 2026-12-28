"""M78 (formulas.md 72.2): what a scale preview says before the first dollar."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

import tst.sim.actions  # noqa: F401
from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.commodities.commodity import Draws, step_commodity
from tst.sim.errors import SimError
from tst.sim.facilities.models import GoodMonth
from tst.sim.rng import RngFactory
from tst.sim.scaleview.orders import ORDER_KINDS, Order, project, scale_preview
from tst.sim.scaleview.plants import swings
from tst.sim.scaleview.preview import (
    Project,
    deepest,
    pays_its_way,
    preview,
    short_money,
    units,
)
from tst.sim.state import GameState
from tst.sim.telecom import demand, history
from tst.sim.telecom.models import Auction

PLAYER = 1
NA = "north_america"
CASH = 500_000_000_00


@pytest.fixture(scope="module")
def world(loaded: LoadedData) -> GameState:
    """January 2022 with the telecom markets and their operators at that date."""
    b, d = loaded.balance, loaded.game_data
    state = replace(fresh_game(loaded), turn=ym_to_turn(2022, 1))
    return history.pin(demand.set_demand(state, b, d), b, d)


def _host(state: GameState, loaded: LoadedData) -> int:
    from tst.sim.telecom import mvno

    return mvno.hosts(state, NA, NA, loaded.balance, loaded.game_data)[0][0]


def _orders(state: GameState, loaded: LoadedData) -> list[Order]:
    kinds = loaded.balance.facility.kinds

    def size(kind: str) -> float:
        return float((kinds[kind].sizes or (1,))[0])

    drug = loaded.game_data.pharma
    assert drug is not None
    return [
        Order("mvno", NA, host_id=_host(state, loaded)),
        Order("city", city="austin", band="low"),
        Order("towers", NA, size=500, generation="g4", vendor="ericsson"),
        Order("fibre", NA, size=100),
        Order("cable", regions=(NA, "europe"), size=100, km=6000),
        Order("partner_bank", NA),
        Order("charter", NA),
        Order("fab", NA, what="n28", size=size("fab")),
        Order("refinery", NA, what="li_converter", size=size("li_converter")),
        Order("power_plant", NA, what="solar_storage", size=100),
        Order("cell_plant", NA, what="nmc", size=size("cell_plant")),
        Order("vehicle_plant", NA, size=size("vehicle_plant")),
        Order("assembly", city="shenzhen", what="devices", size=size("assembly_plant")),
        Order("data_centre", NA, what="data_centre_general", size=1000),
        Order("depot", city="san_francisco", size=size("depot")),
        Order("drug_plant", what="api"),
        Order("programme", what=drug.indications[0].key),
        Order("launch_vehicle", NA, size=1, payload_kg=20_000),
    ]


def test_every_capital_heavy_order_says_its_scale_time_and_cash(
    loaded: LoadedData, world: GameState
) -> None:
    b, d = loaded.balance, loaded.game_data
    for order in _orders(world, loaded):
        v = scale_preview(world, PLAYER, order, CASH, b, d)
        again = scale_preview(world, PLAYER, order, CASH, b, d)
        assert v == again, order.kind  # nothing is drawn
        assert v.title and v.text and v.assumptions, order.kind
        assert v.cash_cents == CASH and v.need_cents >= 0 and v.capex_cents >= 0
        if v.verdict in {"affordable", "borrow", "raise", "beyond"}:
            assert v.scale is not None and v.months is not None, order.kind
        if v.verdict == "affordable":
            assert v.need_cents <= CASH


def test_smaller_ways_come_with_the_large_ones(loaded: LoadedData, world: GameState) -> None:
    b, d = loaded.balance, loaded.game_data
    by = {o.kind: o for o in _orders(world, loaded)}

    def ways(kind: Any) -> set[str]:
        return {s.key for s in scale_preview(world, PLAYER, by[kind], CASH, b, d).smaller}

    assert "mvno" in ways("towers")
    assert "partner_bank" in ways("charter")
    assert ways("fab") and ways("assembly") and ways("programme") and ways("launch_vehicle")


def test_an_incomplete_or_unknown_order_is_refused(loaded: LoadedData, world: GameState) -> None:
    b, d = loaded.balance, loaded.game_data
    wrong = [Order(kind) for kind in ORDER_KINDS]  # type: ignore[arg-type]
    wrong += [
        Order("fab", "atlantis", what="n28", size=10_000),
        Order("fab", NA, what="n_none", size=10_000),
        Order("city", city="nowhere", band="low"),
        Order("power_plant", NA, what="fusion", size=100),
        Order("refinery", NA, what="gold", size=100),
        Order("programme", what="immortality"),
        Order("launch_vehicle", NA, size=1, payload_kg=1),
        Order("data_centre", NA, what="fab", size=100),
    ]
    for order in wrong:
        with pytest.raises(SimError):
            scale_preview(world, PLAYER, order, CASH, b, d)


def test_no_hidden_value_moves_a_preview(loaded: LoadedData, world: GameState) -> None:
    """Hidden talent, and the seed behind every hidden draw, change nothing a preview says."""
    b, d = loaded.balance, loaded.game_data
    meta = replace(world.meta, master_seed=world.meta.master_seed + 1)
    people = tuple(replace(p, potential_ability=200.0) for p in world.people)
    other = replace(world, meta=meta).evolve(people=people)
    assert other.meta.master_seed != world.meta.master_seed
    for order in _orders(world, loaded):
        assert scale_preview(world, PLAYER, order, CASH, b, d) == scale_preview(
            other, PLAYER, order, CASH, b, d
        ), order.kind


def test_nothing_is_paid_before_an_auction_runs(loaded: LoadedData, world: GameState) -> None:
    b, d = loaded.balance, loaded.game_data
    sale = Auction(
        id=900,
        key="test",
        label="Test auction",
        region=NA,
        area="united_states",
        band="low",
        mhz=70.0,
        blocks=7,
        reserve_cents=1_000_000_000,
        turn=world.turn + 5,
        term_years=15,
        obligation=0.0,
        obligation_years=0,
        history=False,
    )
    state = replace(world, telecom=replace(world.telecom, auctions=(sale,)))
    bid = Order("spectrum", auction_id=900, blocks=2, limit_cents=3_000_000_000)
    p = project(state, PLAYER, bid, b, d)
    assert [sum(f) for f in p.flows[:5]] == [0.0] * 5
    assert p.flows[5][0] == 6_000_000_000  # two blocks at the limit


def test_a_charter_pays_its_way_in_only_once_granted(loaded: LoadedData, world: GameState) -> None:
    from tst.sim.finserv.actions import charter_months

    b, d = loaded.balance, loaded.game_data
    wait = charter_months(world, NA, b, d)
    p = project(world, PLAYER, Order("charter", NA), b, d)
    bank = b.finserv.bank
    assert p.flows[0][0] == bank.charter_fee_cents + bank.charter_capital_cents
    assert all(capital == came == 0.0 for capital, _, came in p.flows[1:wait])
    assert p.flows[wait][0] > 0  # the bank opens and its deposits ask for capital


def test_a_plant_that_queues_for_the_grid_says_so(loaded: LoadedData, world: GameState) -> None:
    b, d = loaded.balance, loaded.game_data
    order = Order("power_plant", NA, what="solar_storage", size=100)
    grid = project(world, PLAYER, order, b, d)
    site = project(world, PLAYER, replace(order, on_site=True), b, d)
    assert any("The grid takes about" in a for a in grid.assumptions)
    assert not any("The grid takes about" in a for a in site.assumptions)

    def first(p: Project) -> int:
        return next(i for i, f in enumerate(p.flows) if f[2] != 0)

    assert first(grid) > first(site)


@pytest.mark.parametrize("good", ["lithium_carbonate", "cobalt", "battery_cells"])
def test_usual_shocks_are_what_the_price_walk_gives(loaded: LoadedData, good: str) -> None:
    """The factor a preview uses is the mean log price of the engine's own walk (33.1)."""
    b, d = loaded.balance, loaded.game_data
    assert d.commodities is not None
    top = d.commodities.good(good).top_share
    gen = RngFactory(7).stream(0, "commodity")
    logs = []
    for _ in range(600):
        month = GoodMonth(good, 0, index=1.0, base=1.0, change=0.0, allocation=1.0)
        for turn in range(1, 61):
            draw = Draws(float(gen.standard_normal()), *(float(u) for u in gen.random(5)))
            month = step_commodity(month, turn, draw, 1.0, b.commodity.vol[good], top, b.commodity)
        logs.append(math.log(month.index))
    assert math.exp(sum(logs) / len(logs)) == pytest.approx(swings(good, b, d), rel=0.05)


def _project(**kw: Any) -> Project:
    base: dict[str, Any] = {
        "kind": "x",
        "title": "X",
        "unit": "customers",
        "fixed_cents": 100.0,
        "margin_cents": 10.0,
        "limit": 1000.0,
        "limit_label": "the market",
        "expected": 50.0,
        "capex_cents": 1000,
        "flows": ((1000.0, 0.0, 0.0),) + ((0.0, 100.0, 300.0),) * 40,
        "assumptions": ("a",),
    }
    return Project(**{**base, **kw})


def test_the_verdicts(loaded: LoadedData, world: GameState) -> None:
    b, d = loaded.balance, loaded.game_data

    def said(cash: int, **kw: Any) -> str:
        return preview(_project(**kw), world, PLAYER, cash, b, d).verdict

    assert said(10_000) == "affordable"
    assert said(400) == "raise"
    assert said(10) == "beyond" and said(0) == "beyond"
    assert said(10_000, margin_cents=0.0) == "loses"
    assert said(10_000, limit=5.0) == "never"
    assert said(10_000, flows=((1000.0, 0.0, 0.0),) + ((0.0, 100.0, 50.0),) * 40) == "never"
    v = preview(_project(), world, PLAYER, 10_000, b, d)
    assert (v.scale, v.scale_share, v.months, v.need_cents) == (10.0, 0.01, 2, 1000)
    assert preview(_project(limit=float("inf")), world, PLAYER, 1, b, d).limit is None


money = st.floats(min_value=0, max_value=1e9)


@given(st.lists(st.tuples(money, money, money), min_size=1, max_size=60))
def test_the_need_covers_every_month(flows: list[tuple[float, float, float]]) -> None:
    """With the need in the bank, no month ends below zero; and it is the least that does it."""
    need = deepest(flows)
    left = need
    lowest = need
    for capital, running, came in flows:
        left += came - running - capital
        lowest = min(lowest, left)
    assert lowest >= -1e-3 * max(1.0, need)
    assert need == 0 or lowest <= 1e-3 * max(1.0, need)
    months = pays_its_way(flows)
    assert months is None or 1 <= months <= len(flows)


def test_how_money_and_units_read() -> None:
    assert short_money(9_060_000_000) == "$90.6M"
    assert short_money(35_000_000) == "$350K"
    assert short_money(699) == "$6.99"
    assert units(12_345.6, "customers") == "12,346 customers"
    assert units(2.5, "launches a year") == "2.5 launches a year"
    assert units(1_000_000, "$ of peak sales a year") == "$1M of peak sales a year"
