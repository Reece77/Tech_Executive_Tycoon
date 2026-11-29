"""M57: V5's open categories (tst.balance.v2.startup_categories) are exactly those rival
startups may be founded in (tst.sim.rivals.startups.found_startups's skips), so a category no
startup can enter never counts as an empty cell."""

from __future__ import annotations

from tst.balance import v2
from tst.loader import LoadedData


def test_open_categories_are_the_ones_startups_can_enter(loaded: LoadedData) -> None:
    data = loaded.game_data
    open_, scheduled = v2.startup_categories(data)
    for c in data.categories:
        founded = not (
            c.capacity_market
            or c.sells_units
            or c.assembly_market
            or c.medical
            or c.space
            or c.telecom
            or c.finance
            or c.media
        )
        assert (c.key in open_) == founded, c.key
    assert set(open_) | set(scheduled) == {c.key for c in data.categories}
    for key in ("mobile", "banking", "insurance", "payments", "streaming", "games"):
        assert key in scheduled
