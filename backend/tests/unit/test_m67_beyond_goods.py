"""M67 (formulas 66.3): the rest of the world's demand for a chain good matures from January
2070 (dynasty.beyond.goods) and is unchanged before it."""

from __future__ import annotations

from simcore.kernel import dmath

from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.fabs import nodes as nd
from tst.sim.world import data as wd
from tst.sim.world import operate

GOOD = "battery_cells"


def _flat(loaded: LoadedData, turn: int) -> float:
    data, balance = loaded.game_data, loaded.balance
    start = wd.world_capacity(data, GOOD, nd.HISTORY_END) * balance.world.base_utilisation
    years = max(0, turn - nd.HISTORY_END) / 12
    return float(start * dmath.pow(1 + wd.demand_growth(data, GOOD), years))


def test_nothing_changes_before_2070(loaded: LoadedData) -> None:
    for year in (2026, 2040, 2069):
        for month in (1, 12):
            turn = ym_to_turn(year, month)
            got = operate.baseline(None, GOOD, turn, loaded.balance, loaded.game_data)  # type: ignore[arg-type]
            assert got == _flat(loaded, turn)
    turn = ym_to_turn(2070, 1)
    assert operate.baseline(None, GOOD, turn, loaded.balance, loaded.game_data) == _flat(  # type: ignore[arg-type]
        loaded, turn
    )


def test_growth_decays_to_the_mature_rate(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    goods = b.dynasty.beyond.goods

    def at(year: int) -> float:
        return operate.baseline(None, GOOD, ym_to_turn(year, 1), b, d)  # type: ignore[arg-type]

    assert at(2100) < _flat(loaded, ym_to_turn(2100, 1)) / 5
    first = at(2071) / at(2070) - 1
    late = at(2120) / at(2119) - 1
    assert goods.mature_growth < first < wd.demand_growth(d, GOOD)
    assert abs(late - goods.mature_growth) < 0.001
    assert all(at(y + 1) > at(y) for y in range(2070, 2120))


def test_a_good_slower_than_the_mature_rate_keeps_its_own(loaded: LoadedData) -> None:
    b = loaded.balance
    fast = b.model_copy(
        update={
            "dynasty": b.dynasty.model_copy(
                update={
                    "beyond": b.dynasty.beyond.model_copy(update={"goods": replace_goods(b, 0.5)})
                }
            )
        }
    )
    t = ym_to_turn(2090, 1)
    got = operate.baseline(None, GOOD, t, fast, loaded.game_data)  # type: ignore[arg-type]
    assert abs(got / _flat(loaded, t) - 1) < 1e-9


def replace_goods(balance: object, mature: float) -> object:
    goods = balance.dynasty.beyond.goods  # type: ignore[attr-defined]
    return goods.model_copy(update={"mature_growth": mature})
