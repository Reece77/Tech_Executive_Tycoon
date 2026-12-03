"""Promises to a person (docs/formulas.md 68.5, M63): made in a one-to-one for the person's
stated wish, judged in phase 12 on engine facts, and remembered when broken. The promise record
is 29.2's `Promise` (kind one of `PERSON_PROMISES`, `level` the person's id)."""

from __future__ import annotations

from tst.sim.data_models import Balance
from tst.sim.people.careers_config import PERSON_PROMISES
from tst.sim.press.models import Promise
from tst.sim.state import GameState

YEAR = 12  # tunable-exempt: months in a year


def person_of(p: Promise) -> int:
    return p.level or 0


def broken_lately(state: GameState, balance: Balance) -> dict[int, Promise]:
    """People who remember a broken promise (68.5's memory), by person id: the latest one."""
    months = balance.promises.memory_years * YEAR
    out: dict[int, Promise] = {}
    for p in state.promises:
        if (
            p.kind in PERSON_PROMISES
            and p.status == "broken"
            and p.resolved_turn is not None
            and state.turn - p.resolved_turn < months
        ):
            out[person_of(p)] = p
    return out


def remembers_broken(state: GameState, person_id: int, balance: Balance) -> bool:
    from tst.sim.state import from_inputs

    lately = from_inputs(
        state.promises,
        ("m63_broken", state.turn, balance.promises.memory_years),
        lambda: broken_lately(state, balance),
    )
    return person_id in lately
