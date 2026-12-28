"""The generic hidden-value harness (M67r-B sub-task 1; review 11 ruling 1, item 22).

Ruling 1: for each hidden field in turn, take a played save, vary that field, then serialize
everything that leaves the engine and assert it is byte-identical. Its arms come from
`hidden_names()`, so a field marked hidden later (`tst.sim.hidden.HIDDEN`) is covered without
editing this file.

**The save.** A new game (seed 3, `ex_big_tech_founders`) moved to December 2026 (`LATE`, M71r-A),
where M62's rivals' strategies are live, and planted with what the reviews' leaks needed (each a
hidden value's carrier): three employees with career records (ambitions, stated wishes, a renewal
due), true relationship values between them (chemistry) and a mentor pair; Dell's relation score
with the player and an observed hostile move; one poaching approach the person told of and one
they did not (with the rivals' poach moves; made in January 2027, so answered after the played
month), a and b at a high morale; a signed creative lead; a raise request; interviewed
hire and poach candidates; and, from M71r-A (review 12 ruling 2, `carriers.plant_carriers`),
every other system that stores a marked field: products in four categories, board seats, a
listing with analysts and guidance, a target file and a deal in review, an open round with a
term sheet, an offtake, exploration projects, a mine and a power plant, a litho programme,
pharma trials, reviews and assessments, a zone, a medical design, submission and coverage, and a
regulation case and order. Then one month is played through the API (January 2027: the board
meets and the earnings call is held), so month-end records (reasons, inbox items, texts) exist;
a leaver is fired; and a renewal talk, a one-to-one, a board meeting and an earnings call are
left open (their stored hidden records are arms too).

**An arm.** One (dataclass, hidden field) pair and an instance of it in the save (`SELECT`
names the planted one where the review's leak sits; otherwise the first by id). The field is
moved by `vary`: a large step (ruling 2: a share reflected, an amount scaled, a month moved by
`TURN_STEP`, a choice swapped for another kind; loyalty moved with each observer's reveal offset
moved to keep the shown range, `_vary_trait`), so a shown label or band moves if the field
leaks at all. The varied value is written to a copy of the save and compared with the unvaried
copy on:

- **routes:** every GET route of the API (path parameters filled from the save, the arm's own
  entity first; an unfilled parameter fails; optional query strings added), status and body;
  `test_every_route_answers` fails on a route that does not answer 200 (`NOT_OK` excepted);
- **conversations:** opening each conversation the save supports (contract renewals, a raise,
  counters, a hire and a poach for the planted people, retention talks, one-to-ones, bids for
  Dell and the target, a board meeting, an earnings call), each on the save as it was: its
  opening (or refusal), its view and its Skip;
- **actions:** every action kind in `ACTION_TYPES`, built from the save's ids, applied to the
  varied state: the refusal message, or the inbox lines it writes;
- **prompts:** every event and text the save writes, and every conversation prompt above, in
  mock mode (the prompts the adapter receives) and in template mode (the words shown);
- **the CLI:** its read-only commands on people, rivals and their moves (review 11 item 39);
- **the month (R12-03):** one month played from both copies under the same seed (blocking
  events answered first), then routes, actions, prompts and the CLI again with numbers masked:
  a phase that writes a hidden value into words, keys or labels is caught. `OUTCOMES` lists the
  arms whose hidden value decides a public event that month, by design.

An entity arm (`ENTITY_ARMS`) removes a hidden record whole: the untold approach, whose
existence is the hidden value. `PUBLIC_INPUTS` lists the fields that are shown inputs by
design since M67r-B (a talk's public zone), each with its reason.

Every marked field is planted (ruling 2): `NOT_PLANTED` holds only fields never stored in a
save (at most `MAX_NOT_PLANTED`), and `test_every_hidden_field_has_an_arm` fails on a marked
field in no list. `test_marked.py` fails on a field whose comment says it is hidden but is not
marked; `test_a_planted_leak_on_each_surface_fails_the_harness` proves each surface can fail."""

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

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.helpers import answer_events, fund_save, make_person, with_candidates, with_employee
from tests.hidden.carriers import Carried, plant_carriers
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.repository import ledger_balances, open_session, save_path, write_session
from tst.db.state_io import load_state, read_meta, sync_state
from tst.loader import LoadedData
from tst.sim.calendar import turn_to_ym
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
    with_person_state,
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
FUNDING = 5 * 10**11  # cents: $5B of owner's money on turn 0 (fund_save)
LATE = 203  # December 2026: M62's strategies act from 192; the base month ends in January,
# when the board meets and a listed company holds its earnings call (M48)
SLUG = "h"
SALARY = 10_000_000
MORALE = 95.0  # a's and b's planted morale (plant)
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
    carried: Carried | None = None  # M71r-A: every other marked field's carrier
    leaver: int = 0  # M71r-A: fired after the base month, for the former employee's page


# --- The save --------------------------------------------------------------------------------


# CI time (M71r-A): one app per save folder. An app holds only its routes and handlers, and
# its settings are built per request from the environment, so a talk's conversation mode
# still applies; building one cost about 0.7 s, and an arm opened 40 clients. Only the real
# factory's apps are kept: a planted-leak test's own factory builds a fresh app every time.
_APPS: dict[str, FastAPI] = {}
_KEEP_APPS = 4
_REAL_FACTORY = create_app


def _real_factory() -> bool:
    return create_app is _REAL_FACTORY


def client_for(save_dir: Path) -> TestClient:
    os.environ.setdefault("TST_ALLOWED_HOSTS", "testserver")
    os.environ["TST_LLM_ADAPTER"] = "mock"
    get_settings.cache_clear()  # settings read from the environment now, in every arm alike
    key = str(save_dir.resolve())
    app = _APPS.pop(key, None) if _real_factory() else None
    if app is None:
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: Settings(save_dir=save_dir)
    if _real_factory():
        _APPS[key] = app  # most recent last
    while len(_APPS) > _KEEP_APPS:
        _APPS.pop(next(iter(_APPS)))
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
    # a's and b's morale well above any target, so the month's drift (rate x gap) outweighs
    # the noise (whose spread is hidden temperament) and the reason floor: which reason a
    # month records then follows the shown terms, not a hidden value tipping a small change
    # past `careers.reasons.min_points` or across zero (M71r-A, the Relationship.value arm)
    for pid in (a, b):
        state = with_person_state(state, replace(state.person_state(pid), morale=MORALE))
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
    # Made in January 2027, the save's month once the base month has played, so answered the
    # month after the played one: the answer weighs the person's hidden ambitions, loyalty and
    # memory (68.7), and a public answer in the played month would make every one of a's and
    # b's hidden traits an outcome there (M71r-A, the CareerRecord.ambitions arms).
    made = LATE + 1
    for rival, pid, told in ((told_rival, a, True), (dell, b, False)):
        state, mid = _take(state, "rival_move")
        moves.append(RivalMove(mid, rival, made, "poach", None, None, "approached a person"))
        state, aid = _take(state, "approach")
        approaches.append(PoachApproach(aid, rival, pid, 13_456_789, made))
        notes.append(ApproachNote(aid, told, rival, made))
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
    state, carried = plant_carriers(state, loaded, RngFactory(SEED), LATE)
    state, leaver = _take(state, "person")
    state = with_employee(loaded, state, make_person(loaded, leaver, level="mid"), SALARY)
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
        carried,
        leaver,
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
        # M71r-A: the planted plants, mines and programmes cost about $150M a month; the owner's
        # money keeps the month the harness plays solvent (three negative months end a game)
        fund_save(path, FUNDING)
        with write_session(path) as s:
            before = load_state(s)
            state, planted = plant(before, loaded)
            sync_state(s, before, state)
            read_meta(s).current_turn = state.turn
        r = client.post(f"/api/saves/{SLUG}/advance")
        assert r.status_code == 200, r.text
        r = client.post(f"/api/saves/{SLUG}/people/{planted.leaver}/fire")
        assert r.status_code == 200, r.text
        # conversations already open, so their stored records have hidden fields to vary
        for route, body in (
            (
                "negotiations",
                {"kind": "contract", "params": {"occasion": "renewal", "person_id": planted.c}},
            ),
            ("talks", {"kind": "one_to_one", "params": {"person_id": planted.a}}),
            # M71r-A: the board's and the call's stored records (MeetingHidden)
            ("meetings", {"kind": "board", "params": {}}),
            ("meetings", {"kind": "call", "params": {}}),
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
    # M77 (71): the request the board waits on
    "BoardRequest": {"": lambda r, _pl: r.status == "open"},
    # M71r-A: Dell's file (listed: the board bar) and a private company's (its counter)
    "TargetFile": {
        "": lambda x, pl: x.target_id == pl.dell,
        "private": lambda x, pl: pl.carried is not None and x.target_id == pl.carried.private,
    },
    "Relation": {"": lambda x, pl: pl.dell in (x.a_id, x.b_id)},
    "CreativeLead": {"": lambda x, pl: x.person_id == pl.lead},
    "GeoBlock": {"": lambda x, _pl: x.true_commodity is not None},
    "Project": {"": lambda x, _pl: x.hidden_due_turn is not None},  # M71r-A: in permitting
}

# Marked fields the save carries no instance of, and what covers them instead. Every other
# marked field has a planted carrier (`tests.hidden.carriers`, M71r-A ruling 2).
_REF = (
    "built per request from the state and never stored: its inputs are the state's hidden "
    "fields, each an arm here (the conversations surface opens every deal kind the save has)"
)
NOT_PLANTED: dict[str, str] = {
    "negotiation.models.DealRef.medians": _REF,
    "negotiation.models.DealRef.zones": _REF,
}
MAX_NOT_PLANTED = 2  # ruling 2: every marked field planted; only never-stored ones excepted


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


# Marked fields of a stored talk that are made only from shown values when the talk opens
# (58.2 after M67r-B's ruling 2), so moving one moves a shown number by design: the arms that
# vary their true inputs (Person.*, the deal's own fields) open every talk afresh and compare
# its opening, ranges and Skip. The true side of a talk (reservation, patience, priorities,
# openness, jitter) keeps its arms.
_SHOWN_INPUT = "made at the opening from shown values only (negotiation/engine.py, M67r-B)"
PUBLIC_INPUTS: dict[str, str] = {
    "negotiation.models.Hidden.aspiration": (
        "the opening the player is shown: the public zone moved by the skew draw; " + _SHOWN_INPUT
    ),
    "negotiation.models.Hidden.medians": "Skip's terms, the public median; " + _SHOWN_INPUT,
    "negotiation.models.Hidden.public_reservation": (
        "the revealed range's centre, the public estimate; " + _SHOWN_INPUT
    ),
    "negotiation.models.Hidden.offsets": (
        "the revealed range's centre noise around the public estimate, drawn at the opening "
        "(it hides nothing true since M67r-B)"
    ),
    "negotiation.models.Hidden.skill": (
        "the founder's factor from their skills, which the player is shown exactly (hw 0, "
        "people/reveal.py; test_m71r_a_hidden.py::test_the_founders_skills_are_shown_exactly)"
    ),
}


# A selection that carries only some of its class's fields (M71r-A): a listed target's file
# has a board bar and no counter; a private one's a counter and no board bar.
SELECT_FIELDS: dict[tuple[str, str], frozenset[str]] = {
    ("TargetFile", ""): frozenset({"problems", "board_bar"}),
    ("TargetFile", "private"): frozenset({"problems", "counter_exact"}),
}


def arms() -> list[Arm]:
    out: list[Arm] = []
    for cls, name in hidden_fields():
        if _key(cls, name) in NOT_PLANTED or _key(cls, name) in PUBLIC_INPUTS:
            continue
        picks = SELECT.get(cls.__name__, {"": lambda _x, _p: True})
        out += [
            Arm(cls, name, which)
            for which in picks
            if name in SELECT_FIELDS.get((cls.__name__, which), frozenset({name}))
        ]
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

# Ruling 2 (review 12): every arm moves its field by a large step: at least 25% of the value,
# a sign or ordering flip, and across a label's boundary where the field has labels. A shown
# label, band or rounded number then moves if the field reaches it at all.
GROWTH = 0.6  # an unbounded positive value grows by 60%
TURN_STEP = 36  # months: a hidden month moved three years (later if still to come)
CENTS = 1.5  # a hidden amount x1.5
# Bounded scales a value is reflected in (the middle crossed, so every band and label edge
# between the two values is crossed too): (low, high).
SCALES: dict[str, tuple[float, float]] = {
    "CreativeLead.creative": (1.0, 20.0),
    "CreativeLead.ego": (1.0, 20.0),
    "CreativeLead.loyalty": (1.0, 20.0),
    "CreativeLead.vision": (1.0, 20.0),
    "Relationship.value": (-100.0, 100.0),
    "Relationship.start": (-100.0, 100.0),
    "Relation.score": (-100.0, 100.0),
    "Graduate.ca_mark": (1.0, 20.0),
}


def reflect(value: float, lo: float, hi: float) -> float:
    """`value` reflected about the scale's middle; at least a quarter of the half-scale away
    (from the middle itself, the step is that quarter upwards)."""
    mid = (lo + hi) / 2
    out = mid - (value - mid)
    least = (hi - lo) / 8
    if abs(out - value) < least:
        out = value - least if value >= mid else value + least
        out = value + 2 * least if not lo <= out <= hi else out
    return min(hi, max(lo, out))


def _float(value: float, key: str) -> float:
    if key in SCALES:
        return reflect(value, *SCALES[key])
    if value < 0:
        return -value  # a sign flip
    if value == 0:
        return 1.0
    if value <= 1.0:  # a share, probability or unit draw: the ordering flipped
        return reflect(value, 0.0, 1.0)
    return value * (1 + GROWTH)


def vary(value: object, arm: Arm, loaded: LoadedData) -> object:
    """A different value of the same type, a large step from `value` (ruling 2)."""
    name = arm.field
    key = f"{arm.cls.__name__}.{name}"
    if name == "ambitions":
        assert isinstance(value, tuple)
        return tuple(AMBITION_SWAP.get(k, "money") for k in value)
    if name == "archetype":
        from tst.sim.rivals.strategy.config import ARCHETYPES

        return next(k for k in reversed(ARCHETYPES) if k != value)
    if key in CHOICES:
        return CHOICES[key](value, loaded)
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        if name.endswith(("_turn", "_until")) or name == "turn":
            return value + TURN_STEP if value >= LATE else value - TURN_STEP
        if name.endswith("_cents") or arm.cls.__name__ in ("Hidden", "DealRef"):
            return round(value * CENTS)
        return value + max(2, abs(value) // 2)
    if isinstance(value, float):
        return _float(value, key)
    if value is None and name.endswith(("_turn", "_until")):
        return LATE + TURN_STEP  # a seeded month not yet reached
    if value is None:
        raise AssertionError(f"{arm.id}: no way to vary None")
    if isinstance(value, tuple):
        if len(value) == 2 and isinstance(value[0], str):  # a (name, value) pair
            return (value[0], vary(value[1], arm, loaded))
        items = tuple(vary(v, arm, loaded) for v in value)
        return tuple(reversed(items)) if len(items) > 1 and name != "jitter" else items
    if dataclasses.is_dataclass(value) and hasattr(value, "items"):  # an AttrSet
        items = value.items  # type: ignore[attr-defined]
        return replace(value, items=tuple((k, reflect(v, 1.0, 20.0)) for k, v in items))  # type: ignore[type-var]
    raise AssertionError(f"{arm.id}: no way to vary a {type(value).__name__}")


def _other_commodity(value: object, loaded: LoadedData) -> object:
    geo = loaded.game_data.geology
    assert geo is not None
    keys = [c.key for c in geo.commodities if c.key != value]
    return keys[len(keys) // 2]


def _other_kind(value: object, _loaded: LoadedData) -> object:
    from tst.sim.exploration.config import KINDS

    return next(k for k in KINDS if k != value)


def _other_problems(value: object, _loaded: LoadedData) -> object:
    """A target's problems swapped for the ones it does not have (28.4)."""
    from tst.sim.mna.models import PROBLEMS

    assert isinstance(value, tuple)
    return tuple(p for p in PROBLEMS if p not in value)


CHOICES: dict[str, Callable[[object, LoadedData], object]] = {
    "GeoBlock.true_commodity": _other_commodity,
    "GeoBlock.true_kind": _other_kind,
    "TargetFile.problems": _other_problems,
}


# A field shown through a range or a band, moved as far as it can go with what is shown held
# (review 12 R12-04: "move it far, holding every observer's shown range"): a true value with
# its range's offset moved to compensate (formulas 4), or a value moved to the far edge of the
# band or label it is shown in. Every other part of every surface must then be identical.
def _creative(field: str) -> Callable[[Any, LoadedData], Any]:
    def move(lead: Any, loaded: LoadedData) -> Any:
        hw = loaded.balance.media.talent.reveal_hw if lead.titles == 0 else 1.0
        true, off = getattr(lead, field), getattr(lead, f"{field}_off")
        # the offset to its far end (the true value stays inside the range), the truth with it
        target = -1.0 if off >= 0 else 1.0
        d = (off - target) * hw
        d = max(1.0 - true, min(20.0 - true, d))
        return replace(lead, **{field: true + d, f"{field}_off": off - d / hw})

    return move


def _report_bias(keys: Callable[[str], bool], field: str) -> Callable[[Any, LoadedData], Any]:
    """A scout's bias flipped (or grown from zero), each of the report's ranges it moves held
    by its offset (talent/scouts.py report_range: §4's range around the truth plus the bias, at
    the half-width it is read with, M75's minimum included)."""
    from tst.sim.talent.scouts import shown_hw

    def move(report: Any, loaded: LoadedData) -> Any:
        bias = getattr(report, field)
        d = -2 * bias if bias else 5.0
        attrs = tuple(
            (k, replace(rec, offset=rec.offset + d / shown_hw(report, k, loaded.balance)))
            if keys(k)
            else (k, rec)
            for k, rec in report.attributes
        )
        return replace(report, **{field: bias + d}, attributes=attrs)

    return move


def _offer_edge(approach: Any, _loaded: LoadedData) -> Any:
    """A told offer to the far edge of the band of round figures it is told in."""
    from tst.sim.negotiation.deals import offer_band

    c = approach.offer_cents
    band = offer_band(c)
    lo, hi = band
    for new in (lo, hi - 1) if c - lo >= hi - 1 - c else (hi - 1, lo):
        if new != c and offer_band(new) == band:
            return replace(approach, offer_cents=new)
    raise AssertionError("no other offer in the band")


def _label_edge(rel: Any, loaded: LoadedData) -> Any:
    """A relationship to the far edge of the label it is shown as (16.7's bands, on the
    rounded value)."""
    from tst.sim.people.relationships import relationship_label

    cfg = loaded.balance.relationships
    label = relationship_label(rel.value, cfg)
    same = [v for v in range(-100, 101) if relationship_label(v, cfg) == label]
    far = max(same, key=lambda v: abs(v - rel.value))
    assert far != round(rel.value), "a label one value wide"
    return replace(rel, value=float(far))


def _demand_edge(listing: Any, loaded: LoadedData) -> Any:
    """A book's draw to the far edge of the word it is shown as (25.8: never the draw)."""
    from tst.sim.markets_public.formulas import demand_word

    ib = loaded.balance.ipo
    d = listing.demand
    word = demand_word(d, ib)
    same = [x / 100 for x in range(30, 301) if demand_word(x / 100, ib) == word]
    far = max(same, key=lambda x: abs(x - d))
    assert abs(far - d) >= 0.25 * d, "a word too narrow for a large step"
    return replace(listing, demand=far)


OBJECT_VARY: dict[str, Callable[[Any, LoadedData], Any]] = {
    "CreativeLead.creative": _creative("creative"),
    "CreativeLead.vision": _creative("vision"),
    "Report.bias_pa": _report_bias(lambda k: k == PA_KEY, "bias_pa"),
    "Report.bias_skill": _report_bias(lambda k: k != PA_KEY, "bias_skill"),
    "PoachApproach.offer_cents[told]": _offer_edge,  # the untold offer is shown nowhere
    "Relationship.value": _label_edge,
    "Listing.demand": _demand_edge,  # M71r-A: shown as its word by design
}


# --- What leaves the engine --------------------------------------------------------------------


VOLATILE = re.compile(r'"(size_bytes|last_played|modified|mtime)": ?[^,}]+')


def _norm(text: str) -> str:
    return VOLATILE.sub(r'"\1": _', text)


# Required query parameters (review 12 R12-07): a sample for each (test_ten_years.py's, with
# /search asked for a planted person, a rival and a product by name).
REQUIRED_QUERIES: dict[str, list[str]] = {
    "search": ["q={a}", "q=Dell", "q={product}"],
    "refineries/quote": ["recipe=silicon_smelter&region=north_america&size=10000"],
    "fabs/quote": ["node=n28&region=north_america&size=10000"],
    "org/chemistry/move": ["person_id={a_id}", "person_id={hire}"],  # M77 (71.5)
    "power/siting": ["kind=data_centre_general&capacity=2000"],
    "power/quote/plant": ["plant_type=gas&mw=100&region=north_america"],
    "power/quote/ppa": ["region=north_america&producer=nextera&mwh_month=1000&years=10"],
}
# Optional query parameters, beyond each route's defaults: representative values from the save.
OPTIONAL_QUERIES: dict[str, list[str]] = {
    "automation": ["company_id={player}"],
    "automation/digest": ["turn={turn}"],
    "automation/plan": ["company_id={player}"],
    "explain/{metric}": ["entity={a_id}"],
    "fabs/quote": ["node=n7&region=north_america&size=10000&duv=true&country=us"],
    "finance/board": ["company_id={player}"],
    "finance/captable": ["company_id={player}"],
    "finance/divisions": ["period=quarter", "period=year"],
    "finance/statements": ["period=quarter", "period=year&company_id={player}"],
    "finance/summary": ["company_id={player}"],
    "geo/lease-preview": ["city=san_francisco&seats=25"],
    "history/charts": ["company_id={player}"],
    "history/hall-of-fame": ["company_id={player}"],
    "history/storylines": ["company_id={player}"],
    "history/timeline": ["search={a}&category=people", "year={year}&category=rivals"],
    "inbox": ["unread_only=true&limit=5"],
    "markets/{category}": ["region=north_america"],
    "org/team-mood": ["unit_id={unit}"],
    "rankings": ["year={last_year}"],
    "rivals": ["view=markets", "view=startups"],
    "search": ["q={a}&limit=3"],
    "talks": ["person_id={a_id}"],
    "world-news": ["company={dell}", "region=north_america"],
}
# Routes whose reference answer is not 200, each with why (every other must answer 200).
NOT_OK: dict[str, str] = {
    "GET /api/saves/h/explain/morale": (
        "a person metric asked without a person: the route's 400 is its answer (the same "
        "metric with ?entity= is a 200 below)"
    ),
}


def _ids(client: TestClient, state: GameState, planted: Planted) -> dict[str, list[str]]:
    """Each path parameter's values, from the save and from the routes that list them."""
    from tst.sim.org.models import SEATS

    base = f"/api/saves/{SLUG}"
    player = state.player.id
    products = [p.id for p in state.products if p.company_id == player]

    def listed(route: str, items: str, key: str) -> list[str]:
        body = client.get(f"{base}/{route}").json()
        return [str(x[key]) for x in body[items] if x.get(key) is not None][:1]

    events = client.get(f"{base}/events").json()
    carried = planted.carried
    assert carried is not None
    return {
        "save_id": [SLUG],
        "slug": [SLUG],
        "person_id": [str(planted.a), str(planted.b), str(planted.lead)],
        "company_id": [str(planted.dell)],
        "rival_id": [str(planted.dell), str(planted.told_rival)],
        "product_id": [str(x) for x in products[:2]],
        "category": [state.products[0].category] if state.products else [],
        "metric": ["cash", "revenue", "morale"],
        "seat": [SEATS[0]],
        "event_id": [str(e["event_id"]) for e in (events["open"] + events["recent"])[:1]],
        "item_id": listed("inbox", "items", "item_id"),
        "negotiation_id": listed("negotiations", "items", "negotiation_id"),
        "talk_id": listed("talks", "items", "talk_id"),
        "meeting_id": listed("meetings", "items", "meeting_id"),
        "contract": ["commodity"],
        "contract_id": [str(carried.contract)],
        "sheet_id": [str(carried.sheet)],
        "facility_id": [str(carried.plant)],
        "car_id": [str(carried.car)],
    }


_SPEC: dict[str, Any] = {}


def route_urls(client: TestClient, state: GameState, planted: Planted) -> list[str]:
    """Every GET route, path parameters filled from the save (the planted entities first),
    each required query sampled and each optional one also set (review 12 R12-07). A route
    with a parameter the save cannot fill is an error: plant what it needs."""
    if not _real_factory():  # a planted-leak test's app has its own routes
        spec = client.get("/openapi.json").json()
    else:  # the routes are the code's, the same for every save (CI time)
        if not _SPEC:
            _SPEC.update(client.get("/openapi.json").json())
        spec = _SPEC
    values = _ids(client, state, planted)
    fill = {
        "a": state.person(planted.a).last_name,
        "a_id": str(planted.a),
        "hire": str(planted.hire),
        "player": str(state.player.id),
        "turn": str(state.turn - 1),
        "year": str(turn_to_ym(state.turn)[0]),
        "last_year": str(turn_to_ym(state.turn)[0] - 1),
        "dell": str(planted.dell),
        "product": next((p.name for p in state.products if p.company_id == state.player.id), "a"),
        "unit": str(next((u.id for u in state.units if u.company_id == state.player.id), 0)),
    }
    # a route whose parameter names another kind of entity than its name says elsewhere
    only = {"people/{person_id}/former": {"person_id": [str(planted.leaver)]}}
    urls: list[str] = []
    dropped: list[str] = []
    prefix = "/api/saves/{save_id}/"
    for path, ops in sorted(spec["paths"].items()):
        if "get" not in ops or not path.startswith("/api/saves/{save_id}"):
            continue
        short = path.removeprefix(prefix)
        params = ops["get"].get("parameters", [])
        required = [p["name"] for p in params if p.get("in") == "query" and p.get("required")]
        if required and short not in REQUIRED_QUERIES:
            dropped.append(f"{path}: no sample for {required}")
            continue
        queries = REQUIRED_QUERIES.get(short, [""])
        queries = [*queries, *OPTIONAL_QUERIES.get(short, [])]
        options: list[str] = [path]
        for param in re.findall(r"{(\w+)}", path):
            got = only.get(short, {}).get(param, values.get(param))
            if not got:
                dropped.append(f"{path}: nothing in the save for {{{param}}}")
                options = []
                break
            options = [o.replace("{" + param + "}", v, 1) for o in options for v in got]
        urls += [o + ("?" + q.format(**fill) if q else "") for o in options for q in queries]
    assert not dropped, f"routes the harness cannot reach: {dropped}"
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
    """A person's hidden traits, potential, personality, interests, work style and tags,
    which sync_state never rewrites (they never change in play)."""
    from sqlalchemy import delete, update

    from tst.db.models import (
        PersonHiddenRow,
        PersonInterestRow,
        PersonPersonalityRow,
        PersonRow,
        PersonTagRow,
    )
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
    session.execute(
        update(PersonRow).where(PersonRow.id == person.id).values(work_style=person.work_style)
    )
    for model, col, keys in (
        (PersonInterestRow, "interest", person.interests),
        (PersonTagRow, "tag", person.tags),
    ):
        session.execute(delete(model).where(model.person_id == person.id))
        session.add_all(
            model(person_id=person.id, position=i, **{col: k}) for i, k in enumerate(keys)
        )


UNSYNCED = ("hidden", "potential_ability", "personality", "interests", "work_style", "tags")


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
            if p.id in old and any(getattr(p, f) != getattr(old[p.id], f) for f in UNSYNCED):
                s.flush()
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


# Review 12 ruling 2 (R12-03): after the immediate comparison each arm plays one month from
# both copies under the same seed and compares again, so a phase that writes a hidden value
# into a stored reason, an inbox line, a history row or a prompt is caught. The month's
# numbers legitimately differ (hidden values drive morale, cash and prices), so they are
# masked; what the month wrote in words, keys and labels must be identical.
NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")

# Arms whose hidden value decides a public event this month, so the month's words differ by
# design; each with the event. Every other arm's month reads the same.
OUTCOMES: dict[str, str] = {
    "Protest.sustain": "a sustained bid protest cancels the award (57): the cancellation is news",
    "Person.skills": (
        "the month's observation narrows each shown range toward the true value (formulas 4, "
        "17.2), so the shown rating that orders the hall of fame's best hires moves with it; "
        "and the analysts read a rival with their true strategy skill (67.6)"
    ),
    # the approaches are answered the month after the played one (plant), so neither their
    # offers nor a's and b's traits decide a public answer here
    # M72 (Reece, 2026-12-21): the base save jumps to LATE with pay at its first month's bands;
    # with the year's wages (M72) its staff are underpaid, and that month's pay events follow
    "CareerRecord.ambitions[b]": (
        "an underpaid employee with the ambition asks for a raise (the raise_request item and "
        "the career page's raise occasion); the ambition itself is never shown"
    ),
    "Relationship.start": (
        "a relationship drifts toward its start each month (formulas 16.7), which moves morale "
        "and so which underpaid event the director picks (a competing offer or a salary survey)"
    ),
    "RevealRecord.offset": (
        "the month's observation narrows a shown range around the true value plus the offset, "
        "so the prompt's list of a person's shown strengths moves with it (as Person.skills)"
    ),
}


def masked(shown_: dict[str, str]) -> dict[str, str]:
    return {k: NUMBER.sub("#", v) for k, v in shown_.items()}


def played(save_dir: Path, loaded: LoadedData, planted: Planted) -> dict[str, str]:
    """One month played through the API, then every route, action refusal, prompt and CLI
    command, numbers masked (conversations are compared immediately: a talk opened next month
    reads the month's state, which these surfaces show)."""
    from tests.hidden import surfaces

    # the month's blocking events answered first, as a player must (first choices)
    answer_events(save_path(save_dir, SLUG), loaded)
    with client_for(save_dir) as client:
        r = client.post(f"/api/saves/{SLUG}/advance")
        assert r.status_code == 200, r.text
    with fast_loads(loaded):
        state, balances = read_state(save_dir)
        out: dict[str, str] = {}
        with client_for(save_dir) as client:
            out.update(crawl(client, route_urls(client, state, planted)))
        out.update(surfaces.actions(state, balances, loaded, planted))
        out.update(surfaces.cli(save_dir, state, planted))
        with restored(save_dir):
            out.update(surfaces.prompts(save_dir, loaded))
    return masked(out)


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


PA_SCALE = (10.0, 200.0)  # potential's scale (Person.potential_ability)


def held(state: GameState, pid: int, moves: Callable[[str, float], float]) -> GameState:
    """The person's skills, personality traits and potential moved to `moves(key, true)`,
    and every observer's reveal offset moved by delta / hw so the range it shows is the same
    (formulas 4: low = true - hw (1 + offset), high = true + hw (1 - offset)). An attribute
    some observer knows exactly (hw below EXACT_HALF_WIDTH) is shown exactly, so it stays."""
    from tst.sim.scale import EXACT_HALF_WIDTH

    person = state.person(pid)
    reveals = [r for r in state.reveals if r.person_id == pid]
    exact = {k for r in reveals for k, rec in r.attributes if rec.hw < EXACT_HALF_WIDTH}
    delta: dict[str, float] = {}

    def moved(items: tuple[tuple[str, float], ...]) -> tuple[tuple[str, float], ...]:
        out = []
        for k, v in items:
            new = v if k in exact else moves(k, v)
            delta[k] = new - v
            out.append((k, new))
        return tuple(out)

    pa = person.potential_ability
    new_pa = pa if PA_KEY in exact else moves(PA_KEY, pa)
    delta[PA_KEY] = new_pa - pa
    person = replace(
        person,
        skills=replace(person.skills, items=moved(person.skills.items)),
        personality=replace(person.personality, items=moved(person.personality.items)),
        potential_ability=new_pa,
    )
    state = with_person(state, person)
    for rv in reveals:
        attrs = tuple(
            (k, replace(rec, offset=rec.offset + delta[k] / rec.hw) if delta.get(k) else rec)
            for k, rec in rv.attributes
        )
        state = with_reveal(state, replace(rv, attributes=attrs))
    return state


def _reflected(only: frozenset[str]) -> Callable[[str, float], float]:
    def move(key: str, value: float) -> float:
        if key not in only:
            return value
        return reflect(value, *PA_SCALE) if key == PA_KEY else reflect(value, 1.0, 20.0)

    return move


def _unrevealed_tag(state: GameState, pid: int, loaded: LoadedData) -> GameState:
    """A behaviour tag the person does not have added, and one they have and no observer has
    been shown taken away (the tag reveals hold what each observer knows)."""
    person = state.person(pid)
    shown = {t for r in state.reveals if r.person_id == pid for t, _ in r.revealed_tags}
    keys = [t.key for t in loaded.game_data.tags]
    tags = [t for t in person.tags if t in shown]
    tags.append(next(t for t in keys if t not in person.tags))
    return with_person(state, replace(person, tags=tuple(sorted(tags))))


def _profile(state: GameState, pid: int, loaded: LoadedData) -> GameState:
    """Interests reversed and another work style, for a person whose profile the player has
    not been shown."""
    person = state.person(pid)
    assert all(r.profile_revealed_turn is None for r in state.reveals if r.person_id == pid), (
        "the profile is shown"
    )
    styles = [w for w in loaded.game_data.work_style_keys if w != person.work_style]
    interests = tuple(i for i in loaded.game_data.interest_keys if i not in person.interests)
    return with_person(
        state,
        replace(person, interests=interests[: max(1, len(person.interests))], work_style=styles[0]),
    )


def _offsets(state: GameState, pid: int) -> GameState:
    """Each of the player's reveal offsets for the person flipped in sign, with the true value
    moved to keep every shown range (so the offset is what changes, and the truth with it)."""
    player = state.player.id
    rv = state.reveal(player, pid)
    assert rv is not None
    moves = {k: -2 * rec.offset * rec.hw for k, rec in rv.attributes}

    def move(key: str, value: float) -> float:
        lo, hi = PA_SCALE if key == PA_KEY else (1.0, 20.0)
        return min(hi, max(lo, value - moves.get(key, 0.0)))  # the truth stays on its scale

    return held(state, pid, move)


# Arms of a person's attributes: (the save with the planted person's field varied).
PERSON_ARMS: dict[str, Callable[[GameState, Planted, LoadedData], GameState]] = {
    "Person.skills": lambda s, pl, _l: held(
        s, pl.a, _reflected(frozenset(k for k, _ in s.person(pl.a).skills.items))
    ),
    "Person.personality": lambda s, pl, _l: held(
        s, pl.a, _reflected(frozenset(k for k, _ in s.person(pl.a).personality.items))
    ),
    "Person.potential_ability": lambda s, pl, _l: held(s, pl.a, _reflected(frozenset({PA_KEY}))),
    "Person.tags": lambda s, pl, ld: _unrevealed_tag(s, pl.b, ld),
    "Person.interests": lambda s, pl, ld: _profile(s, pl.hire, ld),
    "Person.work_style": lambda s, pl, ld: _profile(s, pl.hire, ld),
    "RevealRecord.offset": lambda s, pl, _l: _offsets(s, pl.a),
}


def varied(save_dir: Path, arm: Arm, planted: Planted, loaded: LoadedData) -> bool:
    """Vary the arm's field in the save at `save_dir`; False if the save has no instance."""
    if arm.cls.__name__ in CONVERSATION_TYPES:
        return vary_conversation(save_dir, arm, planted, loaded)
    if arm.id in PERSON_ARMS:
        write_variant(save_dir, lambda s: PERSON_ARMS[arm.id](s, planted, loaded))
        return True
    state, _ = read_state(save_dir)
    hit = locate(state, arm, planted)
    if hit is None:
        return False
    obj, _ = hit
    if arm.id in OBJECT_VARY:
        new = OBJECT_VARY[arm.id](obj, loaded)
    else:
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
