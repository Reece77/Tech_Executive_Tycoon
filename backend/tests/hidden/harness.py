"""The generic hidden-value harness (M67r-B sub-task 1; review 11 ruling 1, item 22).

Ruling 1: for each hidden field in turn, take a played save, vary that field, then serialize
everything that leaves the engine and assert it is byte-identical. Its arms come from
`hidden_names()`, so a field marked hidden later (`tst.sim.hidden.HIDDEN`) is covered without
editing this file.

**The save.** A new game (seed 3, `ex_big_tech_founders`) moved to January 2027, where M62's
rivals' strategies are live, and planted with what the review's leaks needed (each a hidden
value's carrier): three employees with career records (ambitions, stated wishes, a renewal due),
true relationship values between them (chemistry) and a mentor pair; Dell's relation score with
the player and an observed hostile move; one poaching approach the person told of and one they
did not (with the rivals' poach moves); a signed creative lead; a raise request; interviewed
hire and poach candidates. Then one month is played through the API, so month-end records
(reasons, inbox items, texts) exist, and a renewal talk and a one-to-one are left open (their
stored hidden records are arms too).

**An arm.** One (dataclass, hidden field) pair and an instance of it in the save (`SELECT`
names the planted one where the review's leak sits; otherwise the first by id). The field is
moved by `vary` (a small step, so a shown label or band is the same unless the field leaks
exactly; ambitions swapped for kinds the reservation reads differently; loyalty moved two
points with each observer's reveal offset moved to keep the shown range, `_vary_trait`),
written to a copy of the save, and compared with the unvaried copy on:

- **routes:** every GET route of the API (path parameters filled from the save, the arm's own
  entity first), status and body;
- **conversations:** opening each conversation the save supports (contract renewals, a raise,
  counters, a hire and a poach for the planted people, retention talks, one-to-ones, a bid for
  Dell, a board meeting), each on the save as it was: its opening (or refusal), its view and
  its Skip;
- **actions:** every action kind in `ACTION_TYPES`, built from the save's ids, applied to the
  varied state: the refusal message, or the inbox lines it writes;
- **prompts:** every event and text the save writes, and every conversation prompt above, in
  mock mode (the prompts the adapter receives) and in template mode (the words shown);
- **the CLI:** its read-only commands on people, rivals and their moves (review 11 item 39).

An entity arm (`ENTITY_ARMS`) removes a hidden record whole: the untold approach, whose
existence is the hidden value.

The comparison is immediate: a month played after the change would legitimately differ
(hidden values drive outcomes); what the month writes is compared through the actions'
inbox lines and the save's month-end records, which the base month wrote from the same
planted state (decision recorded in the brief).

Arms with no instance in the save are listed in `NOT_PLANTED` with the per-feature test that
covers them; `test_every_hidden_field_has_an_arm` fails on a marked field in neither."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import types
import typing
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.helpers import make_person, with_candidates, with_employee
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.repository import ledger_balances, open_session, save_path, write_session
from tst.db.state_io import load_state, read_meta, sync_state
from tst.loader import LoadedData
from tst.sim.hidden import hidden_names
from tst.sim.media.models import CreativeLead
from tst.sim.people.ambitions import put_record
from tst.sim.people.careers import ApproachNote, CareerRecord, MentorPair
from tst.sim.people.models import PA_KEY, RevealRecord
from tst.sim.people.relationships import Relationship
from tst.sim.rivals.models import PoachApproach, RivalMove
from tst.sim.rivals.strategy.models import Relation, RelationEvent
from tst.sim.rng import RngFactory
from tst.sim.state import (
    GameState,
    StateChanges,
    with_person,
    with_relationship,
    with_reveal,
)
from tst.sim.talent.config import FAMILIES
from tst.sim.talent.models import (
    Assignment,
    Graduate,
    PoolEntry,
    Report,
    RivalShortlist,
    TalentState,
)
from tst.sim.talent.scouts import SCOUT_ROLE, know, with_talent

SEED = 3
SCENARIO = "ex_big_tech_founders"
LATE = 204  # January 2027: M62's strategies act from 192
SLUG = "h"
SALARY = 10_000_000
PROSPECTS = 3  # M70: freelancers planted in the player's pool


@dataclass(frozen=True, slots=True)
class Planted:
    a: int  # employee with a renewal due and the told approach
    b: int  # employee with the untold approach
    c: int  # mentor
    lead: int  # signed creative lead
    dell: int
    untold: int  # approach ids
    told: int
    told_rival: int
    hire: int  # interviewed candidates: job post and poach channel
    poach: int
    scout: int = 0  # M70: a talent scout watching `prospect`, a freelancer in the pool
    prospect: int = 0  # the first of PROSPECTS


# --- The save --------------------------------------------------------------------------------


def client_for(save_dir: Path) -> TestClient:
    os.environ.setdefault("TST_ALLOWED_HOSTS", "testserver")
    os.environ["TST_LLM_ADAPTER"] = "mock"
    get_settings.cache_clear()  # settings read from the environment now, in every arm alike
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=save_dir)
    return TestClient(app)


def _co(state: GameState, name: str) -> int:
    return next(c.id for c in state.companies if c.name == name)


def _take(state: GameState, kind: str) -> tuple[GameState, int]:
    n, ids = state.next_ids.take(kind)  # type: ignore[arg-type]
    return state.evolve(next_ids=ids), n


def plant(state: GameState, loaded: LoadedData) -> tuple[GameState, Planted]:
    """The late, planted state (module docstring)."""
    state = state.evolve(turn=LATE)
    people: list[int] = []
    for level in ("mid", "senior", "staff"):
        state, pid = _take(state, "person")
        state = with_employee(loaded, state, make_person(loaded, pid, level=level), SALARY)
        people.append(pid)
    a, b, c = people
    term = loaded.balance.careers.contract.default_term
    for pid, ambitions, stated in (
        (a, ("money", "title"), ("money",)),
        (b, ("autonomy",), ()),
        (c, ("impact", "stability"), ("impact",)),
    ):
        state = put_record(
            state,
            CareerRecord(
                person_id=pid,
                company_id=state.player.id,
                ambitions=ambitions,
                drawn_turn=LATE - 14,
                level=state.employment_of(pid).level,  # type: ignore[union-attr]
                level_since=LATE - 14,
                ca_mark=10.0,
                mark_turn=LATE - 14,
                joined_turn=LATE - term,
                last_launch_turn=None,
                contract_until=LATE - 1,  # due: a renewal talk can open
                stated=stated,
                stated_turn=LATE - 6 if stated else None,
                raise_asked_turn=LATE - 1 if pid == a else None,  # a raise talk can open
            ),
        )
    for x, y, v in ((a, b, 31.0), (a, c, -12.0), (b, c, 47.0)):
        lo, hi = sorted((x, y))
        state = with_relationship(state, Relationship(lo, hi, v, v - 5.0, LATE - 20))
    careers = state.careers
    state = state.evolve(
        careers=replace(careers, mentors=(MentorPair(a, c, state.player.id, LATE - 8),))
    )

    dell = _co(state, "Dell")
    told_rival = _co(state, "SAP")
    st = state.rival_strategy
    lo, hi = sorted((dell, state.player.id))
    state = state.evolve(
        rival_strategy=replace(
            st,
            relations=(*st.relations, Relation(lo, hi, -37.0)),
            events=(*st.events, RelationEvent(LATE - 2, dell, state.player.id, "hostile_bid")),
        )
    )
    moves: list[RivalMove] = []
    approaches: list[PoachApproach] = []
    notes = list(state.careers.notes)
    for rival, pid, told in ((told_rival, a, True), (dell, b, False)):
        state, mid = _take(state, "rival_move")
        moves.append(RivalMove(mid, rival, LATE, "poach", None, None, "approached a person"))
        state, aid = _take(state, "approach")
        approaches.append(PoachApproach(aid, rival, pid, 13_456_789, LATE))
        notes.append(ApproachNote(aid, told, rival, LATE))
    state = state.evolve(
        rival_moves=(*state.rival_moves, *moves),
        approaches=(*state.approaches, *approaches),
        careers=replace(state.careers, notes=tuple(sorted(notes, key=lambda n: n.approach_id))),
    )

    state, lead = _take(state, "person")
    role = loaded.balance.media.lead_role
    state = with_employee(
        loaded, state, make_person(loaded, lead, role=role, level="senior"), 20_000_000
    )
    lead_rec = CreativeLead(
        person_id=lead,
        creative=13.4,
        vision=11.25,  # off a shown range's rounding edge (11.2 - 0.4 x hw sat on 10.0)
        ego=15.5,
        loyalty=6.5,
        reputation=0.1,
        creative_off=0.3,
        vision_off=-0.4,
        company_id=state.player.id,
        deal_from=LATE - 3,
        deal_to=LATE + 33,
        fee_cents=20_000_000,
    )
    state = state.evolve(media=replace(state.media, leads=(*state.media.leads, lead_rec)))

    first = state.next_ids.person
    state = with_candidates(loaded, state, 2, interviewed=True)
    hire, poach = first, first + 1
    state = state.evolve(
        candidates=tuple(
            replace(x, channel="poach") if x.person_id == poach else x for x in state.candidates
        )
    )
    state, scout, prospect = _plant_talent(state, loaded, b, dell)
    planted = Planted(
        a,
        b,
        c,
        lead,
        dell,
        approaches[1].id,
        approaches[0].id,
        told_rival,
        hire,
        poach,
        scout,
        prospect,
    )
    return state, planted


def _plant_talent(
    state: GameState, loaded: LoadedData, graduate: int, rival: int
) -> tuple[GameState, int, int]:
    """M70 (69): a talent scout assigned and watching a freelancer in the player's pool, with
    a report whose bias is hidden; `graduate` as an own graduate (its yearly mark and growth are
    hidden); and a rival's shortlist of the freelancer (hidden whole)."""
    player = state.player.id
    state, scout = _take(state, "person")
    state = with_employee(
        loaded, state, make_person(loaded, scout, role=SCOUT_ROLE, level="senior"), SALARY
    )
    hw = loaded.balance.reveal.initial_hw
    keys = [*loaded.game_data.skill_keys, PA_KEY]
    attrs = tuple(
        (k, RevealRecord(hw.pa if k == PA_KEY else hw.skill, 0.25, LATE - 3)) for k in keys
    )
    pool: list[PoolEntry] = []
    reports: list[Report] = []
    region = state.person(scout).region
    # Three, so that some outlast the base month: a rival may sign a prospect (69.6).
    for n in range(PROSPECTS):
        state, pid = _take(state, "person")
        person = make_person(loaded, pid, level="senior")
        state = with_person(state, person)
        state = know(state, player, person, RngFactory(SEED), loaded.balance, loaded.game_data)
        pool.append(
            PoolEntry(
                player, pid, LATE - 4, "freelancer", scout, shortlisted=True, watcher_id=scout
            )
        )
        reports.append(Report(scout, pid, player, LATE - 3, 3, attrs, 1.37 - n, n - 0.83))
    talent = TalentState(
        assignments=(Assignment(scout, player, region, None, FAMILIES[0], LATE - 4),),
        pool=tuple(pool),
        reports=tuple(reports),
        graduates=(Graduate(player, graduate, None, LATE - 14, 9.37, LATE - 10, True),),
        shortlists=tuple(RivalShortlist(rival, e.person_id, LATE - 1) for e in pool),
    )
    prospect = pool[0].person_id
    return with_talent(state, talent), scout, prospect


def build_base(save_dir: Path, loaded: LoadedData) -> Planted:
    """Create, plant and play one month (module docstring); the save is `<save_dir>/h`."""
    with client_for(save_dir) as client:
        r = client.post(
            "/api/saves",
            json={"name": SLUG, "seed": SEED, "scenario": SCENARIO, "company_name": "Co"},
        )
        assert r.status_code == 201, r.text
        path = save_path(save_dir, SLUG)
        with write_session(path) as s:
            before = load_state(s)
            state, planted = plant(before, loaded)
            sync_state(s, before, state)
            read_meta(s).current_turn = state.turn
        r = client.post(f"/api/saves/{SLUG}/advance")
        assert r.status_code == 200, r.text
        # conversations already open, so their stored records have hidden fields to vary
        for route, body in (
            (
                "negotiations",
                {"kind": "contract", "params": {"occasion": "renewal", "person_id": planted.c}},
            ),
            ("talks", {"kind": "one_to_one", "params": {"person_id": planted.a}}),
        ):
            r = client.post(f"/api/saves/{SLUG}/{route}", json=body)
            assert r.status_code == 200, (route, r.text)
    return planted


# --- Arms ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Arm:
    cls: type
    field: str
    which: str = ""  # a SELECT key, or "" for the first instance

    @property
    def id(self) -> str:
        return f"{self.cls.__name__}.{self.field}" + (f"[{self.which}]" if self.which else "")


def _dataclass_types(hint: object, seen: dict[type, None]) -> None:
    if isinstance(hint, types.UnionType) or typing.get_origin(hint) is not None:
        for arg in typing.get_args(hint):
            _dataclass_types(arg, seen)
        return
    alias = getattr(hint, "__value__", None)  # a `type X = ...` alias
    if alias is not None:
        _dataclass_types(alias, seen)
        return
    if isinstance(hint, type) and dataclasses.is_dataclass(hint) and hint not in seen:
        seen[hint] = None
        hints = typing.get_type_hints(hint)
        for f in dataclasses.fields(hint):
            _dataclass_types(hints.get(f.name), seen)


def state_types() -> list[type]:
    """Every dataclass reachable from GameState's collections, and the conversations' records
    (stored beside the state)."""
    from tst.sim.meetings.models import Meeting
    from tst.sim.negotiation.models import DealRef, Negotiation
    from tst.sim.talks.models import Talk

    seen: dict[type, None] = {}
    hints = typing.get_type_hints(StateChanges)
    for name in hints:
        _dataclass_types(hints[name], seen)
    for root in (Negotiation, DealRef, Talk, Meeting):
        _dataclass_types(root, seen)
    return list(seen)


def hidden_fields() -> list[tuple[type, str]]:
    return sorted(
        ((t, n) for t in state_types() for n in hidden_names(t)),
        key=lambda x: (x[0].__module__, x[0].__qualname__, x[1]),
    )


def _key(cls: type, name: str) -> str:
    return f"{cls.__module__.removeprefix('tst.sim.')}.{cls.__qualname__}.{name}"


# Where a field's instance is chosen (the planted carrier of the review's leak). Each value
# picks from a class's instances; the arm id carries the key.
SELECT: dict[str, dict[str, Callable[[Any, Planted], bool]]] = {
    "Person": {"": lambda p, pl: p.id == pl.a},
    "CareerRecord": {"": lambda r, pl: r.person_id == pl.a, "b": lambda r, pl: r.person_id == pl.b},
    "Relationship": {"": lambda r, pl: {r.a, r.b} == {pl.a, pl.b}},
    "PoachApproach": {
        "told": lambda x, pl: x.id == pl.told,
        "untold": lambda x, pl: x.id == pl.untold,
    },
    "RivalStrategy": {"": lambda x, pl: x.company_id == pl.dell},
    "Relation": {"": lambda x, pl: pl.dell in (x.a_id, x.b_id)},
    "CreativeLead": {"": lambda x, pl: x.person_id == pl.lead},
    "GeoBlock": {"": lambda x, _pl: x.true_commodity is not None},
}

# Marked fields the save carries no instance of, and what covers them instead. Each needs a
# planted carrier to move into the harness (Follow-ups).
_MEETING = "no board or listing in the save: tests/integration/test_m48_meetings.py"
_MNA = "no bid in progress: tests/integration/test_api.py's M&A name guard"
_PUBLIC = "the player is not listed: tests/integration/test_api_public.py"
_MINE = "no mine: tests/integration/test_api_mining.py"
_LITHO = "no litho programme: tests/integration/test_m33_equipment_api.py"
_PHARMA = "no pharma programme or asset: tests/integration/test_m42_pharma_api.py"
_REF = (
    "built per request from the state and never stored: its inputs are the state's hidden "
    "fields, each an arm here (the conversations surface opens every deal kind the save has)"
)
NOT_PLANTED: dict[str, str] = {
    "meetings.models.MeetingHidden.priorities": _MEETING,
    "meetings.models.MeetingHidden.receptiveness": _MEETING,
    "meetings.models.MeetingHidden.skill": _MEETING,
    "mna.models.Deal.blocked_draw": _MNA,
    "mna.models.TargetFile.counter_exact": _MNA,
    "negotiation.models.DealRef.medians": _REF,
    "negotiation.models.DealRef.zones": _REF,
    "markets_public.models.Listing.demand": _PUBLIC,
    "markets_public.models.PublicCompany.sentiment": _PUBLIC,
    "markets_public.models.PublicCompany.value_cents": _PUBLIC,
    "mining.models.Mine.hidden_grade": _MINE,
    "mining.models.Mine.hidden_ore_mt": _MINE,
    "mining.models.Mine.hidden_overrun": _MINE,
    "mining.models.Mine.hidden_recovery": _MINE,
    "equipment.models.Programme.overrun": _LITHO,
    "equipment.models.Programme.success_u": _LITHO,
    "equipment.models.Programme.work": _LITHO,
    "pharma.models.Asset.efficacy": _PHARMA,
    "pharma.models.Asset.safety": _PHARMA,
    "pharma.models.Programme.efficacy": _PHARMA,
    "pharma.models.Programme.safety": _PHARMA,
    "robotics.models.Zone.decision_turn": (
        "no robotaxi zone: tests/integration/test_m39_robotics_api.py"
    ),
}


def _without_untold(state: GameState, planted: Planted) -> GameState:
    """The save without the approach the person did not tell of (its move and note too)."""
    a = next(x for x in state.approaches if x.id == planted.untold)
    return state.evolve(
        approaches=tuple(x for x in state.approaches if x.id != a.id),
        rival_moves=tuple(
            m
            for m in state.rival_moves
            if not (m.action == "poach" and m.company_id == a.rival_id and m.turn == a.made_turn)
        ),
        careers=replace(
            state.careers, notes=tuple(n for n in state.careers.notes if n.approach_id != a.id)
        ),
    )


# Hidden facts that are a whole record rather than a field: the save with and without it.
def _without_shortlists(state: GameState, _planted: Planted) -> GameState:
    """M70 (69.6): the save without any rival's shortlist of the player's pool."""
    return with_talent(state, replace(state.talent, shortlists=()))


ENTITY_ARMS: dict[str, Callable[[GameState, Planted], GameState]] = {
    "untold approach": _without_untold,
    "rival shortlists": _without_shortlists,  # M70
}


def arms() -> list[Arm]:
    out: list[Arm] = []
    for cls, name in hidden_fields():
        if _key(cls, name) in NOT_PLANTED:
            continue
        picks = SELECT.get(cls.__name__, {"": lambda _x, _p: True})
        out += [Arm(cls, name, which) for which in picks]
    return out


# --- Finding and replacing an instance ---------------------------------------------------------


def _children(obj: object) -> Iterator[tuple[object, Callable[[object], object]]]:
    """(child, rebuild) pairs: `rebuild(new_child)` gives `obj` with that child replaced."""
    if isinstance(obj, tuple):
        for i, x in enumerate(obj):
            yield x, lambda new, i=i: (*obj[:i], new, *obj[i + 1 :])  # type: ignore[misc]
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield v, lambda new, k=k: {**obj, k: new}  # type: ignore[dict-item]
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            if not f.init:
                continue
            yield getattr(obj, f.name), lambda new, n=f.name: replace(obj, **{n: new})  # type: ignore[type-var]


def _find(
    obj: object, cls: type, pick: Callable[[Any], bool]
) -> tuple[object, Callable[[object], object]] | None:
    """The first instance of `cls` under `obj` that `pick` accepts, and how to rebuild `obj`."""
    if isinstance(obj, cls) and pick(obj):
        return obj, lambda new: new
    if not isinstance(obj, tuple | dict) and not (
        dataclasses.is_dataclass(obj) and not isinstance(obj, type)
    ):
        return None
    for child, rebuild in _children(obj):
        hit = _find(child, cls, pick)
        if hit is not None:
            found, inner = hit
            return found, lambda new, rebuild=rebuild, inner=inner: rebuild(inner(new))
    return None


def locate(
    state: GameState, arm: Arm, planted: Planted
) -> tuple[object, Callable[[object], GameState]] | None:
    """The arm's instance in the state and a function giving the state with it replaced."""
    pick = SELECT.get(arm.cls.__name__, {}).get(arm.which, lambda _x, _p: True)
    for name in typing.get_type_hints(StateChanges):
        if name in ("save_meta", "turn"):
            continue
        value = getattr(state, name)
        hit = _find(value, arm.cls, lambda x: pick(x, planted))
        if hit is not None:
            found, rebuild = hit
            return found, lambda new, name=name, rebuild=rebuild: state.evolve(
                **{name: rebuild(new)}  # type: ignore[misc]
            )
    return None


# --- Varying a value --------------------------------------------------------------------------


# each swap changes what 68.6's reservation reads (money, title, stability), so a leak shows
AMBITION_SWAP = {"money": "impact", "title": "learning", "autonomy": "money"}


def vary(value: object, arm: Arm, loaded: LoadedData) -> object:
    """A different value of the same type, a small step from `value` (module docstring)."""
    name = arm.field
    if name == "ambitions":
        assert isinstance(value, tuple)
        return tuple(AMBITION_SWAP.get(k, "money") for k in value)
    if name == "archetype":
        from tst.sim.rivals.strategy.config import ARCHETYPES

        return next(k for k in ARCHETYPES if k != value)
    if isinstance(value, bool):
        return not value
    # A small step: a shown label, band or rounded range stays put unless the field reaches
    # what is shown exactly (the leaks reviews 10 and 11 found were all exact or unrounded).
    if isinstance(value, int):
        return value + max(1, abs(value) // 1000)
    if isinstance(value, float):
        step = max(0.001, abs(value) * 0.001)
        return value + step if value < 0.5 or value > 1.0 else value - step
    if value is None and name.endswith("_turn"):
        return LATE + 40  # a seeded month not yet reached
    if value is None:
        raise AssertionError(f"{arm.id}: no way to vary None")
    if isinstance(value, str):
        return value + "_x"
    if isinstance(value, tuple):
        return tuple(vary(v, arm, loaded) for v in value)
    if dataclasses.is_dataclass(value) and hasattr(value, "items"):  # an AttrSet
        items = value.items  # type: ignore[attr-defined]
        return replace(value, items=tuple((k, min(20.0, v + 0.41)) for k, v in items))  # type: ignore[type-var]
    raise AssertionError(f"{arm.id}: no way to vary a {type(value).__name__}")


# --- What leaves the engine --------------------------------------------------------------------


VOLATILE = re.compile(r'"(size_bytes|last_played|modified|mtime)": ?[^,}]+')


def _norm(text: str) -> str:
    return VOLATILE.sub(r'"\1": _', text)


def route_urls(client: TestClient, state: GameState, planted: Planted) -> list[str]:
    """Every GET route, path parameters filled from the save (the planted entities first)."""
    spec = client.get("/openapi.json").json()
    player = state.player.id
    products = [p.id for p in state.products if p.company_id == player]
    values: dict[str, list[str]] = {
        "save_id": [SLUG],
        "slug": [SLUG],
        "person_id": [str(planted.a), str(planted.b), str(planted.lead)],
        "company_id": [str(planted.dell)],
        "rival_id": [str(planted.dell), str(planted.told_rival)],
        "product_id": [str(x) for x in products[:2]],
        "category": [state.products[0].category] if state.products else [],
        "metric": ["cash", "revenue", "morale"],
    }
    urls: list[str] = []
    for path, ops in sorted(spec["paths"].items()):
        if "get" not in ops or not path.startswith("/api/saves/{save_id}"):
            continue
        params = re.findall(r"{(\w+)}", path)
        options: list[str] = [path]
        for param in params:
            got = values.get(param)
            if not got:
                options = []
                break
            options = [o.replace("{" + param + "}", v, 1) for o in options for v in got]
        urls += options
    return urls


def crawl(client: TestClient, urls: list[str]) -> dict[str, str]:
    out = {}
    for url in urls:
        r = client.get(url)
        out[f"GET {url}"] = f"{r.status_code} {_norm(r.text)}"
    return out


@contextmanager
def copy_of(base_dir: Path, work: Path) -> Iterator[Path]:
    """A fresh copy of the base save's folder (its save and LLM settings) at `work`."""
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(base_dir, work)
    try:
        yield work
    finally:
        shutil.rmtree(work, ignore_errors=True)


CONVERSATION_TYPES = ("Hidden", "Negotiation", "TalkHidden", "MeetingHidden")


def _stores() -> dict[str, Any]:
    from tst.conversations import meeting_store, store, talk_store
    from tst.sim.meetings.config import MEETING_KINDS
    from tst.sim.talks.config import TALK_KINDS

    return {
        **{k: meeting_store for k in MEETING_KINDS},
        **{k: talk_store for k in TALK_KINDS},
        "": store,
    }


def vary_conversation(save_dir: Path, arm: Arm, planted: Planted, loaded: LoadedData) -> bool:
    """Vary the arm's field in the first open stored conversation that carries it; False if
    none does."""
    from sqlalchemy import select

    from tst.db.models import ConversationRow

    stores = _stores()
    with write_session(save_path(save_dir, SLUG)) as s:
        rows = s.scalars(
            select(ConversationRow)
            .where(ConversationRow.status == "open")
            .order_by(ConversationRow.id)
        ).all()
        for row in rows:
            st = stores.get(row.kind, stores[""])
            record = st.load(row.state)
            hit = _find(record, arm.cls, lambda _x: True)
            if hit is None:
                continue
            obj, rebuild = hit
            new = replace(obj, **{arm.field: vary(getattr(obj, arm.field), arm, loaded)})  # type: ignore[type-var]
            row.state = st.dump(rebuild(new))
            return True
    return False


def _write_person(session: Any, person: Any) -> None:
    """A person's hidden traits, potential and personality, which sync_state never rewrites
    (they never change in play)."""
    from sqlalchemy import update

    from tst.db.models import PersonHiddenRow, PersonPersonalityRow
    from tst.sim.people.models import PA_KEY

    for model, items in (
        (PersonHiddenRow, (*person.hidden.items, (PA_KEY, person.potential_ability))),
        (PersonPersonalityRow, person.personality.items),
    ):
        for trait, value in items:
            session.execute(
                update(model)
                .where(model.person_id == person.id, model.trait == trait)
                .values(value=value)
            )


def _delete_gone(session: Any, before: GameState, after: GameState) -> None:
    """Approaches and rival moves an entity arm removes (sync_state only adds them)."""
    from sqlalchemy import delete

    from tst.db.models import PoachApproachRow, RivalMoveRow

    for model, old, new in (
        (PoachApproachRow, before.approaches, after.approaches),
        (RivalMoveRow, before.rival_moves, after.rival_moves),
    ):
        gone = {x.id for x in old} - {x.id for x in new}
        if gone:
            session.execute(delete(model).where(model.id.in_(gone)))


class NotPersisted(AssertionError):
    """The varied state does not survive the save (sync_state writes no change to it)."""


def write_variant(save_dir: Path, change: Callable[[GameState], GameState]) -> GameState:
    path = save_path(save_dir, SLUG)
    with write_session(path) as s:
        before = load_state(s)
        after = change(before)
        sync_state(s, before, after)
        _delete_gone(s, before, after)
        old = {p.id: p for p in before.people}
        for p in after.people:
            if p.id in old and (p.hidden, p.potential_ability, p.personality) != (
                old[p.id].hidden,
                old[p.id].potential_ability,
                old[p.id].personality,
            ):
                _write_person(s, p)
    with open_session(path) as s:
        stored = load_state(s)
    if stored != after:
        raise NotPersisted
    return after


def read_state(save_dir: Path) -> tuple[GameState, dict[Any, int]]:
    with open_session(save_path(save_dir, SLUG)) as s:
        state = load_state(s)
        return state, ledger_balances(s, state.turn)


_LOADS: dict[bytes, GameState] = {}


def _file_bytes(session: Any) -> bytes | None:
    """The save's database and WAL bytes, which fix everything `load_state` reads; None when
    the session's transaction has begun (its own writes need not be in the file yet)."""
    if session.in_transaction():
        return None
    db = Path(str(session.get_bind().url.database))
    wal = db.with_name(db.name + "-wal")
    return db.read_bytes() + b"|" + (wal.read_bytes() if wal.exists() else b"")


@contextmanager
def fast_loads(loaded: LoadedData) -> Iterator[None]:
    """M67r-B (CI time): inside `shown`, a state is loaded once per distinct save content and
    the CLI's data once, test-side only. A state is a function of the file's bytes, so two
    saves that differ in any byte never share one; a session that has begun its transaction
    loads afresh. The engine and the API code are unchanged."""
    import hashlib

    from tst import cli
    from tst.db import repository

    real_load, real_data = repository.load_state, cli.load_all

    def load(session: Any) -> GameState:
        content = _file_bytes(session)
        if content is None:
            return real_load(session)
        key = hashlib.sha256(content).digest()
        if key not in _LOADS:
            _LOADS[key] = real_load(session)
        return _LOADS[key]

    repository.load_state = load  # type: ignore[assignment]
    cli.load_all = lambda _dir: loaded  # type: ignore[assignment,unused-ignore]
    try:
        yield
    finally:
        repository.load_state, cli.load_all = real_load, real_data  # type: ignore[assignment]
        _LOADS.clear()


def shown(save_dir: Path, loaded: LoadedData, planted: Planted) -> dict[str, str]:
    """Everything that leaves the engine for the save at `save_dir` (module docstring)."""
    with fast_loads(loaded):
        return _shown(save_dir, loaded, planted)


def _shown(save_dir: Path, loaded: LoadedData, planted: Planted) -> dict[str, str]:
    from tests.hidden import surfaces

    state, balances = read_state(save_dir)
    out: dict[str, str] = {}
    with client_for(save_dir) as client:
        out.update(crawl(client, route_urls(client, state, planted)))
    out.update(surfaces.actions(state, balances, loaded, planted))
    out.update(surfaces.cli(save_dir, state, planted))
    for mode in ("template", "mock"):  # each talk on the save as it was (they change it)
        out.update(surfaces.conversations(save_dir, state, planted, mode))  # type: ignore[arg-type]
    with restored(save_dir):
        out.update(surfaces.prompts(save_dir, loaded))
    return out


@contextmanager
def restored(save_dir: Path) -> Iterator[None]:
    """Run the block, then put the save folder back as it was."""
    keep = save_dir.with_name(save_dir.name + ".keep")
    if keep.exists():
        shutil.rmtree(keep)
    shutil.copytree(save_dir, keep)
    try:
        yield
    finally:
        shutil.rmtree(save_dir)
        keep.rename(save_dir)


TRAIT = "loyalty"  # the personality trait the harness varies (68.6 and 15.6 read it)
TRAIT_STEP = 2.0  # points: enough to move an unrounded reservation, inside the 1-20 scale


def _vary_trait(state: GameState, pid: int) -> GameState:
    """The person's true loyalty moved by TRAIT_STEP, and each observer's reveal offset moved
    so the range it shows is the same (revealed_range: low = true - hw (1 + offset))."""
    person = state.person(pid)
    true = person.personality[TRAIT]
    delta = -TRAIT_STEP if true > 10.5 else TRAIT_STEP
    items = tuple((k, v + delta if k == TRAIT else v) for k, v in person.personality.items)
    traits = replace(person.personality, items=items)
    state = with_person(state, replace(person, personality=traits))
    for rv in [r for r in state.reveals if r.person_id == pid]:
        rec = rv.record(TRAIT)
        assert rec.hw >= 0.5 + TRAIT_STEP, "an observer knows the trait exactly"
        moved = replace(rec, offset=rec.offset + delta / rec.hw)
        attrs = tuple((k, moved if k == TRAIT else r) for k, r in rv.attributes)
        state = with_reveal(state, replace(rv, attributes=attrs))
    return state


def varied(save_dir: Path, arm: Arm, planted: Planted, loaded: LoadedData) -> bool:
    """Vary the arm's field in the save at `save_dir`; False if the save has no instance."""
    if arm.cls.__name__ in CONVERSATION_TYPES:
        return vary_conversation(save_dir, arm, planted, loaded)
    if arm.id == "Person.personality":
        write_variant(save_dir, lambda s: _vary_trait(s, planted.a))
        return True
    state, _ = read_state(save_dir)
    hit = locate(state, arm, planted)
    if hit is None:
        return False
    obj, _ = hit
    new = replace(obj, **{arm.field: vary(getattr(obj, arm.field), arm, loaded)})  # type: ignore[type-var]

    def change(s: GameState) -> GameState:
        found = locate(s, arm, planted)
        assert found is not None
        return found[1](new)

    write_variant(save_dir, change)
    return True


def crawl_only(save_dir: Path, planted: Planted) -> dict[str, str]:
    """The GET routes alone (the harness's own test)."""
    state, _ = read_state(save_dir)
    with client_for(save_dir) as client:
        return crawl(client, route_urls(client, state, planted))


def differences(a: dict[str, str], b: dict[str, str]) -> list[str]:
    keys = sorted(set(a) | set(b))
    return [k for k in keys if a.get(k) != b.get(k)]


def dump(d: dict[str, str]) -> str:
    return json.dumps(d, indent=1, sort_keys=True)
