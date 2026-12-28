"""M75: a report already exact in an existing save reads as a range on the talent screen, with no
migration and the stored half-widths unchanged (docs/formulas.md 69.3)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.integration.test_m70_talent_api import _save
from tst.api.talent_views import talent_out
from tst.db.repository import open_session
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.actions import apply_action
from tst.sim.rng import RngFactory
from tst.sim.talent import scouts as sc
from tst.sim.talent.actions import AssignScout
from tst.sim.talent.pool import scouting_month

TINY = 0.01  # a half-width M70's narrowing reached after a long watch


def test_an_exact_report_in_an_old_save_reads_as_a_range(
    tmp_path: Path, loaded: LoadedData
) -> None:
    b, d = loaded.balance, loaded.game_data
    path, scout, _ = _save(tmp_path, loaded)
    with open_session(path) as session:
        old = load_state(session)
        rng = RngFactory(old.save_meta.master_seed)
        founder = old.founder_of(old.player.id)
        assert founder is not None
        state = apply_action(
            old, AssignScout(founder.id, scout, "north_america"), rng, b, d, {}, seq=1
        ).new_state
        while not state.talent.pool:
            state, _, _ = scouting_month(state, rng, b, d)
            state = state.evolve(turn=state.turn + 1)
        person = state.person(state.talent.pool[0].person_id)
        report = sc.new_report(state, rng, state.person(scout), person, old.player.id, b, d)
        exact = tuple((k, replace(r, hw=TINY)) for k, r in report.attributes)
        report = replace(report, attributes=exact, months=60)
        state = state.evolve(turn=old.turn, talent=replace(state.talent, reports=(report,)))
        sync_state(session, old, state)
        session.commit()
    with open_session(path) as session:
        loaded_state = load_state(session)
        out = talent_out(loaded_state, loaded)
    (stored,) = loaded_state.talent.reports
    assert all(r.hw == TINY for _, r in stored.attributes)
    (shown,) = [r for p in out.prospects for r in p.reports]
    assert shown.potential.min < shown.potential.max
    assert all(a.range.min < a.range.max for a in shown.skills)
    assert shown.confidence < 100
