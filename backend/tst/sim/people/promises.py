"""Promises to a person (docs/formulas.md 68.5, M63): made in a one-to-one for the person's
stated wish, judged in phase 12 on engine facts, and remembered when broken. The promise record
is 29.2's `Promise` (kind one of `PERSON_PROMISES`, `level` the person's id)."""

from __future__ import annotations

from tst.sim.data_models import Balance, GameData
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.careers_config import PERSON_PROMISES
from tst.sim.people.models import Employment
from tst.sim.press.models import Promise, PromiseStatus
from tst.sim.rng import RngFactory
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


# --- Making (68.5) and the stated wish (68.2) -------------------------------------------------


def trust(state: GameState, person_id: int) -> float:
    """HIDDEN: the person's true relationship with their company's founder (16.7), 0 when
    untracked."""
    e = state.employment_of(person_id)
    founder = state.founder_of(e.company_id) if e is not None else None
    if founder is None:
        return 0.0
    from tst.sim.people.relationships import pair_key

    key = pair_key(person_id, founder.id)
    rel = next((r for r in state.relationships_of(founder.id) if r.key == key), None)
    return rel.value if rel is not None else 0.0


def state_wish(state: GameState, person_id: int, rng: RngFactory, balance: Balance) -> GameState:
    """68.2: `listen` brings out a stated wish: their first ambition with chance base +
    per_trust x trust, else another kind by weight; from clear_trust both ambitions, truly."""
    from dataclasses import replace

    from tst.sim.people.ambitions import (
        DECISION_FAMILY,
        STATED_KIND,
        career_gen,
        put_record,
        weights,
    )
    from tst.sim.people.careers_config import AMBITIONS

    record = state.careers.record(person_id)
    if record is None or not record.ambitions:
        return state
    cfg = balance.careers.reveal
    t = trust(state, person_id)
    if t >= cfg.clear_trust:
        stated = record.ambitions
    else:
        gen = career_gen(rng, state.turn, DECISION_FAMILY, person_id, state.turn, STATED_KIND)
        u_true, u_other = float(gen.random()), float(gen.random())
        chance = max(0.0, min(1.0, cfg.base + cfg.per_trust * t))
        if u_true < chance:
            stated = record.ambitions[:1]
        else:
            person = state.person(person_id)
            ws = weights(person, person.age(state.turn), balance.careers.ambitions)
            others = [i for i, k in enumerate(AMBITIONS) if k != record.ambitions[0]]
            total = sum(ws[i] for i in others)
            acc, pick = 0.0, others[-1]
            for i in others:
                acc += ws[i]
                if u_other * total < acc:
                    pick = i
                    break
            stated = (AMBITIONS[pick],)
    return put_record(state, replace(record, stated=stated, stated_turn=state.turn))


def make_person_promise(
    state: GameState,
    company_id: int,
    person_id: int,
    kind: str,
    months: int,
    balance: Balance,
    *,
    salary_cents: int | None = None,
) -> GameState:
    """68.5: a promise for the stated wish (not a promotion, which keeps 61.2's rules). A
    raise's amount is on `salary_cents`, the pay its words were made from (default: today's)."""
    from simcore.kernel.money import times

    from tst.sim.errors import TalkRuleError
    from tst.sim.people.person_offers import has_open_promise
    from tst.sim.state import with_promise

    pb = balance.promises
    if kind not in PERSON_PROMISES or kind == "promotion":
        raise TalkRuleError(f"no promise {kind!r}")
    if months != pb.months[kind]:
        raise TalkRuleError("that promise's deadline is out of bounds")
    if has_open_promise(state, person_id):
        raise TalkRuleError("one open promise to a person at a time")
    e = state.employment_of(person_id)
    assert e is not None
    baseline = 0
    if kind == "raise":
        pay = e.salary_cents if salary_cents is None else salary_cents
        baseline = times(pay, 1 + pb.raise_share)
    elif kind == "team":
        baseline = pb.team_size
    prid, ids = state.next_ids.take("promise")
    return with_promise(
        state.evolve(next_ids=ids),
        Promise(
            id=prid,
            company_id=company_id,
            kind=kind,
            made_turn=state.turn,
            deadline_turn=state.turn + months,
            level=person_id,
            baseline=baseline,
        ),
    )


# --- Judging and its consequences (68.5) -----------------------------------------------------


def verdict(state: GameState, p: Promise) -> str | None:
    """Kept once true; broken at the deadline or when they leave the company before it."""
    pid = person_of(p)
    e = state.employment_of(pid)
    if e is None or e.company_id != p.company_id or e.status != "active":
        return "broken"
    if _true(state, p, e):
        return "kept"
    return "broken" if state.turn >= p.deadline_turn else None


def _true(state: GameState, p: Promise, e: Employment) -> bool:
    from tst.sim.org.rules import is_remote, org_view

    match p.kind:
        case "raise":
            return e.salary_cents >= p.baseline
        case "project":
            company = state.company(e.company_id)
            if e.unit_id is None:
                product_id = company.root_product_id
            else:
                unit = state.unit(e.unit_id)
                product_id = unit.product_id if unit is not None else None
            product = state.product(product_id) if product_id is not None else None
            if product is None:
                return False
            launched = product.launched_turn is not None and product.launched_turn >= p.made_turn
            return product.status == "in_development" or launched
        case "team":
            view = org_view(state, e.company_id)
            return any(
                u.leader_id == e.person_id and len(view.members.get(u.id, ())) >= p.baseline
                for u in state.active_units(e.company_id)
            )
        case "time_off":
            return is_remote(state, e)
        case "mentor":
            return state.careers.mentor_of(e.person_id) is not None
    return False


def promise_words(state: GameState, p: Promise) -> str:
    """'give Ada Byrne a raise to $110,000 a year by Jun 2020'."""
    from simcore.kernel.money import format_money

    from tst.sim.calendar import format_turn

    pid = person_of(p)
    try:
        person = state.person(pid)
        name = f"{person.first_name} {person.last_name}"
    except KeyError:
        name = "them"
    by = format_turn(p.deadline_turn)
    match p.kind:
        case "raise":
            return f"give {name} a raise to {format_money(p.baseline)} a year by {by}"
        case "project":
            return f"put {name} on a new product's team by {by}"
        case "team":
            return f"give {name} a team of at least {p.baseline} by {by}"
        case "time_off":
            return f"let {name} work remotely by {by}"
        case "mentor":
            return f"find {name} a mentor by {by}"
    return f"promote {name} by {by}"


def reaction(state: GameState, person_id: int, balance: Balance) -> str:
    """68.5: a key person's reaction, by their temperament (the engine's words)."""
    t = state.person(person_id).personality["temperament"]
    cfg = balance.careers
    temper = "hot" if t < cfg.hot_below else "cold" if t > cfg.cold_above else "measured"
    return cfg.reactions[temper]


def is_key(state: GameState, person_id: int, balance: Balance, data: GameData) -> bool:
    """A seat holder, a unit lead, or current ability of promises.key_ca or more."""
    from tst.sim.people.models import current_ability

    e = state.employment_of(person_id)
    if e is None:
        return False
    if any(s.person_id == person_id for s in state.exec_seats):
        return True
    if any(u.leader_id == person_id for u in state.active_units(e.company_id)):
        return True
    return current_ability(state.person(person_id), data) >= balance.promises.key_ca


def consequences(
    state: GameState,
    person_id: int,
    company_id: int,
    kept: bool,
    words: str,
    balance: Balance,
    data: GameData,
    *,
    morale: float,
    loyalty: float,
) -> tuple[GameState, list[LogItem]]:
    """Morale, loyalty and trust (68.5) for a kept or broken promise, its reason, and a key
    person's reaction to a broken one. `morale` and `loyalty` are the signed amounts."""
    from dataclasses import replace

    from tst.sim.people.reasons import add_reason
    from tst.sim.people.relationships import clamp_relationship, pair_key
    from tst.sim.scale import clamp_morale
    from tst.sim.state import with_person, with_person_state, with_relationship

    logs: list[LogItem] = []
    e = state.employment_of(person_id)
    if e is None or e.company_id != company_id or not e.counts_as_staff:
        return state, logs
    ps = state.person_state(person_id)
    if ps.morale is not None and morale:
        state = with_person_state(state, replace(ps, morale=clamp_morale(ps.morale + morale)))
        state = add_reason(
            state, person_id, "promise_kept" if kept else "promise_broken", morale, balance
        )
    person = state.person(person_id)
    if loyalty:
        value = person.personality["loyalty"] + loyalty
        state = with_person(
            state, replace(person, personality=person.personality.updated({"loyalty": value}))
        )
    founder = state.founder_of(company_id)
    pb = balance.promises
    delta = pb.kept_trust * (1 if kept else -pb.broken_mult)
    if founder is not None:
        key = pair_key(person_id, founder.id)
        rel = next((r for r in state.relationships_of(founder.id) if r.key == key), None)
        if rel is not None:
            value = clamp_relationship(rel.value + delta, balance.relationships)
            state = with_relationship(state, replace(rel, value=value))
    if not kept and is_key(state, person_id, balance, data):
        logs.append(
            inbox_item(
                state.turn,
                company_id,
                "promise_broken_reaction",
                link_kind="person",
                link_id=person_id,
                name=f"{person.first_name} {person.last_name}",
                promise=words,
                reaction=reaction(state, person_id, balance),
                years=pb.memory_years,
            )
        )
    return state, logs


def resolve_person(
    state: GameState, p: Promise, result: str, balance: Balance, data: GameData
) -> tuple[GameState, list[LogItem]]:
    """68.5: a kept or broken promise to a person (not a promotion: 61.2's own)."""
    from dataclasses import replace

    from tst.sim.state import with_promise

    pb = balance.promises
    kept = result == "kept"
    sign = 1.0 if kept else -pb.broken_mult
    pid = person_of(p)
    words = promise_words(state, p)
    state, logs = consequences(
        state,
        pid,
        p.company_id,
        kept,
        words,
        balance,
        data,
        morale=sign * pb.kept_morale,
        loyalty=sign * pb.kept_loyalty,
    )
    status: PromiseStatus = "kept" if kept else "broken"
    state = with_promise(state, replace(p, status=status, resolved_turn=state.turn))
    template = "person_promise_kept" if kept else "person_promise_broken"
    logs.insert(
        0,
        inbox_item(
            state.turn, p.company_id, template, link_kind="person", link_id=pid, promise=words
        ),
    )
    return state, logs
