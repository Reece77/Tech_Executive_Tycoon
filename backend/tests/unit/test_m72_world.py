"""M72 sub-task 1 (review 12 item 21, ruling 7): who exists when, and how big.

Each start year's world lists only the companies and investors founded by then, at their size
for the year: an incumbent's staff and cash are its January 2010 size times its dossier ratio
(docs/v8-research/m72-world-dossier.md), within 0.5-2x. Later companies arrive in their
founding month (tst.sim.rivals.arrivals)."""

from __future__ import annotations

from functools import cache

import pytest

from tst.balance import m50
from tst.balance.game import Game
from tst.sim.calendar import START_YEARS, format_turn, ym_to_turn
from tst.sim.data_models import IncumbentCompany
from tst.sim.ledger import CASH
from tst.sim.modes.models import world_start_turn
from tst.sim.products.setup import launch_turn
from tst.sim.rivals.arrivals import in_world
from tst.sim.rivals.setup import key_people_monthly_cents

BAND = (0.5, 2.0)  # ruling 7's size band: in-game over expected


@cache
def _start(year: int) -> Game:
    return m50.start(1, year)


def _incumbents() -> tuple[IncumbentCompany, ...]:
    return m50.loaded().game_data.incumbents


def _visible(game: Game) -> set[str]:
    names = {inc.name for inc in _incumbents()}
    return {c.name for c in game.state.companies if c.name in names}


@pytest.mark.parametrize("year", START_YEARS)
def test_each_start_year_lists_only_the_companies_founded_by_then(year: int) -> None:
    game = _start(year)
    turn = game.state.turn
    world = world_start_turn(game.state.mode)
    expected = {
        inc.name for inc in _incumbents() if inc.founded_turn <= turn and in_world(inc, world)
    }
    assert _visible(game) == expected
    founded = {inc.name: inc.founded_turn for inc in _incumbents()}
    for company in game.state.companies:
        if company.name in founded:
            assert company.founded_turn == founded[company.name] <= turn, company.name


@pytest.mark.parametrize(
    ("year", "absent"),
    [
        (1995, ("Facebook", "Google", "Tesla", "Salesforce", "Tencent", "Netflix", "PayPal")),
        (2000, ("Facebook", "Tesla", "SpaceX", "Twitter", "YouTube", "Spotify", "GitHub")),
        (2008, ("Microsoft Azure", "Snap", "ByteDance", "Figure AI", "NIO", "Rivian")),
        (2010, ("Snap", "ByteDance", "Tesla Optimus", "Amazon Kuiper", "Planet Labs", "Xiaomi")),
    ],
)
def test_playtest_seven_companies_are_absent_before_founding(year: int, absent: tuple) -> None:
    """Review 12 item 21 (B08, P12, Pc6): a 1995-2000 world listed Facebook, Google and Tesla."""
    visible = _visible(_start(year))
    assert not visible & set(absent)
    if year == 2000:
        assert {"Google", "Salesforce", "Tencent", "PayPal"} <= visible


def test_companies_arrive_in_their_founding_month() -> None:
    """A 1995 game through 1995: each company founded that year appears in its month, as a rival
    with key people, and none before."""
    game = m50.start(1, 1995)
    due = {
        inc.name: inc.founded_turn
        for inc in _incumbents()
        if game.state.turn < inc.founded_turn <= ym_to_turn(1996, 1)
        and in_world(inc, world_start_turn(game.state.mode))
    }
    assert {"eBay", "Intuitive Surgical", "Bharti Airtel"} <= set(due)
    seen: dict[str, int] = {}
    while game.state.turn < ym_to_turn(1996, 1):
        game.turn()
        for company in game.state.companies:
            if company.name in due and company.name not in seen:
                seen[company.name] = game.state.turn
                assert company.personality, company.name
                assert game.state.staff(company.id), company.name
    assert seen == due, {n: (format_turn(seen.get(n, 0)), format_turn(t)) for n, t in due.items()}


def _size(game: Game, name: str) -> tuple[float, int, int, int]:
    """Staff and cash, and the least a company has: its key people, and their costs for
    prelaunch_cash_months or (M50b) to its first launch and prelaunch_after_months beyond."""
    company = next(c for c in game.state.companies if c.name == name)
    key = len(game.state.staff(company.id))
    staff = key + sum(p.headcount for p in game.state.company_pools(company.id))
    cash = sum(v for k, v in game.balances.items() if k[0] == company.id and k[1] == CASH)
    balance, rv = m50.loaded().balance, m50.loaded().balance.rivals
    months = rv.prelaunch_cash_months
    spec = next(i for i in _incumbents() if i.name == name)
    if not game.state.company_products(company.id) and spec.products:  # M50b: to its launch
        first = min(launch_turn(p) or game.state.turn for p in spec.products)
        months = max(months, first - game.state.turn + rv.prelaunch_after_months)
    return staff, cash, key, key_people_monthly_cents(game.state, company.id, balance) * months


@pytest.mark.parametrize("year", [y for y in START_YEARS if y < 2010])
def test_incumbents_sizes_are_in_band_for_the_start_year(year: int) -> None:
    """Every dossier company in the world: staff and cash within 0.5-2x of its January 2010
    size (a 2010 game's) times its ratio for the year, or of its key people and their runway
    where those are more (a company never has less)."""
    game, base = _start(year), _start(2010)
    misses = []
    checked = 0
    for inc in _incumbents():
        ratio = inc.early_size.get(year)
        if ratio is None or inc.founded_turn > game.state.turn:
            continue
        staff, cash, key, runway = _size(game, inc.name)
        staff_2010, cash_2010, _, _ = _size(base, inc.name)
        checked += 1
        for what, have, then, least in (
            ("staff", staff, staff_2010, key),
            ("cash", cash, cash_2010, runway),
        ):
            expected = max(least, ratio * then)  # never below its key people and their runway
            if not BAND[0] <= have / expected <= BAND[1]:
                misses.append(f"{inc.name} {what}: {have:,.0f} against {expected:,.0f}")
    assert checked >= 20 if year > 1995 else checked >= 15
    assert not misses, misses


def test_investors_answer_only_from_their_founding() -> None:
    """Review 12 item 21: First Round Capital (2004) answered a 2001 seed round."""
    firms = m50.loaded().game_data.investors
    for firm in firms:
        founded = ym_to_turn(*firm.founded)
        assert not firm.answers_in(founded - 1), firm.key
        assert firm.answers_in(founded) == (
            firm.from_year is None or firm.founded[0] >= firm.from_year
        )
    seed_2001 = {f.name for f in firms if "seed" in f.series and f.answers_in(ym_to_turn(2001, 8))}
    assert seed_2001 == {
        "Band of Angels",
        "Garage Technology Ventures",
        "Draper Fisher Jurvetson",
        "Charles River Ventures",
    }
    seed_2010 = {f.key for f in firms if "seed" in f.series and f.answers_in(0)}
    assert seed_2010 == {"sv_angel", "first_round", "union_square", "founders_fund"}  # unchanged
