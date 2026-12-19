"""The talent month (docs/formulas.md 69, M70), in phase 8 after M63's careers.

It runs only when the pipeline has a record (69.8): a game that never assigns a scout, signs a
partnership, takes an intern or books a course draws nothing on stream `talent` and is
otherwise unchanged."""

from __future__ import annotations

from tst.sim.data_models import Balance, GameData
from tst.sim.ledger import LedgerEntry
from tst.sim.log import LogItem
from tst.sim.rng import RngFactory
from tst.sim.state import GameState
from tst.sim.talent.academy import academy_month
from tst.sim.talent.pool import scouting_month
from tst.sim.talent.reputation import reputation_month
from tst.sim.talent.rivals import rivals_month
from tst.sim.talent.training import training_month


def talent_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    if state.talent.empty:
        return state, (), ()
    state, entries, logs = scouting_month(state, rng, balance, data)
    state, more_entries, more_logs = academy_month(state, rng, balance, data)
    state, rival_logs = rivals_month(state, rng, balance, data)
    state, train_entries, train_logs = training_month(state, balance, data)
    state = reputation_month(state, balance, data)
    return (
        state,
        (*entries, *more_entries, *train_entries),
        (*logs, *more_logs, *rival_logs, *train_logs),
    )
