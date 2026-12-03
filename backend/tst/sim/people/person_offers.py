"""What a one-to-one can promise a person (docs/formulas.md 68.2, 68.5, M63): the promise for the
wish they have stated, in words, and the stated wishes as displayed facts. Public: built from
what the person has said and the engine's displayed facts, never from their true ambitions."""

from __future__ import annotations

from tst.sim.data_models import Balance, GameData
from tst.sim.people.careers_config import PROMISE_FOR
from tst.sim.state import GameState
from tst.sim.talks.models import PromiseOffer

LADDER = ("junior", "mid", "senior", "staff", "principal")  # 13.8's promotion ladder
WISH_WORDS = {
    "title": "a promotion",
    "money": "better pay",
    "impact": "to work on something big",
    "autonomy": "more say over their work",
    "learning": "to keep learning",
    "stability": "security",
    "family_time": "more time for family",
}


def stated_facts(state: GameState, person_id: int) -> tuple[str, ...]:
    record = state.careers.record(person_id)
    if record is None or not record.stated:
        return ()
    wishes = " and ".join(WISH_WORDS.get(k, k) for k in record.stated)
    return (f"They have said they want {wishes}",)


def has_open_promise(state: GameState, person_id: int) -> bool:
    from tst.sim.people.careers_config import PERSON_PROMISES

    return any(
        p.open and p.kind in PERSON_PROMISES and (p.level or 0) == person_id for p in state.promises
    )


def person_offer(
    state: GameState, person_id: int, balance: Balance, data: GameData
) -> PromiseOffer | None:
    """68.5: the stated wish's promise (a promotion where nothing is stated, or where the wish
    asks for nothing new), or None where it cannot be made."""
    from simcore.kernel.money import format_money, times

    if has_open_promise(state, person_id):
        return None
    e = state.employment_of(person_id)
    if e is None:
        return None
    record = state.careers.record(person_id)
    wish = record.stated[0] if record is not None and record.stated else "title"
    kind = PROMISE_FOR.get(wish, "promotion")
    pb = balance.promises
    up = LADDER[LADDER.index(e.level) + 1] if e.level in LADDER[:-1] else ""
    if kind == "promotion":
        months = balance.talks.promises.months
        if not up:
            return None
        return PromiseOffer(
            "promotion",
            f"a promotion to {up} within {months} months",
            person_id=person_id,
            months=months,
        )
    months = pb.months[kind]
    match kind:
        case "raise":
            to = times(e.salary_cents, 1 + pb.raise_share)
            words = f"a raise to {format_money(to)} a year within {months} months"
        case "project":
            words = f"a place on a new product's team within {months} months"
        case "team":
            words = f"a team of their own, of at least {pb.team_size}, within {months} months"
        case "time_off":
            words = f"remote working within {months} months"
        case _:
            words = f"a mentor within {months} months"
    return PromiseOffer(kind, words, person_id=person_id, months=months)
