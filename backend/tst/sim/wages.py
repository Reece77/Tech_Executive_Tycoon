"""Wage history (M72, review 12 item 23; docs/formulas.md 9).

roles.yaml's salary bands are January 2010's. `dated` returns the game data with each role's
bands scaled by its family's index for the calendar year of `turn` (macro_history.yaml
`wages`): linear between anchor years, one step each January; after the last anchor year it
grows each year by markets.gdp_growth's north_america less wages.population_growth. In 2010,
or with no wage history, it returns `data` itself, so a 2010 game's first year is unchanged.

The turn (`advance_turn`), a player's immediate action (`apply_action`) and the API's data for
a save each date the data once, so every reader of a band (market rates, salary
expectations, rivals' payroll, raises, severance, valuations) sees the same year's band
without knowing the year. It draws nothing.
"""

from __future__ import annotations

from collections import OrderedDict
from fractions import Fraction
from itertools import pairwise

from simcore.kernel.money import exact

from tst.sim.calendar import TURN_ZERO, turn_to_ym
from tst.sim.data_models import Balance, GameData, WageHistory

ECONOMY_REGION = "north_america"  # the bands' region (roles.yaml: North America = 1.0x)
BAND_STEP_CENTS = 10_000  # tunable-exempt: display rounding to whole $100s, as roles.yaml writes bands


def growth_after_history(balance: Balance) -> Fraction:
    """Wages' yearly growth after the wage history: nominal GDP per head (A)."""
    gdp = balance.markets.gdp_growth.get(ECONOMY_REGION, 0.0)
    return exact(gdp) - exact(balance.wages.population_growth)


def family_index(wages: WageHistory, family: str, year: int, growth: Fraction) -> Fraction:
    """The family's index for `year`: linear between anchors, held before the first, grown
    by `growth` a year after the last."""
    table = sorted(wages.index[family].items())
    first, last = table[0], table[-1]
    if year <= first[0]:
        return exact(first[1])
    if year >= last[0]:
        index = exact(last[1])
        for _ in range(year - last[0]):  # exact: a Fraction times itself, no float power
            index *= 1 + growth
        return index
    for (y0, v0), (y1, v1) in pairwise(table):
        if y0 <= year <= y1:
            return exact(v0) + (exact(v1) - exact(v0)) * Fraction(year - y0, y1 - y0)
    raise AssertionError(year)  # unreachable: the anchors bracket `year`


def role_index(data: GameData, balance: Balance, role: str, year: int) -> Fraction:
    """A role's wage index for `year` (1 for a role in no family, or with no history)."""
    history = data.macro_history
    wages = history.wages if history is not None else None
    family = wages.family_of(role) if wages is not None else None
    if wages is None or family is None:
        return Fraction(1)
    return family_index(wages, family, year, growth_after_history(balance))


def dated_band_cents(mid_cents: int, index: Fraction) -> int:
    """A 2010 band at an index, to whole $100s (half to even)."""
    # money-exact: exact
    return round(Fraction(mid_cents) * index / BAND_STEP_CENTS) * BAND_STEP_CENTS


def dated(data: GameData, balance: Balance, turn: int) -> GameData:
    """The game data with the salary bands of `turn`'s calendar year (module docstring)."""
    entry = _BASES.get(id(data))
    base = entry[1] if entry is not None and entry[0] is data else data
    history = base.macro_history
    year = turn_to_ym(turn)[0]
    if history is None or history.wages is None or year == TURN_ZERO[0]:
        return base
    growth = growth_after_history(balance)
    key = (id(base), year, growth)
    held = _COPIES.get(key)
    if held is not None and held[0] is base:
        _COPIES.move_to_end(key)
        return held[1]
    roles = tuple(
        role.model_copy(
            update={
                "salary_band_mid_cents": {
                    level: dated_band_cents(mid, role_index(base, balance, role.key, year))
                    for level, mid in role.salary_band_mid_cents.items()
                }
            }
        )
        for role in base.roles
    )
    copy = base.model_copy(update={"roles": roles})
    _remember(_COPIES, key, (base, copy))
    _remember(_BASES, id(copy), (copy, base))
    return copy


# A memo, not state: each entry holds the objects its key's ids name, so an id is never reused
# while its entry lives; the oldest entries go first (a game uses one year at a time)
MEMO_SIZE = 256  # tunable-exempt: cache size, not game balance
_COPIES: OrderedDict[tuple[int, int, Fraction], tuple[GameData, GameData]] = OrderedDict()
_BASES: OrderedDict[int, tuple[GameData, GameData]] = OrderedDict()  # id(copy) -> (copy, base)


def _remember[K](
    memo: OrderedDict[K, tuple[GameData, GameData]], key: K, value: tuple[GameData, GameData]
) -> None:
    memo[key] = value
    memo.move_to_end(key)
    while len(memo) > MEMO_SIZE:
        memo.popitem(last=False)
