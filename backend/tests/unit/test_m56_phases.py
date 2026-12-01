"""M56 sub-task 6 (SC-3; sim-core SC-0005): the calls inside turn.py's twelve ADR-0006 phases are
steps registered into sim-core's twelve slots. The frozen order is fixed
(tests/fixtures/m56_phase_order.json): each phase's steps run in the order the phase made its
calls at 14d9565, and the phases in ADR-0006's order (tests/unit/test_turn_order.py), so the
golden snapshots and M30's state cache are unchanged."""

from __future__ import annotations

import json
from pathlib import Path

from simcore.turn import SLOTS, PhaseRegistry

from tst.sim import turn
from tst.sim.turn import PHASES, REGISTRY

RECORDED = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "m56_phase_order.json").read_text(
        encoding="utf-8"
    )
)["order"]
SLOT_OF_PHASE = dict(zip((name for name, _ in PHASES), SLOTS, strict=True))


def test_the_registry_is_sim_cores_and_its_order_is_fixed() -> None:
    assert isinstance(REGISTRY, PhaseRegistry)
    assert [[s.slot, s.name] for s in REGISTRY.freeze()] == RECORDED
    assert REGISTRY.describe() == tuple(f"{slot}.{name}" for slot, name in RECORDED)


def test_every_slot_is_one_adr_0006_phase_in_order() -> None:
    slots = [slot for slot, _ in RECORDED]
    assert sorted(set(slots), key=SLOTS.index) == list(SLOTS)
    assert slots == sorted(slots, key=SLOTS.index)  # each slot's steps together, slots in order
    for name, phase in PHASES:
        assert phase is getattr(turn, name)


def test_each_phase_runs_exactly_its_slots_steps_in_order(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Each ADR-0006 phase function runs its slot's steps, and only those, in the frozen order
    (the steps are swapped for recorders, so nothing of the game runs)."""
    ran: list[str] = []

    def recorder(name: str):  # type: ignore[no-untyped-def]
        def step(ctx: object) -> object:
            ran.append(name)
            return ctx

        return step

    fake = {slot: tuple(recorder(n) for s, n in RECORDED if s == slot) for slot in SLOTS}
    monkeypatch.setattr(turn, "_SLOT_ORDER", fake)
    for name, phase in PHASES:
        ran.clear()
        assert phase(object()) is not None  # type: ignore[arg-type]
        slot = SLOT_OF_PHASE[name]
        assert ran == [n for s, n in RECORDED if s == slot], name


def test_the_slot_order_is_the_registrys() -> None:
    built = {slot: [f.__name__ for f in steps] for slot, steps in turn.slot_order().items()}
    assert built == {slot: [n for s, n in RECORDED if s == slot] for slot in SLOTS}
