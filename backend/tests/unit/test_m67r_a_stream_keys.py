"""M67r-A sub-task 6 (review 11 item 35, finding F42): older streams key an entity's draws by its
stable identity, never a list position (ADR-0013 as amended by M57r-A and M67r-A).

Insertion and reorder tests: reversing a data list, or inserting an unrelated item before an
entity, leaves that entity's draws (and so its outcome) unchanged. A spy factory records the keys
each stream is asked for, so a test can also check the key part is text_key(the entity's key)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest

import tst.sim.actions  # noqa: F401  (robotics.actions is imported through the actions package)
from tests.helpers import fresh_game
from tests.world_helpers import world_state
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.commodities import commodity
from tst.sim.data_models import GameData
from tst.sim.fabs import nodes as nd
from tst.sim.facilities import goods
from tst.sim.facilities.models import Facility
from tst.sim.finance import macro
from tst.sim.ledger import apply_entries
from tst.sim.mining import risk
from tst.sim.power import outages, paths
from tst.sim.products.models import Product
from tst.sim.research.models import ResearchLead
from tst.sim.rivals import startups
from tst.sim.rng import RngFactory, text_key
from tst.sim.robotics import draws as robo_draws
from tst.sim.robotics import robotaxi as rt
from tst.sim.robotics.models import Depot, Zone
from tst.sim.state import GameState, with_facility, with_product, with_research_lead
from tst.sim.world import data as wd
from tst.sim.world import decide, operate

PLAYER = 1
SEED = 5
UNRELATED = "zz_unrelated"  # an item inserted before the others: it must move nothing


class Spy(RngFactory):
    """The game's factory, recording each (turn, stream, key) it is asked for."""

    def __init__(self, master_seed: int) -> None:
        super().__init__(master_seed)
        self.calls: list[tuple[int, str, tuple[int, ...]]] = []

    def stream(self, turn: int, name: str, *key: int) -> np.random.Generator:
        self.calls.append((turn, name, key))
        return super().stream(turn, name, *key)

    def keys(self, name: str) -> set[tuple[int, ...]]:
        return {k for _, n, k in self.calls if n == name}


def _with_regions_reversed(data: GameData) -> GameData:
    return data.model_copy(update={"regions": tuple(reversed(data.regions))})


def _first_with_new_key(items: tuple[Any, ...]) -> tuple[Any, ...]:
    """The list reversed, with a copy of its first item under an unrelated key in front."""
    return (items[0].model_copy(update={"key": UNRELATED}), *reversed(items))


# --- robotaxi city (review 10 named it) -------------------------------------------------------


def _robotaxi_state(loaded: LoadedData, turn: int) -> GameState:
    """An L4-capable player with a large active San Francisco zone and a depot (as M39's tests)."""
    b = loaded.balance
    state = replace(fresh_game(loaded), turn=turn)
    level = b.vehicles.levels["l4"]
    state = with_research_lead(state, ResearchLead(PLAYER, b.vehicles.domain, level.lead + 1))
    pid, ids = state.next_ids.take("product")
    model = Product(
        id=pid,
        company_id=PLAYER,
        category="ai_models",
        name="Driver",
        status="live",
        quality=level.ai_quality + 5,
        feature_points=100.0,
        brand=40.0,
        marketing_budget_cents=0,
        created_turn=state.turn,
        launched_turn=state.turn,
    )
    state = replace(with_product(state, model), next_ids=ids)
    sid, ids = state.next_ids.take("product")
    service = replace(model, id=sid, category="mobility", name="Ride", quality=60.0)
    state = replace(with_product(state, service), next_ids=ids)
    cars = 3000
    zone = Zone(
        id=1,
        product_id=sid,
        company_id=PLAYER,
        city="san_francisco",
        size="large",
        status="active",
        applied_turn=state.turn - 6,
        approved_turn=state.turn - 1,
        cars=cars,
        capex_cents=cars * 10_000_000,
    )
    depot = Facility(
        id=9100,
        company_id=PLAYER,
        kind="depot",
        region="north_america",
        capacity=cars,
        on_time=cars,
        ordered_turn=0,
        ready_turn=0,
        late_turn=0,
        capex_cents=cars * 6_000_000,
        input_index=1.0,
        capex_paid_cents=cars * 6_000_000,
        status="live",
        yield_rate=0.95,
    )
    state = replace(state, zones=(zone,))
    return replace(with_facility(state, depot), depots=(Depot(depot.id, PLAYER, "san_francisco"),))


def test_robotaxi_incidents_ignore_the_city_order(loaded: LoadedData) -> None:
    """A zone's incidents are keyed by its city's key (was robotics.yaml's city_index): reversing
    the cities and inserting an unrelated city first leaves every month's incidents the same."""
    b, d = loaded.balance, loaded.game_data
    assert d.robotics is not None
    taxi = d.robotics.robotaxi
    moved_taxi = taxi.model_copy(update={"cities": _first_with_new_key(taxi.cities)})
    moved = d.model_copy(
        update={"robotics": d.robotics.model_copy(update={"robotaxi": moved_taxi})}
    )
    assert [c.key for c in moved_taxi.cities].index("san_francisco") != [
        c.key for c in taxi.cities
    ].index("san_francisco")
    incidents = 0
    for turn in range(ym_to_turn(2027, 3), ym_to_turn(2027, 9)):
        state = _robotaxi_state(loaded, turn)
        spy = Spy(SEED)
        first = rt.zones_month(state, spy, b, d)
        again = rt.zones_month(state, RngFactory(SEED), b, moved)
        assert first == again, turn
        incidents += len(first[0].robo_incidents)
        assert (robo_draws.INCIDENT, 1, text_key("san_francisco")) in spy.keys("robotics")
    assert incidents > 0, "the test needs incidents to tell the keys apart"
    for c in taxi.cities:
        assert robo_draws.incident_city_key(c.key) == text_key(c.key)


# --- supply goods, commodities and power prices ------------------------------------------------


def test_supply_goods_ignore_the_file_order(loaded: LoadedData) -> None:
    """Each good's supply month is keyed by the good's key (was its components_history.yaml
    position): reversing the goods and inserting an unrelated one first moves no good's month."""
    b, d = loaded.balance, loaded.game_data
    assert d.components is not None
    moved_goods = _first_with_new_key(d.components.goods)
    moved = d.model_copy(
        update={"components": d.components.model_copy(update={"goods": moved_goods})}
    )
    for turn in (ym_to_turn(2026, 1), ym_to_turn(2027, 6)):
        state = replace(fresh_game(loaded), turn=turn)
        spy = Spy(SEED)
        first = goods.supply_phase(state, spy, b, d)
        again = goods.supply_phase(state, RngFactory(SEED), b, moved)
        for g in d.components.goods:
            assert first.good_month(g.key) == again.good_month(g.key), (turn, g.key)
        assert spy.keys("supply") == {(text_key(g.key),) for g in d.components.goods}


def test_commodity_and_power_prices_ignore_the_file_order(loaded: LoadedData) -> None:
    """Commodity (0, text_key(good)) and power (1, text_key(region)) prices after 2025: reversing
    commodities.yaml's and power's history lists changes no month."""
    b, d = loaded.balance, loaded.game_data
    assert d.commodity_history is not None and d.power_history is not None
    moved = d.model_copy(
        update={
            "commodity_history": d.commodity_history.model_copy(
                update={"goods": tuple(reversed(d.commodity_history.goods))}
            ),
            "power_history": d.power_history.model_copy(
                update={"regions": tuple(reversed(d.power_history.regions))}
            ),
        }
    )
    state = replace(fresh_game(loaded), turn=ym_to_turn(2027, 2))
    spy = Spy(SEED)
    assert commodity.months(state, spy, b, d) == commodity.months(state, RngFactory(SEED), b, moved)
    keys = spy.keys("commodity")
    assert {(commodity.COMMODITY_KEY, text_key(h.key)) for h in d.commodity_history.goods} <= keys
    assert all(k[1] >= 2**16 for k in keys), "no position-sized key part is left"


# --- region risk, power regions ----------------------------------------------------------------


def test_region_risk_ignores_the_region_order(loaded: LoadedData) -> None:
    """Resource nationalism after 2025 is keyed by text_key(region) (was regions.yaml's index)."""
    b, d = loaded.balance, loaded.game_data
    moved = _with_regions_reversed(d)
    spy = Spy(SEED)
    events = []
    for turn in range(ym_to_turn(2026, 1), ym_to_turn(2036, 1)):
        first = risk.region_events(spy, turn, b, d)
        assert sorted(first) == sorted(risk.region_events(RngFactory(SEED), turn, b, moved))
        events += first
    assert events, "ten years bring at least one event to compare"
    assert spy.keys("region_risk") == {(text_key(r),) for r in d.region_keys}


def test_power_regions_ignore_the_region_order(loaded: LoadedData) -> None:
    """A region's grid outage (0, text_key(region), 0) and yearly path (0, text_key(region), 1)
    (were power.yaml's region positions): reversing the regions changes neither."""
    b, d = loaded.balance, loaded.game_data
    assert d.power is not None
    moved = d.model_copy(
        update={"power": d.power.model_copy(update={"regions": tuple(reversed(d.power.regions))})}
    )
    start = ym_to_turn(2026, 1)
    state = replace(fresh_game(loaded), turn=start)
    spy = Spy(SEED)
    first = paths.paths_month(state, spy, b, d)
    again = paths.paths_month(state, RngFactory(SEED), b, moved)
    assert sorted(first.region_paths, key=lambda p: p.region) == sorted(
        again.region_paths, key=lambda p: p.region
    )
    hits_a: set[tuple[int, str]] = set()
    hits_b: set[tuple[int, str]] = set()
    for turn in range(start, start + 36):
        s = replace(first, turn=turn)
        a, _ = outages.outages_month(s, spy, b, d)
        z, _ = outages.outages_month(s, RngFactory(SEED), b, moved)
        hits_a |= {(o.turn, o.region) for o in a.grid_outages}
        hits_b |= {(o.turn, o.region) for o in z.grid_outages}
    assert hits_a == hits_b
    regions = {text_key(r.key) for r in d.power.regions}
    assert {k for k in spy.keys("power") if k[0] == outages.REGION_FAMILY} == {
        (outages.REGION_FAMILY, r, tag)
        for r in regions
        for tag in (paths.PATH_TAG, outages.OUTAGE_TAG)
    }


# --- macro, rival startups and entrants -------------------------------------------------------


def test_macro_indicators_are_keyed_by_name() -> None:
    """Each indicator's draw is keyed by text_key(its name), the downturn's by text_key("downturn")
    (were 0-3 and 99)."""
    names = {
        macro.RATE: "base_rate",
        macro.CLIMATE: "climate",
        macro.CONFIDENCE: "confidence",
        macro.AI: "ai_index",
    }
    assert {macro.INDICATOR_KEYS[k] for k in names} == {text_key(n) for n in names.values()}
    assert text_key("downturn") == macro.DOWNTURN_KEY
    turn = ym_to_turn(2027, 1)
    spy = Spy(SEED)
    z, u = macro.draws(spy, turn)
    expect = tuple(
        float(RngFactory(SEED).stream(turn, "macro", text_key(names[k])).standard_normal())
        for k in (macro.RATE, macro.CLIMATE, macro.CONFIDENCE, macro.AI)
    )
    assert z == expect
    assert u == float(RngFactory(SEED).stream(turn, "macro", text_key("downturn")).random())
    assert spy.keys("macro") == {(text_key(n),) for n in (*names.values(), "downturn")}


def test_rival_spawn_is_keyed_by_category(loaded: LoadedData) -> None:
    """A category's founding draw is keyed by text_key(category key) (was categories.yaml's
    position): with the categories reversed each category is asked for the same key."""
    b, d = loaded.balance, loaded.game_data
    moved = d.model_copy(update={"categories": tuple(reversed(d.categories))})
    state = replace(fresh_game(loaded), turn=ym_to_turn(2012, 5))
    first, again = Spy(SEED), Spy(SEED)
    startups.found_startups(state, first, b, d)
    startups.found_startups(state, again, b, moved)
    keys = first.keys("rival_spawn")
    assert keys, "some category may found a startup"
    assert keys <= {(text_key(c.key),) for c in d.categories}
    assert keys == again.keys("rival_spawn")


def test_an_entrants_people_ignore_the_list_order(loaded: LoadedData) -> None:
    """A scheduled entrant's people are keyed by text_key(its name) (was its entrants.yaml
    position): Square's are the same with the list reversed and an unrelated entrant first."""
    b, d = loaded.balance, loaded.game_data
    square = next(e for e in d.entrants if e.name == "Square")
    other = square.model_copy(update={"name": "Unrelated Co"})
    moved = d.model_copy(update={"entrants": (other, *reversed(d.entrants))})
    state = replace(fresh_game(loaded), turn=ym_to_turn(square.year, square.month))
    first, again = Spy(SEED), Spy(SEED)
    a, _, _ = startups.found_entrants(state, first, b, d)
    z, _, _ = startups.found_entrants(state, again, b, moved)
    assert (text_key("Square"),) in first.keys("entrants")
    assert first.keys("entrants") == again.keys("entrants") - {(text_key("Unrelated Co"),)}

    def people(s: GameState) -> list[tuple[str, str]]:
        company = next(c for c in s.companies if c.name == "Square")
        staff = {e.person_id for e in s.staff(company.id)}
        return sorted((p.first_name, p.last_name) for p in s.people if p.id in staff)

    assert people(a) == people(z)


# --- chain companies' capex (world) and fab timelines ------------------------------------------


def test_world_capex_draws_are_keyed_by_good(loaded: LoadedData, monkeypatch: Any) -> None:
    """A chain company's December capex for a good is keyed (0, *rival key, text_key(good)) (was
    the good's position in the goods list): the same keys with the goods list reversed."""
    b, d = loaded.balance, loaded.game_data
    state, balances = world_state(loaded, seed=3, turn=ym_to_turn(2026, 12))
    state, entries, _ = operate.operate(state, b, d, balances)
    balances = apply_entries(balances, entries)
    first = Spy(3)
    out = decide.decide(state, first, b, d, balances)
    names = wd.all_goods(d)
    monkeypatch.setattr(wd, "all_goods", lambda data: tuple(reversed(names)))
    again = Spy(3)
    decide.decide(state, again, b, d, balances)
    capex = {k for k in first.keys("world") if k[0] == 0}
    assert capex, "a tight December draws capex"
    assert {k[-1] for k in capex} <= {text_key(g) for g in names}
    assert capex == {k for k in again.keys("world") if k[0] == 0}
    assert out[0].world_facilities != state.world_facilities


def test_fab_timeline_ignores_the_foundry_order(loaded: LoadedData) -> None:
    """A foundry's lag (3, text_key(foundry), text_key(node)) and growth (4, text_key(foundry))
    were keyed by its nodes.yaml position: reversing the foundries and inserting an unrelated
    one first moves no foundry's dates or capacity growth."""
    b, d = loaded.balance, loaded.game_data
    assert d.nodes is not None
    nodes = d.nodes
    moved = nodes.model_copy(update={"foundries": _first_with_new_key(nodes.foundries)})
    first = nd.build(SEED, nodes, b.fab)
    again = nd.build(SEED, moved, b.fab)
    later = {f.key for f in nodes.future}
    for f in nodes.foundries:
        for node in later:
            assert first.reach.get((f.key, node)) == again.reach.get((f.key, node)), (f.key, node)
    assert {k: v for k, v in again.growth.items() if k[0] != UNRELATED} == first.growth
    assert any(again.reach.get((UNRELATED, n)) is not None for n in later)


@pytest.mark.parametrize("name", ["north_america", "san_francisco", "tsmc", "Square"])
def test_a_key_part_is_its_text_key(name: str) -> None:
    """The key parts above are sim.rng.text_key (48 bits, pinned in test_m57r_a_rng_keys)."""
    assert 2**16 <= text_key(name) < 2**48
