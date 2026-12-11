"""People depth as the player sees it (docs/formulas.md 68.10, M63).

The only reader of `GameState.careers` for the API. It shows exactly: the wishes a person has
stated and when; their promises with deadlines and status; their mentor and mentees with a
pair's effect as a band from the relationship's label; their morale reasons (this month and the
year's top three); their contract's term and the talks open now; and each unit's chemistry as
a band estimated from the labels the player sees, with its predicted change. Never the true
ambitions, a reservation, loyalty, a relationship's value or chemistry's value."""

from __future__ import annotations

from tst.api.schemas.careers import (
    CareerOut,
    MentorOut,
    PersonPromiseOut,
    ReasonOut,
    UnitChemistryOut,
)
from tst.api.views import person_name
from tst.loader import LoadedData
from tst.sim.calendar import format_turn
from tst.sim.people.approaches import known
from tst.sim.people.careers_config import PERSON_PROMISES
from tst.sim.people.contracts import contract_until, renewal_due
from tst.sim.people.person_offers import WISH_WORDS
from tst.sim.people.promises import person_of, promise_words
from tst.sim.people.reasons import public_key, top_reasons, words
from tst.sim.people.relationships import pair_key, relationship_label
from tst.sim.state import GameState

TOP: int = 3  # tunable-exempt: 68.8's top three
YEAR: int = 12  # tunable-exempt: months in a year
CHEMISTRY_WORDS = ("poor", "weak", "neutral", "good", "strong")  # 68.10's bands, low to high


def _label(state: GameState, x: int, y: int, data: LoadedData) -> str | None:
    """The label the player sees for a tracked pair (16.7), else None."""
    key = pair_key(x, y)
    for r in state.relationships_of(x):
        if r.key == key:
            return relationship_label(r.value, data.balance.relationships)
    return None


def _mentor_out(
    state: GameState, other: int, a: int, b: int, start: int, data: LoadedData
) -> MentorOut:
    label = _label(state, a, b, data) or "neutral"
    return MentorOut(
        person_id=other,
        name=person_name(state.person(other)),
        start_turn=start,
        since=format_turn(start),
        effect=data.balance.chemistry.mentor_bands[label],
    )


def _reasons(
    state: GameState, person_id: int, items: tuple[tuple[str, float], ...]
) -> list[ReasonOut]:
    """M67r-B (ruling 3): a reason stored before the fix under an unstated ambition's key is
    shown under "wishes", as new reasons are recorded."""
    return [
        ReasonOut(
            key=(key := public_key(state, person_id, k)), words=words(key, v), points=round(v, 1)
        )
        for k, v in items
    ]


def career_out(state: GameState, person_id: int, data: LoadedData) -> CareerOut:
    b = data.balance
    record = state.careers.record(person_id)
    pair = state.careers.mentor_of(person_id)
    mentees = state.careers.mentees_of(person_id)
    log = state.careers.reason_log(person_id)
    promises = [
        PersonPromiseOut(
            id=p.id,
            kind=p.kind,
            words=promise_words(state, p),
            made_turn=p.made_turn,
            deadline_turn=p.deadline_turn,
            deadline=format_turn(p.deadline_turn),
            status=p.status,
        )
        for p in sorted(state.promises, key=lambda p: -p.id)
        if p.kind in PERSON_PROMISES and person_of(p) == person_id
    ]
    approach = next(
        (
            a
            for a in state.approaches
            if a.person_id == person_id and a.status == "pending" and known(state, a.id)
        ),
        None,
    )
    e = state.employment_of(person_id)
    player = e is not None and e.company_id == state.player.id and e.status == "active"
    until = contract_until(state, person_id, b) if player else None
    due = player and renewal_due(state, person_id, b)
    asked = record.raise_asked_turn if record is not None else None
    occasions = [
        o
        for o, ok in (
            ("renewal", due),
            ("raise", player and asked is not None),
            ("counter", player and approach is not None),
        )
        if ok
    ]
    return CareerOut(
        person_id=person_id,
        stated=[WISH_WORDS.get(k, k) for k in record.stated] if record is not None else [],
        stated_turn=record.stated_turn if record is not None else None,
        promises=promises,
        mentor=None
        if pair is None
        else _mentor_out(state, pair.mentor_id, person_id, pair.mentor_id, pair.start_turn, data),
        mentees=[
            _mentor_out(state, m.mentee_id, m.mentee_id, person_id, m.start_turn, data)
            for m in mentees
        ],
        reasons_now=_reasons(state, person_id, top_reasons(log, state.turn, 1, TOP)),
        reasons_year=_reasons(state, person_id, top_reasons(log, state.turn, YEAR, TOP)),
        contract_until=until,
        contract_ends=format_turn(until) if until is not None else None,
        renewal_due=bool(due),
        raise_asked_turn=asked,
        approach_id=approach.id if approach is not None else None,
        occasions=occasions,
        equity_options_bp=list(b.careers.contract.equity_bp),
        term_options=list(b.careers.contract.terms),
        default_term=b.careers.contract.default_term,
    )


def _band(c: float, data: LoadedData) -> str:
    bands = data.balance.chemistry.bands
    return CHEMISTRY_WORDS[sum(1 for edge in bands if c >= edge)]


def chemistry_out(state: GameState, data: LoadedData) -> list[UnitChemistryOut]:
    """Each unit's chemistry estimated from the labels the player sees (68.10): now, and in a
    year if nobody joins or leaves (pairs settle; labels as today)."""
    from tst.sim.org.rules import org_view

    cfg = data.balance.chemistry
    view = org_view(state, state.player.id)
    names = {u.id: u.name for u in state.active_units(state.player.id)}
    out = []
    for unit, members in sorted(
        view.members.items(), key=lambda kv: (kv[0] is not None, kv[0] or 0)
    ):
        ids = sorted(members)
        n = len(ids) * (len(ids) - 1) // 2
        now = later = 0.0
        for i, x in enumerate(ids):
            for y in ids[i + 1 :]:
                key = pair_key(x, y)
                rel = next((r for r in state.relationships_of(x) if r.key == key), None)
                if rel is None:
                    continue
                points = cfg.label_points[relationship_label(rel.value, data.balance.relationships)]
                months = max(0, state.turn - rel.since_turn)
                w = max(-1.0, min(1.0, points / cfg.span))
                now += w * min(1.0, months / cfg.settle_months)
                later += w * min(1.0, (months + YEAR) / cfg.settle_months)
        c_now, c_later = (now / n, later / n) if n else (0.0, 0.0)
        out.append(
            UnitChemistryOut(
                unit_id=unit,
                name=names.get(unit, "Company") if unit is not None else "Company",
                members=len(ids),
                band=_band(c_now, data),
                band_next_year=_band(c_later, data),
                effect_pct=round(100 * cfg.max_effect * c_now),
                effect_pct_next_year=round(100 * cfg.max_effect * c_later),
            )
        )
    return out
