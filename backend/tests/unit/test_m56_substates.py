"""M56 sub-task 5 (SC-3; sim-core SC-0003): GameState is a sim-core CoreState whose fields are
registered sub-states in groups. The recorded field order (M30's digest reads it) is the one
`main` had at 14d9565 (tests/fixtures/m56_state_fields.json); every field lives in exactly one
group; reads, `evolve`, `replace`, `dataclasses.replace` of the turn and sim-core's `with_*` all
give the same states; `meta` follows `save_meta` and `mode`."""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st
from simcore.state import CoreState, SubStateRegistry

from tst.sim.modes.models import GameMode
from tst.sim.state import (
    GROUP_FIELDS,
    GROUP_TYPES,
    GROUPS,
    STATE_FIELDS,
    SUBSTATES,
    GameState,
    SaveMeta,
    replace,
    state_fields,
)

RECORDED = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "m56_state_fields.json").read_text(
        encoding="utf-8"
    )
)["fields"]


def _state(turn: int = 3) -> GameState:
    return GameState(
        save_meta=SaveMeta(name="t", master_seed=7, scenario_id="s", difficulty="normal"),
        turn=turn,
        companies=(),
    )


# Sub-states added after M56, in the order they were added (Reece, 2026-12-03: append-only)
# M63, M62, M70, M76, M78, M77
ADDED = ["careers", "rival_strategy", "talent", "succession", "scale", "board_room"]


def test_the_recorded_field_order_is_kept() -> None:
    """The recorded fields come first, in their order; a later milestone's sub-state only after
    them, listed in ADDED."""
    assert list(STATE_FIELDS) == RECORDED + ADDED


def test_every_field_but_the_turn_is_in_exactly_one_registered_group() -> None:
    grouped = [name for names in GROUP_FIELDS for name in names]
    assert sorted(grouped) == sorted(n for n in RECORDED + ADDED if n != "turn")
    assert len(grouped) == len(set(grouped))
    assert isinstance(SUBSTATES, SubStateRegistry)
    assert [s.key for s in SUBSTATES.specs] == sorted(GROUPS)
    for key, kind in zip(GROUPS, GROUP_TYPES, strict=True):
        spec = SUBSTATES.spec_for(key)
        assert spec.type is kind and spec.empty == kind()


def test_a_state_is_a_core_state_whose_subs_are_its_groups() -> None:
    s = _state()
    assert isinstance(s, CoreState) and s.registry is SUBSTATES
    assert set(s.subs) == set(GROUPS)
    for key, kind, names in zip(GROUPS, GROUP_TYPES, GROUP_FIELDS, strict=True):
        group = s.sub(kind)
        assert group is s.subs[key]
        for name in names:
            assert getattr(s, name) is getattr(group, name)


def test_the_core_meta_follows_save_meta_and_mode() -> None:
    s = _state()
    assert (s.meta.name, s.meta.master_seed, s.meta.status) == ("t", 7, "active")
    assert s.meta.game == "tst" and s.meta.start_ym == (2010, 1) and s.meta.start_turn == 0
    ended = s.evolve(save_meta=dataclasses.replace(s.save_meta, game_state="bankrupt"))
    assert ended.meta.status == "bankrupt"
    early = s.evolve(mode=GameMode(kind="campaign", start_turn=-24))
    assert early.meta.start_turn == -24
    assert s.evolve(people=()).meta is s.meta  # nothing it derives from moved


def test_every_way_of_writing_gives_the_same_state() -> None:
    s = _state()
    s._memo["x"] = 1
    a = s.evolve(turn=4, people=())
    b = replace(s, turn=4, people=())
    c = GameState(**{**state_fields(s), "turn": 4, "people": ()})
    assert a == b == c and a._memo == b._memo == {}
    turned = dataclasses.replace(s, turn=9)
    assert turned == s.with_turn(9) == s.evolve(turn=9)
    assert type(turned) is GameState and turned.subs == s.subs
    assert all(getattr(turned, f"_g_{k}") is getattr(s, f"_g_{k}") for k in GROUPS)
    # `dataclasses.replace` with fields (callers that build changes as a mapping) routes them
    assert dataclasses.replace(s, turn=4, people=()) == a  # type: ignore[call-arg]


def test_an_unknown_field_is_refused() -> None:
    s = _state()
    for bad in ({"not_a_field": 1}, {"meta": s.meta}, {"_memo": {}}):
        try:
            replace(s, **bad)
        except TypeError:
            continue
        raise AssertionError(f"accepted {bad}")


@given(st.integers(-24, 1000), st.lists(st.sampled_from(STATE_FIELDS[2:]), unique=True))
def test_evolve_changes_only_what_it_is_given(turn: int, touched: list[str]) -> None:
    s = _state()
    fresh = _state()
    changes = {name: getattr(fresh, name) for name in touched}
    out = s.evolve(turn=turn, **changes)  # type: ignore[arg-type]
    assert out.turn == turn
    for name in STATE_FIELDS[2:]:
        assert getattr(out, name) is (changes[name] if name in changes else getattr(s, name))


def test_a_state_pickles_whole() -> None:
    """The balance runs send states to worker processes (M43r's pre-2040 guard)."""
    import pickle

    s = _state().evolve(people=())
    t = pickle.loads(pickle.dumps(s))
    assert t == s and t.meta == s.meta and type(t) is GameState and t._memo == {}
    assert t.subs == s.subs and t.registry is SUBSTATES
