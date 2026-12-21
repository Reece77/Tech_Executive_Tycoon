"""M71 sub-task 2 (playtest 7, P2 and P14): warnings and the stop rules' watch
(tst.sim.alerts; formulas.md 42.7)."""

from __future__ import annotations

from dataclasses import replace

import tst.sim.actions  # noqa: F401  (the action registry first: fx.cfo imports it)
from tests.helpers import fresh_game, with_product
from tst.loader import LoadedData
from tst.sim.alerts import Alert, Watch, alerts, observe, start_watch
from tst.sim.finserv import banks
from tst.sim.finserv.models import Bank
from tst.sim.state import GameState
from tst.sim.state import with_product as put_product
from tst.sim.telecom.models import NetworkMonth, RadioNetwork
from tst.sim.whatnext import what_next

RICH = 10**13  # cash far above any month's costs


def _keys(found: tuple[Alert, ...]) -> list[str]:
    return [a.key for a in found]


def _bank(state: GameState, equity: int) -> GameState:
    """A chartered bank with $10M of mortgages (risk weight 0.35: RWA $3.5M) and `equity`."""
    loans = 1_000_000_000
    bank = Bank(
        id=1,
        company_id=1,
        region="north_america",
        status="chartered",
        applied_turn=state.turn - 20,
        charter_turn=state.turn - 2,
        loans=(("mortgage", loans),),
        consumer_deposits_cents=loans - equity,
    )
    return state.evolve(finserv=replace(state.finserv, banks=(bank,)))


def test_capital_under_the_minimum_is_flagged_and_warned_a_point_before(
    loaded: LoadedData,
) -> None:
    """P14: CET1 2.8% under the 4.5% minimum froze dividends with no inbox or What next item
    (the minimum is the one in force: 2% in 2010)."""
    state = fresh_game(loaded)
    floor = banks.minimum(state.turn, loaded.game_data)  # the minimum in force this month
    rwa = 350_000_000

    def at(ratio: float) -> GameState:
        return _bank(state, round(ratio * rwa))

    breach = at(floor - 0.017)
    found = alerts(breach, RICH, loaded.balance, loaded.game_data)
    assert _keys(found) == ["capital_breach:1"] and f"{floor - 0.017:.1%}" in found[0].text
    near = at(floor + 0.005)  # within a point
    assert _keys(alerts(near, RICH, loaded.balance, loaded.game_data)) == ["capital_near:1"]
    assert alerts(at(floor + 0.012), RICH, loaded.balance, loaded.game_data) == ()
    items = what_next(breach, RICH, loaded.balance, loaded.game_data)
    assert [i.key for i in items].count("capital_breach") == 1
    assert "bank_capital" not in [i.key for i in items]  # said once


def test_an_unstaffed_product_and_low_cash_are_alerts(loaded: LoadedData) -> None:
    state = with_product(fresh_game(loaded), name="Ledger")
    (product,) = state.company_products(1)
    rotting = put_product(state, replace(product, rotting=True))
    found = alerts(rotting, RICH, loaded.balance, loaded.game_data)
    assert _keys(found) == [f"unstaffed:{product.id}"] and "Ledger" in found[0].text
    items = what_next(rotting, RICH, loaded.balance, loaded.game_data)
    assert [i.key for i in items].count("unstaffed") == 1
    assert "rotting" not in [i.key for i in items]  # the COO's line is the same product
    assert "cash_low" in _keys(alerts(state, 1, loaded.balance, loaded.game_data))


def test_a_network_with_no_subscribers_counts_its_idle_months(loaded: LoadedData) -> None:
    """P2: towers and fibre sat live with no subscribers for five years, nothing flagged."""
    state = fresh_game(loaded)
    t = state.turn
    radio = RadioNetwork(facility_id=99, company_id=1, region="east_asia", generation="4g",
                         vendor="samsung")  # fmt: skip

    def month(turn: int, subs: float) -> NetworkMonth:
        return NetworkMonth(turn, 1, "east_asia", 2500, 0.3, "4g", 1e6, 0.0, 0.0, subs, 0, 10**8)

    months = (month(t - 4, 10.0), month(t - 3, 0.0), month(t - 2, 0.0), month(t - 1, 0.0))
    idle = state.evolve(telecom=replace(state.telecom, radios=(radio,), months=months))
    (alert,) = alerts(idle, RICH, loaded.balance, loaded.game_data)
    assert (alert.key, alert.idle_months) == ("idle_network:east_asia", 3)
    assert "idle_network" in [
        i.key for i in what_next(idle, RICH, loaded.balance, loaded.game_data)
    ]
    busy = state.evolve(telecom=replace(state.telecom, radios=(radio,), months=months[:1]))
    assert alerts(busy, RICH, loaded.balance, loaded.game_data) == ()


def _alert(key: str, kind: str, months: int | None = None) -> Alert:
    return Alert(key, kind, f"{key} happened.", "screen", idle_months=months)  # type: ignore[arg-type]


def test_the_watch_stops_only_for_what_starts_while_away(loaded: LoadedData) -> None:
    balance = loaded.balance
    known = _alert("unstaffed:1", "unstaffed")
    watch = start_watch((known,), 16, balance)
    # what was there when the player pressed does not stop the run
    watch, stop = observe(watch, (known,), 16, balance)
    assert stop is None
    # a new one does, at once
    _, stop = observe(watch, (known, _alert("capital_near:1", "capital_near")), 16, balance)
    assert stop is not None and stop.key == "capital_near:1"
    # an idle facility after `idle_months` months idle seen while away (3)
    idle = _alert("idle_facility:5", "idle_facility")
    for month in (1, 2, 3):
        watch, stop = observe(watch, (known, idle), 16, balance)
        assert (stop is not None) == (month == balance.holiday.idle_months)
    assert stop is not None and "idle 3 months" in stop.text
    # a network already idle 3 months by its history when pressed is known
    assert start_watch((_alert("idle_network:x", "idle_network", 3),), 1, balance).known
    assert not start_watch((_alert("idle_network:x", "idle_network", 2),), 1, balance).known


def test_headcount_falling_by_a_quarter_stops_the_run(loaded: LoadedData) -> None:
    """Pc13: Holiday shrank the company from 16 to 4 people with nothing flagged."""
    balance = loaded.balance
    watch = Watch(frozenset(), (), 16)
    assert observe(watch, (), 13, balance)[1] is None
    _, stop = observe(watch, (), 12, balance)
    assert stop is not None and stop.text.startswith("Headcount fell from 16 to 12")
