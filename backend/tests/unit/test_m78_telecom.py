"""M78 (formulas.md 72.1, 72.3, 72.4): a network sells to the people it covers, MVNOs on a network
owner's capacity, and a network in one city."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import tst.sim.actions  # noqa: F401
from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.errors import InsufficientCashError, TelecomRuleError
from tst.sim.facilities.models import Facility
from tst.sim.ledger import CASH, USD
from tst.sim.platforms.phase import Effects
from tst.sim.products.models import Product, ProductSegment
from tst.sim.products.phases import reach_bands, run_markets
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_company, with_facility, with_product, with_segments
from tst.sim.telecom import demand, history, mvno, regulation, services
from tst.sim.telecom import networks as nw
from tst.sim.telecom.actions import (
    BuildTowers,
    EndMvno,
    LeaseCitySpectrum,
    StartMvno,
    apply_telecom,
)
from tst.sim.telecom.data import file
from tst.sim.telecom.models import RadioNetwork, SpectrumLicence

PLAYER = 1
PID = 9001
NA = "north_america"
RICH = {(PLAYER, CASH, USD): 10**13}


def _world(loaded: LoadedData, year: int = 2016) -> GameState:
    """January of `year` with the telecom markets and their operators at that date."""
    b, d = loaded.balance, loaded.game_data
    state = replace(fresh_game(loaded), turn=ym_to_turn(year, 1))
    return history.pin(demand.set_demand(state, b, d), b, d)


def _founder(state: GameState) -> int:
    who = state.founder_of(PLAYER)
    assert who is not None
    return who.id


def _line(state: GameState, customers: float = 0.0) -> GameState:
    p = Product(
        id=PID,
        company_id=PLAYER,
        category="mobile",
        name="Nova Mobile",
        status="live",
        quality=70.0,
        feature_points=0.0,
        brand=60.0,
        marketing_budget_cents=0,
        created_turn=state.turn,
        launched_turn=state.turn,
        held_feature=70.0,
    )
    return with_segments(
        with_product(state, p), [ProductSegment(PID, "telecom_consumer", 4000, customers)], []
    )


def _sites(state: GameState, n: int, region: str = NA) -> GameState:
    f = Facility(
        id=8001,
        company_id=PLAYER,
        kind="tower",
        region=region,
        capacity=n,
        on_time=n,
        ordered_turn=0,
        ready_turn=0,
        late_turn=0,
        capex_cents=0,
        input_index=1.0,
        capex_paid_cents=0,
        status="live",
    )
    state = with_facility(state, f)
    rec = RadioNetwork(8001, PLAYER, region, "g4", "ericsson")
    return state.evolve(telecom=replace(state.telecom, radios=(rec,)))


def _licence(area: str, region: str = NA, band: str = "low", **more: object) -> SpectrumLicence:
    return SpectrumLicence(1, PLAYER, region, area, band, 40.0, 0, 10**9, 0, 180, **more)  # type: ignore[arg-type]


def _licensed(state: GameState, *licences: SpectrumLicence) -> GameState:
    return state.evolve(telecom=replace(state.telecom, licences=licences))


def _won(state: GameState, loaded: LoadedData, reach: float | None) -> tuple[float, float]:
    """(the line's new customers, everyone's customers) after a month at a reach."""
    keys = [(PID, NA), (PID, "")]
    fx = Effects(reach_share={k: reach for k in keys}) if reach is not None else None
    out = run_markets(state, RngFactory(5), loaded.balance, loaded.game_data, fx)
    mine = next(s for s in out.state.segments_of(PID) if s.segment == "telecom_consumer")
    mobile = {p.id for p in state.products if p.category == "mobile"}
    everyone = sum(
        s.customers
        for s in out.state.product_segments
        if s.product_id in mobile and s.segment == "telecom_consumer"
    )
    return mine.customers, everyone


# --- 72.1 reach --------------------------------------------------------------------------


@given(st.dictionaries(st.integers(1, 6), st.floats(0.0, 0.999), max_size=5))
@settings(max_examples=60, deadline=None)
def test_the_bands_split_everyone_once(reach: dict[int, float]) -> None:
    bands = reach_bands(reach)
    assert sum(share for share, _ in bands) == pytest.approx(1.0)
    assert all(share > 0 for share, _ in bands)
    for pid, r in reach.items():
        assert sum(share for share, there in bands if pid in there) == pytest.approx(r)


def test_a_line_wins_in_proportion_to_the_people_it_reaches(loaded: LoadedData) -> None:
    """Before M78 a line covering a tenth of a region won a thousandth of its customers."""
    state = _line(_world(loaded))
    full, _ = _won(state, loaded, None)
    tenth, everyone = _won(state, loaded, 0.1)
    none, without = _won(state, loaded, 0.0)
    assert full > 100
    assert tenth == pytest.approx(0.1 * full, rel=1e-6)
    assert none == 0.0
    assert everyone >= without  # the rivals keep and win the buyers it cannot serve


def test_full_reach_is_exactly_the_month_without_it(loaded: LoadedData) -> None:
    state = _line(_world(loaded))
    b, d = loaded.balance, loaded.game_data
    plain = run_markets(state, RngFactory(5), b, d, Effects())
    same = run_markets(state, RngFactory(5), b, d, Effects(reach_share={(PID, "europe"): 0.5}))
    assert plain.state == same.state


def test_a_licence_area_needs_its_own_share_of_the_grid(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    korea = file(d).region("east_asia").area("south_korea")
    assert korea is not None
    grid = nw.sites_needed("low", "east_asia", b, d)
    whole = round(grid * korea.share) + 1
    state = _licensed(
        _sites(_world(loaded), whole, "east_asia"), _licence("south_korea", "east_asia")
    )
    assert nw.network(state, PLAYER, "east_asia", b, d).coverage == pytest.approx(korea.share)
    quarter = _licensed(
        _sites(_world(loaded), whole // 4, "east_asia"), _licence("south_korea", "east_asia")
    )
    half = nw.network(quarter, PLAYER, "east_asia", b, d).coverage
    assert half == pytest.approx(korea.share / 2, rel=0.01)


def test_a_country_licences_obligation_is_met_by_covering_that_country(loaded: LoadedData) -> None:
    """Before M78 a country's obligation was read as a share of its whole region: a full Korean
    network was fined for covering 3% of East Asia."""
    b, d = loaded.balance, loaded.game_data
    korea = file(d).region("east_asia").area("south_korea")
    assert korea is not None
    whole = round(nw.sites_needed("low", "east_asia", b, d) * korea.share) + 1
    world = _world(loaded)
    lic = _licence("south_korea", "east_asia", obligation=0.7, obligation_turn=world.turn)
    met = _licensed(_sites(world, whole, "east_asia"), lic)
    assert regulation.obligations_month(met, b, d)[1] == []
    short = _licensed(_sites(world, whole // 4, "east_asia"), lic)
    assert regulation.obligations_month(short, b, d)[1] != []


def test_customers_are_at_most_the_people_reached(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _licensed(_sites(_world(loaded), 2500), _licence("united_states"))
    market = state.market("mobile", "telecom_consumer")
    assert market is not None
    cap = nw.network(state, PLAYER, NA, b, d).coverage * market.addressable
    over = services.trim_to_capacity(_line(state, cap * 2), b, d)
    assert over.segments_of(PID)[0].customers == pytest.approx(cap)
    under = _line(state, cap / 2)
    assert services.trim_to_capacity(under, b, d) == under


# --- 72.3 MVNOs --------------------------------------------------------------------------


def _host(state: GameState, loaded: LoadedData, region: str = NA) -> int:
    return mvno.hosts(state, region, NA, loaded.balance, loaded.game_data)[0][0]


def _mvno(state: GameState, loaded: LoadedData) -> GameState:
    action = StartMvno(_founder(state), NA, _host(state, loaded))
    return apply_telecom(state, action, RICH, loaded.balance, loaded.game_data).state


def test_an_mvno_sells_without_spectrum_or_towers(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _line(_world(loaded))
    assert services.effects(None, state, b, d).reach(PID, NA) == 0.0  # type: ignore[union-attr]
    out = apply_telecom(state, StartMvno(_founder(state), NA, _host(state, loaded)), RICH, b, d)
    assert sum(x.amount for x in out.entries[0].lines) == 0
    assert out.entries[0].lines[0].amount == b.scaleview.mvno.setup_cents
    fx = services.effects(None, out.state, b, d)
    assert fx is not None
    assert fx.reach(PID, NA) == b.scaleview.mvno.coverage
    assert fx.appeal(PID, NA) == pytest.approx(b.scaleview.mvno.appeal)
    assert fx.bonus(PID, NA) > 0  # the host's 4G
    assert fx.reach(PID, "europe") == 0.0  # only where it has an agreement


def test_the_wholesale_bill_leaves_a_thin_margin_and_shrinks_as_the_player_builds(
    loaded: LoadedData,
) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _mvno(_line(_world(loaded), 10_000.0), loaded)
    entries, revenue = services.books(state, b, d)
    bill = next(e for e in entries if e.memo.startswith("Wholesale"))
    rate = file(d).wholesale_share_at(NA, nw.year_of(state, b))
    assert bill.lines[0].amount == pytest.approx(10_000 * 4000 * rate, rel=1e-6)
    per_customer = revenue[(PLAYER, NA)] / 10_000
    assert 0 < per_customer < 0.25 * 4000  # thin: less than a quarter of the price
    built = _licensed(_sites(state, 5000), _licence("united_states"))
    smaller = next(e for e in services.books(built, b, d)[0] if e.memo.startswith("Wholesale"))
    assert smaller.lines[0].amount < 0.6 * bill.lines[0].amount


def test_an_mvno_is_refused_without_a_line_a_host_or_the_cash(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    world = _world(loaded)
    founder = _founder(world)
    host = _host(world, loaded)
    with pytest.raises(TelecomRuleError, match="needs a mobile line"):
        apply_telecom(world, StartMvno(founder, NA, host), RICH, b, d)
    state = _line(world)
    with pytest.raises(TelecomRuleError, match="choose an operator"):
        apply_telecom(state, StartMvno(founder, NA, PLAYER), RICH, b, d)
    with pytest.raises(InsufficientCashError):
        apply_telecom(state, StartMvno(founder, NA, host), {}, b, d)
    signed = _mvno(state, loaded)
    with pytest.raises(TelecomRuleError, match="already"):
        _mvno(signed, loaded)
    ended = apply_telecom(signed, EndMvno(founder, NA), RICH, b, d).state
    assert ended.scale.mvnos == ()


def test_a_gone_hosts_agreement_moves_to_the_next_operator(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _mvno(_line(_world(loaded)), loaded)
    first = state.scale.mvnos[0].host_id
    gone = with_company(state, replace(state.company(first), failed_turn=state.turn))
    moved, entries, logs = mvno.month(gone, NA, b, d)
    assert moved.scale.mvnos[0].host_id not in (first, PLAYER)
    assert logs[0].template == "mvno_host_changed"
    assert entries[0].lines[0].amount == b.scaleview.mvno.monthly_cents


# --- 72.4 one city -----------------------------------------------------------------------


def test_one_city_needs_about_its_own_share_of_the_grid(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _line(_world(loaded))
    out = apply_telecom(state, LeaseCitySpectrum(_founder(state), "austin", "low"), RICH, b, d)
    paid = -next(x.amount for x in out.entries[0].lines if x.account == CASH)
    assert 0 < paid < 5_000_000_00  # a city's spectrum costs millions, not billions
    town = file(d).city("austin")
    assert town is not None
    net = nw.network(_sites(out.state, 100), PLAYER, NA, b, d)
    assert net.coverage == pytest.approx(town.share)  # the smallest order covers Austin


def test_a_city_lease_adds_nothing_where_the_country_is_licensed(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _line(_world(loaded))
    founder = _founder(state)
    leased = apply_telecom(state, LeaseCitySpectrum(founder, "austin", "low"), RICH, b, d).state
    both = _licensed(leased, *leased.telecom.licences, replace(_licence("united_states"), id=2))
    assert nw.spectrum(both, PLAYER, NA, d)[0]["low"] == pytest.approx(0.66)
    with pytest.raises(TelecomRuleError, match="already covers"):
        apply_telecom(both, LeaseCitySpectrum(founder, "seattle", "low"), RICH, b, d)
    with pytest.raises(TelecomRuleError, match="already lease"):
        apply_telecom(leased, LeaseCitySpectrum(founder, "austin", "low"), RICH, b, d)
    with pytest.raises(TelecomRuleError, match="administratively"):
        apply_telecom(state, LeaseCitySpectrum(founder, "shenzhen", "low"), RICH, b, d)


def test_towers_in_the_city_are_ordered_there(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _world(loaded)
    order = BuildTowers(_founder(state), NA, 100, "g4", "ericsson", city="austin")
    out = apply_telecom(state, order, RICH, b, d).state
    assert out.facilities[-1].city == "austin"
