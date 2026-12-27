"""M73 (V5.cats): rival startups are still founded once the 40 names of names.yaml are used up."""

from __future__ import annotations

from dataclasses import replace

from tst.balance.game import start_game
from tst.loader import LoadedData
from tst.sim.rivals.startups import NAME_SUFFIXES, found_startups, free_names
from tst.sim.rng import RngFactory

POOL = ("Northwind", "Kestrel Labs")


def test_plain_names_come_first_and_suffixes_only_once_they_run_out() -> None:
    assert free_names(POOL, {"Northwind"}) == ["Kestrel Labs"]
    first = [f"{n} {NAME_SUFFIXES[0]}" for n in POOL]
    assert free_names(POOL, set(POOL)) == first
    assert free_names(POOL, {*POOL, *first}) == [f"{n} {NAME_SUFFIXES[1]}" for n in POOL]


def test_a_startup_is_founded_after_every_name_is_used(
    loaded: LoadedData,
) -> None:
    state = start_game(loaded, 1).state
    pool = loaded.game_data.startup_names
    filler = next(c for c in state.companies if not c.is_player)
    top = max(c.id for c in state.companies)
    used = tuple(
        replace(filler, id=top + i, name=n, failed_turn=0) for i, n in enumerate(pool, start=1)
    )
    full = state.evolve(companies=(*state.companies, *used))
    startup = loaded.balance.rivals.startup.model_copy(update={"found_rate": 1.0})
    rivals = loaded.balance.rivals.model_copy(update={"startup": startup})
    balance = loaded.balance.model_copy(update={"rivals": rivals})
    after, _, moves = found_startups(full, RngFactory(1), balance, loaded.game_data)
    new = after.companies[len(full.companies) :]
    assert new and moves
    assert all(c.name.endswith(f" {NAME_SUFFIXES[0]}") for c in new)
    assert len({c.name for c in after.companies if c.id > top}) == len(pool) + len(new)
