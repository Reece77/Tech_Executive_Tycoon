"""M72 sub-task 3 (review 12 item 23, Playtest 7 Pc13): wages move with history.

Playtest 7: "a senior engineer's market rate is $100,740 in both 2010 and 2019". roles.yaml's
bands are 2010's; macro_history.yaml `wages` indexes them by role family and year to 2025,
then the economy moves them (tst/sim/wages.py)."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

from tests.helpers import fresh_game, make_person, rival_cash, with_employee
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.decisions import Decisions
from tst.sim.ledger import USD
from tst.sim.org.morale import market_mid_for
from tst.sim.rng import RngFactory
from tst.sim.turn import advance_turn
from tst.sim.wages import dated, family_index, growth_after_history

CASH = "1000_cash"


def _senior_engineer(loaded: LoadedData):  # type: ignore[no-untyped-def]
    state = fresh_game(loaded)
    person = make_person(loaded, 9001, role="software_engineer", level="senior")
    state = with_employee(loaded, state, person, 12_000_000)
    return state, state.employment_of(person.id)


def test_a_senior_engineers_market_rate_moves_from_2010_to_2019(loaded: LoadedData) -> None:
    """Pc13's reproduction: the same senior engineer's market rate in October 2010 and
    October 2019 (equal before M72). It rises with the software family's index (1.19)."""
    state, employment = _senior_engineer(loaded)
    rates = {}
    for year in (2010, 2019):
        turn = ym_to_turn(year, 10)
        data = dated(loaded.game_data, loaded.balance, turn)
        rates[year] = market_mid_for(replace(state, turn=turn), employment, loaded.balance, data)
    assert rates[2019] >= 1.15 * rates[2010], rates
    assert rates[2019] <= 1.25 * rates[2010], rates


def test_2010_is_the_bands_year(loaded: LoadedData) -> None:
    """A 2010 game's first year reads roles.yaml unchanged (the same object); each later
    year is one dated copy, made once."""
    data, balance = loaded.game_data, loaded.balance
    assert all(dated(data, balance, t) is data for t in range(12))
    june_2019 = dated(data, balance, ym_to_turn(2019, 6))
    assert june_2019 is not data
    assert dated(data, balance, ym_to_turn(2019, 1)) is june_2019
    assert dated(june_2019, balance, 0) is data  # a dated copy dates from its base
    assert dated(june_2019, balance, ym_to_turn(2031, 3)) is dated(
        data, balance, ym_to_turn(2031, 9)
    )


def test_the_index_interpolates_then_grows_with_the_economy(loaded: LoadedData) -> None:
    wages = loaded.game_data.macro_history.wages  # type: ignore[union-attr]
    assert wages is not None
    growth = growth_after_history(loaded.balance)
    assert growth == Fraction(35, 1000)  # north_america's 4.0% less 0.5% population
    at = {y: family_index(wages, "software", y, growth) for y in (2015, 2017, 2019, 2025, 2031)}
    assert at[2017] == (at[2015] + at[2019]) / 2
    assert at[2031] == at[2025] * Fraction(1035, 1000) ** 6
    assert family_index(wages, "general", 1990, growth) == family_index(
        wages, "general", 1995, growth
    )
    for family in wages.index:  # every family's wages rose from 1995 to 2025
        series = [family_index(wages, family, y, growth) for y in range(1995, 2032)]
        assert series == sorted(series), family


def test_every_role_has_a_family(loaded: LoadedData) -> None:
    wages = loaded.game_data.macro_history.wages  # type: ignore[union-attr]
    assert wages is not None
    assert all(wages.family_of(r.key) is not None for r in loaded.game_data.roles)


def _rival_payroll(loaded: LoadedData, year: int) -> int:
    state = fresh_game(loaded)
    state = replace(state, turn=ym_to_turn(year, 6))
    balances = {**rival_cash(state, loaded), (1, CASH, USD): 500_000_000}
    out = advance_turn(
        state, Decisions(), RngFactory(3), loaded.balance, loaded.game_data, balances
    )
    rival = max(  # the incumbent with the most pool staff (key people are paid fixed salaries)
        (c for c in state.companies if not c.is_player),
        key=lambda c: (sum(p.headcount for p in state.company_pools(c.id)), -c.id),
    )
    return sum(
        line.amount
        for e in out.ledger_entries
        if e.entity_id == rival.id
        for line in e.lines
        if line.account.startswith("6000")
    )


def test_the_turn_pays_the_years_wages(loaded: LoadedData) -> None:
    """advance_turn dates the data itself: a rival's workforce pools cost the year's mid-level
    rate, so the same rival pays more in June 2019 than in June 2010."""
    p2010, p2019 = _rival_payroll(loaded, 2010), _rival_payroll(loaded, 2019)
    assert p2010 > 0
    assert p2019 >= 1.1 * p2010, (p2010, p2019)


def _heads(state, company_id: int) -> float:  # type: ignore[no-untyped-def]
    return sum(p.headcount for p in state.company_pools(company_id))


def test_incumbents_headcount_follows_revenue(loaded: LoadedData) -> None:
    """Pc13's "SAP with 2 staff in 2026": from 2010 a software incumbent's pools close
    rivals.follow_revenue_share of the gap to the headcount its revenue pays for each month;
    a system company (telecom) and a game before 2010 keep theirs."""
    from tst.sim.rivals.follow import follow_revenue

    balance, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded)
    sap = next(c for c in state.companies if c.name == "SAP")
    verizon = next(c for c in state.companies if c.name == "Verizon")
    before = _heads(state, sap.id)
    after = follow_revenue(state, balance, data)
    assert _heads(after, sap.id) > before  # SAP sells abroad more than at home (setup's base)
    assert _heads(after, verizon.id) == _heads(state, verizon.id)
    once = _heads(after, sap.id) - before
    twice = _heads(follow_revenue(after, balance, data), sap.id) - _heads(after, sap.id)
    assert 0 < twice < once  # a constant share of a closing gap
    early = replace(state, turn=ym_to_turn(2009, 6))
    assert follow_revenue(early, balance, data) is early
