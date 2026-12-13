"""M50c (formulas.md 60.8-60.11): the 1995 start, its history back to January 1995, the boom
joining M50b's bust without a seam at January 2000, and the 1995 world's companies."""

from __future__ import annotations

import itertools
from dataclasses import replace

import pytest

from tst.balance import m50
from tst.balance.game import Game
from tst.loader import LoadedData
from tst.sim.calendar import (
    HISTORY_START_TURN,
    START_YEARS,
    history_floor_turn,
    start_turn_of,
    ym_to_turn,
)
from tst.sim.data_models import on_sale_at_start
from tst.sim.finance import macro
from tst.sim.research import history_eras

DEC_1999 = ym_to_turn(1999, 12)
JAN_2000 = ym_to_turn(2000, 1)

# --- The calendar and the floor ----------------------------------------------------------------


def test_january_1995_is_turn_minus_180() -> None:
    assert START_YEARS[0] == 1995
    assert start_turn_of(1995) == HISTORY_START_TURN == -180
    assert [history_floor_turn(t) for t in (-180, -121, -120, -25, -24, 0)] == [
        -180,
        -180,
        -120,
        -120,
        -24,
        0,
    ]


def test_every_category_lists_growth_from_1995(loaded: LoadedData) -> None:
    years = list(range(1995, 2010))
    assert all(sorted(c.early_growth) == years for c in loaded.game_data.categories)


# --- Sub-task 3: the boom joins the bust without a seam -----------------------------------------


def _largest_step(series: list[float]) -> float:
    return max(abs(b - a) for a, b in itertools.pairwise(series))


def test_macro_history_has_no_seam_at_january_2000(loaded: LoadedData) -> None:
    """Each indicator's December 1999 to January 2000 step is no larger than its largest
    monthly step during 1995-1999 (the boom's own months)."""
    data = loaded.game_data
    months = [macro.history_month(t, data) for t in range(HISTORY_START_TURN, JAN_2000 + 1)]
    assert all(m is not None for m in months)
    for name in ("climate", "base_rate", "confidence"):
        values = [getattr(m, name) for m in months if m is not None]
        boom, seam = values[:-1], abs(values[-1] - values[-2])
        assert seam <= _largest_step(boom), (name, seam, _largest_step(boom))


def test_the_climate_rises_through_the_boom_to_the_bubble(loaded: LoadedData) -> None:
    data = loaded.game_data
    jan_1995 = macro.history_month(HISTORY_START_TURN, data)
    dec_1999 = macro.history_month(DEC_1999, data)
    jan_2000 = macro.history_month(JAN_2000, data)
    assert jan_1995 is not None and dec_1999 is not None and jan_2000 is not None
    assert jan_1995.climate < dec_1999.climate <= jan_2000.climate
    yearly = [
        sum(macro.history_month(ym_to_turn(y, m), data).climate for m in range(1, 13))  # type: ignore[union-attr]
        for y in range(1995, 2000)
    ]
    assert yearly == sorted(yearly)


def test_fx_has_no_seam_at_january_2000(loaded: LoadedData) -> None:
    """Every region's currency index and policy rate: the January 2000 step is no larger than
    the largest monthly step during 1995-1999."""
    fx = loaded.game_data.fx
    assert fx is not None and fx.first_year == 1995
    jan_2000 = (2000 - fx.first_year) * 12
    for region, index in fx.index.items():
        boom = [float(v) for v in index[: jan_2000 + 1]]
        assert abs(boom[-1] - boom[-2]) <= _largest_step(boom[:-1]), region
    for region, rates in fx.policy.items():
        boom = list(rates[: jan_2000 + 1])
        assert abs(boom[-1] - boom[-2]) <= max(_largest_step(boom[:-1]), 0.01), region


# --- Sub-task 4: the 1995 world's companies ----------------------------------------------------


@pytest.fixture(scope="module")
def game_1995() -> Game:
    return m50.start(1, 1995)


def test_a_1995_game_starts_at_minus_180(game_1995: Game) -> None:
    state = game_1995.state
    assert state.turn == -180
    assert state.mode is not None and state.mode.start_turn == -180


def test_netscape_is_the_1995_worlds_alone(game_1995: Game) -> None:
    assert "Netscape" in {c.name for c in game_1995.state.companies}
    for year in (2000, 2008, 2010):
        assert "Netscape" not in {c.name for c in m50.start(1, year).state.companies}


def test_the_webs_first_companies_launch_in_their_months(game_1995: Game) -> None:
    names = {p.name for p in game_1995.state.products}
    assert {"AOL", "Netscape Navigator"} <= names  # on sale in January 1995
    assert not {"Yahoo!", "eBay", "Google Search", "PayPal", "Sales Cloud", "QQ"} & names
    # a 2000 game has every one on sale from its first month, as before M50c
    later = {p.name for p in m50.start(1, 2000).state.products}
    assert {"Yahoo!", "eBay", "Google Search", "PayPal", "Sales Cloud", "QQ"} <= later


def test_entrants_of_1995_to_1999_wait_for_their_months(
    game_1995: Game, loaded: LoadedData
) -> None:
    founded = {c.name for c in game_1995.state.companies}
    nineties = [e for e in loaded.game_data.entrants if e.year < 2000]
    assert {e.name for e in nineties} == {"VeriSign", "Excite", "Inktomi", "Ask Jeeves", "E-Loan"}
    assert not {e.name for e in nineties} & founded


def test_the_hosted_software_era_opens_b2b_saas_in_march_1999(
    game_1995: Game, loaded: LoadedData
) -> None:
    data, balance = loaded.game_data, loaded.balance
    state = game_1995.state
    assert not history_eras.category_open(state, data, "b2b_saas")
    early = replace(state, turn=ym_to_turn(1999, 2))
    early, _ = history_eras.arrive_history_eras(early, data, balance)
    assert not history_eras.category_open(early, data, "b2b_saas")
    due = replace(early, turn=ym_to_turn(1999, 3))
    due, logs = history_eras.arrive_history_eras(due, data, balance)
    assert [a.key for a in due.era_arrivals] == ["hosted_software"]
    assert history_eras.category_open(due, data, "b2b_saas")
    assert [i.template for i in logs] == ["history_era_arrived"]


def test_starting_shares_are_checked_per_start_year(loaded: LoadedData) -> None:
    """The loader sums each segment's starting shares over the products a game begun that
    year starts with (M50c): Netscape counts in 1995 only, Yahoo! from 2000."""
    by_name = {c.name: c for c in loaded.game_data.incumbents}
    netscape, yahoo = by_name["Netscape"], by_name["Yahoo"]
    assert on_sale_at_start(netscape, netscape.products[0], 1995)
    assert not on_sale_at_start(netscape, netscape.products[0], 2000)
    assert not on_sale_at_start(yahoo, yahoo.products[0], 1995)
    assert on_sale_at_start(yahoo, yahoo.products[0], 2000)
    assert not on_sale_at_start(yahoo, yahoo.products[0], 2008)


# --- Sub-task 5: the scenario's goal -----------------------------------------------------------


def test_cash_out_is_listed_by_february_2000_and_solvent(loaded: LoadedData) -> None:
    from tests.helpers import fresh_game
    from tst.sim.ledger import CASH, USD
    from tst.sim.markets_public.models import PublicCompany
    from tst.sim.modes import scenarios as sc

    data, balance = loaded.game_data, loaded.balance
    h = sc.scenario(data, "cash_out_before_the_crash")
    assert h.year == 1998 and h.goal.kind == "listed_solvent" and h.goal.by == (2000, 2)
    state = fresh_game(loaded)
    cid = state.player.id

    def listed(turn: int) -> object:
        return state.evolve(
            public_companies=(
                PublicCompany(cid, turn, "TST", False, 1000, 1000, sentiment=0.0, value_cents=0),
            )
        )

    def judged(s: object, cash: int) -> bool:
        return sc.reached(
            h.goal,
            s,
            {(cid, CASH, USD): cash},
            data,
            0,
            final=True,
            balance=balance,  # type: ignore[arg-type]
        )

    assert not judged(state, 100)  # never listed
    assert judged(listed(ym_to_turn(2000, 2)), 0)  # February 2000 is before March
    assert not judged(listed(ym_to_turn(2000, 3)), 100)  # too late
    assert not judged(listed(ym_to_turn(1999, 6)), -1)  # insolvent
    assert not sc.reached(
        h.goal, listed(ym_to_turn(1999, 6)), {}, data, 0, final=False, balance=balance
    )  # judged at the deadline only


def test_the_guided_first_year_names_1995s_closed_markets(
    game_1995: Game, loaded: LoadedData
) -> None:
    from tst.sim import unlocks

    steps = unlocks.getting_started(game_1995.state, loaded.balance, loaded.game_data)
    launch = next(s for s in steps if s.key == "launch")
    labels = {c.key: c.label for c in loaded.game_data.categories}
    assert f"{labels['b2b_saas']} (Mar 1999)" in launch.note
    assert f"{labels['cloud_hosting']} (Mar 2006)" in launch.note


def test_the_1995_founder_is_fifteen_years_younger_at_the_2010_mark(game_1995: Game) -> None:
    later = m50.start(1, 2010)
    founder_1995 = game_1995.state.person(game_1995.founder_id)
    founder_2010 = later.state.person(later.founder_id)
    assert founder_1995.age(0) - founder_2010.age(0) == 15


def test_the_editor_opens_cash_out_as_a_custom_start(loaded: LoadedData) -> None:
    from tst.sim.modes import custom
    from tst.sim.modes import scenarios as sc

    h = sc.scenario(loaded.game_data, "cash_out_before_the_crash")
    spec = custom.check(custom.from_historical(h), loaded.balance, loaded.game_data)
    assert spec.year == 1998 and spec.goal is not None and spec.goal.by == (2000, 2)
