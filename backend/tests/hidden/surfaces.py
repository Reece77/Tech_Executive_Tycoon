"""The harness's surfaces beyond GET routes: conversations, actions and prompts (see
`tests/hidden/harness.py`). Each returns {label: text}; the harness compares labels across a
varied and an unvaried copy of the save."""

from __future__ import annotations

import dataclasses
import json
import os
import typing
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal, get_args, get_origin

from fastapi.testclient import TestClient
from simcore_llm import offline as core_offline

from tests.hidden.harness import SLUG, Planted, _norm, read_state
from tst.loader import LoadedData
from tst.sim.actions import ACTION_TYPES, apply_action
from tst.sim.errors import SimError
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

# --- Prompts the mock adapter receives ---------------------------------------------------------

PROMPTS: list[str] = []


def _record(name: str) -> Any:
    original = getattr(core_offline.MockLLMAdapter, name)

    def wrapped(self: Any, prompt: Any) -> Any:
        PROMPTS.append(f"{name} {prompt!r}")
        return original(self, prompt)

    return original, wrapped


@contextmanager
def recording() -> Iterator[list[str]]:
    """Every prompt a MockLLMAdapter receives meanwhile, in order."""
    names = ("generate_event", "generate_text", "generate_conversation")
    saved = {}
    for name in names:
        original, wrapped = _record(name)
        saved[name] = original
        setattr(core_offline.MockLLMAdapter, name, wrapped)
    PROMPTS.clear()
    try:
        yield PROMPTS
    finally:
        for name, original in saved.items():
            setattr(core_offline.MockLLMAdapter, name, original)


@contextmanager
def conversation_mode(mode: Literal["mock", "template"]) -> Iterator[None]:
    """Conversations through the mock adapter, or forced to templates."""
    key = "TST_CONVERSATION_ADAPTER"
    old = os.environ.get(key)
    os.environ[key] = "mock" if mode == "mock" else "templates"
    from tst.config import get_settings

    get_settings.cache_clear()
    try:
        yield
    finally:
        if old is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old
        get_settings.cache_clear()


# --- Conversations ----------------------------------------------------------------------------


def _talks(state: GameState, planted: Planted) -> list[tuple[str, str, dict[str, Any]]]:
    """(route, kind, params) for each conversation the planted save supports."""
    neg = f"/api/saves/{SLUG}/negotiations"
    talk = f"/api/saves/{SLUG}/talks"
    out: list[tuple[str, str, dict[str, Any]]] = [
        (neg, "contract", {"occasion": "renewal", "person_id": planted.a}),
        (neg, "contract", {"occasion": "renewal", "person_id": planted.b}),
        (neg, "contract", {"occasion": "renewal", "person_id": planted.c}),  # open in the base
        (neg, "contract", {"occasion": "raise", "person_id": planted.a}),
        (  # M77 (71.4): the clauses' part of the reservation reads loyalty
            neg,
            "contract",
            {
                "occasion": "renewal",
                "person_id": planted.a,
                "release_pct": 150,
                "bonus_pct": 20,
                "notice": 3,
            },
        ),
        (neg, "contract", {"occasion": "counter", "approach_id": planted.told}),
        (neg, "contract", {"occasion": "counter", "approach_id": planted.untold}),
        (neg, "contract", {"occasion": "hire", "person_id": planted.hire}),
        (neg, "contract", {"occasion": "poach", "person_id": planted.poach}),
        (neg, "hire", {"candidate_id": planted.hire, "equity_bp": 0}),
        (neg, "retention", {"approach_id": planted.told}),
        (neg, "retention", {"approach_id": planted.untold}),
        (neg, "acquisition", {"target_id": planted.dell}),
        *(
            [
                (neg, "acquisition", {"target_id": planted.carried.target}),  # M71r-A: in review
                (neg, "acquisition", {"target_id": planted.carried.private}),  # it countered
            ]
            if planted.carried is not None
            else []
        ),
        (talk, "one_to_one", {"person_id": planted.a}),
        (talk, "one_to_one", {"person_id": planted.b}),
    ]
    return out


def _open_and_skip(client: TestClient, route: str, kind: str, params: dict[str, Any]) -> str:
    r = client.post(route, json={"kind": kind, "params": params})
    parts = [f"open {r.status_code} {_norm(r.text)}"]
    if r.status_code == 200:
        body = r.json()
        cid = body.get("negotiation_id", body.get("talk_id", body.get("meeting_id")))
        g = client.get(f"{route}/{cid}")
        parts.append(f"get {g.status_code} {_norm(g.text)}")
        s = client.post(f"{route}/{cid}/skip")
        parts.append(f"skip {s.status_code} {_norm(s.text)}")
    return "\n".join(parts)


def conversations(
    save_dir: Path, state: GameState, planted: Planted, mode: Literal["mock", "template"]
) -> dict[str, str]:
    """Each conversation opened, read and skipped on the save as it was (each restored after),
    and in mock mode the prompts recorded."""
    from tests.hidden.harness import client_for, restored

    out: dict[str, str] = {}
    meetings = f"/api/saves/{SLUG}/meetings"
    talks = [*_talks(state, planted), (meetings, "board", {}), (meetings, "call", {})]
    with conversation_mode(mode), recording() as prompts:
        for route, kind, params in talks:
            label = f"talk {mode} {kind} {json.dumps(params, sort_keys=True)}"
            with restored(save_dir), client_for(save_dir) as client:
                prompts.clear()
                out[label] = _open_and_skip(client, route, kind, params)
                out[f"{label} prompts"] = "\n".join(prompts)
    return out


# --- Actions ----------------------------------------------------------------------------------


def _value(name: str, hint: Any, state: GameState, planted: Planted) -> Any:
    """A plausible value for an action's field, from the planted save."""
    origin = get_origin(hint)
    args = get_args(hint)
    if origin is Literal:
        return args[0]
    if origin in (typing.Union,) or type(hint).__name__ == "UnionType":
        real = [a for a in args if a is not type(None)]
        return _value(name, real[0], state, planted) if real else None
    player = state.player.id
    founder = state.founder_of(player)
    ids = {
        "actor_id": founder.id if founder else 1,
        "person_id": planted.a,
        "candidate_id": planted.hire,
        "employee_id": planted.a,
        "mentor_id": planted.c,
        "mentee_id": planted.a,
        "approach_id": planted.told,
        "company_id": planted.dell,
        "target_id": planted.dell,
        "rival_id": planted.dell,
        "lead_person_id": planted.lead,
        "scout_id": planted.scout,  # M70
    }
    if name in ids:
        return ids[name]
    if hint is int:
        if name.endswith("product_id"):
            own = [p.id for p in state.products if p.company_id == player]
            return own[0] if own else 1
        if name.endswith("_cents"):
            return 1_000_000
        return 1
    if hint is float:
        return 1.0
    if hint is bool:
        return True
    if hint is str:
        return "x"
    if origin is tuple:
        return ()
    if origin is dict:
        return {}
    return None


def build_action(cls: type, state: GameState, planted: Planted) -> Any:
    hints = typing.get_type_hints(cls)
    kwargs = {
        f.name: _value(f.name, hints[f.name], state, planted)
        for f in dataclasses.fields(cls)
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
    }
    return cls(**kwargs)


def actions(
    state: GameState, balances: dict[Any, int], loaded: LoadedData, planted: Planted
) -> dict[str, str]:
    """Every action kind applied to the state: its refusal, or the inbox lines it writes."""
    out: dict[str, str] = {}
    rng = RngFactory(state.save_meta.master_seed)
    for kind, cls in sorted(ACTION_TYPES.items()):
        try:
            action = build_action(cls, state, planted)
        except (TypeError, ValueError) as exc:
            out[f"action {kind}"] = f"unbuilt {exc}"
            continue
        try:
            result = apply_action(
                state, action, rng, loaded.balance, loaded.game_data, balances, seq=0
            )
        except SimError as exc:
            out[f"action {kind}"] = f"refused {type(exc).__name__}: {exc}"
            continue
        except Exception as exc:  # an engine crash on odd ids is not a surface
            out[f"action {kind}"] = f"crashed {type(exc).__name__}"
            continue
        lines = [f"{i.kind} {i.template} {i.message} {i.params}" for i in result.log_items]
        out[f"action {kind}"] = "ok\n" + "\n".join(lines)
    return out


# --- Event and text prompts --------------------------------------------------------------------


def prompts(save_dir: Path, loaded: LoadedData) -> dict[str, str]:
    """Every event and text the save holds, written again through the mock adapter: the
    prompts it receives and the words written."""
    from sqlalchemy import update

    from tst.db.events import write_pending
    from tst.db.models import LLMTextRow
    from tst.db.repository import save_path, write_session
    from tst.db.state_io import load_state, sync_state
    from tst.llm.offline import MockLLMAdapter

    path = save_path(save_dir, SLUG)
    with write_session(path) as s:
        before = load_state(s)
        after = before.evolve(
            events=tuple(
                dataclasses.replace(e, status="pending") if e.status == "open" else e
                for e in before.events
            )
        )
        sync_state(s, before, after)
        s.execute(update(LLMTextRow).values(status="pending", text="", source=""))
    with recording() as got:
        write_pending(path, loaded, adapter=MockLLMAdapter())
        out = {f"prompt {i}": p for i, p in enumerate(got)}
    state, _ = read_state(save_dir)
    out["events written"] = "\n".join(
        f"{e.id} {e.title} {e.body} {[c.label for c in e.choices]}" for e in state.events
    )
    return out


# --- The CLI's read-only commands (review 11 item 39) ------------------------------------------


def cli(save_dir: Path, state: GameState, planted: Planted) -> dict[str, str]:
    """What the CLI prints for the save: its read-only commands that read people, rivals and
    their moves."""
    from typer.testing import CliRunner

    from tst.cli import app
    from tst.config import get_settings

    dell = state.company(planted.dell).name
    commands = [
        ["inspect"],
        ["people"],
        ["rivals"],
        ["rival", "--id", str(planted.dell)],
        ["news"],
        ["company", "--rival", dell],
        ["morale", "--person", str(planted.a)],
        ["morale", "--person", str(planted.b)],
    ]
    runner = CliRunner()
    out: dict[str, str] = {}
    old = os.environ.get("TST_SAVE_DIR")
    os.environ["TST_SAVE_DIR"] = str(save_dir)
    get_settings.cache_clear()
    try:
        for args in commands:
            r = runner.invoke(app, [*args[:1], "--save", SLUG, *args[1:]])
            # M71r-A: a command that fails compares nothing; fail loudly instead
            assert r.exit_code == 0, (args, r.output[-400:], repr(r.exception))
            out[f"cli {' '.join(args)}"] = f"{r.exit_code} {_norm(r.output)}"
    finally:
        if old is None:
            os.environ.pop("TST_SAVE_DIR", None)
        else:
            os.environ["TST_SAVE_DIR"] = old
        get_settings.cache_clear()
    return out
