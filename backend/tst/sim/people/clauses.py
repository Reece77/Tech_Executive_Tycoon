"""Contract clauses (docs/formulas.md 71.4, M77): release fee, loyalty bonus, non-compete,
vesting and notice. Pure.

An agreed clause is known to both sides; what stays HIDDEN is the person's reservation it moves
(`contracts.share_fraction` with the true loyalty). A contract without clauses is 68.6's."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import TYPE_CHECKING, Any, Final

from simcore.kernel.money import times

from tst.sim.calendar import MONTHS_PER_YEAR, format_turn, turn_to_ym
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import NegotiationRuleError
from tst.sim.ledger import CASH, GENERAL_ADMIN, OTHER_INCOME, SALARIES, LedgerEntry
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.careers import ContractClauses
from tst.sim.people.models import Employment
from tst.sim.rivals.models import PoachApproach
from tst.sim.state import GameState

if TYPE_CHECKING:
    from tst.sim.people.careers_config import NoncompeteRule

PCT: Final = 100  # tunable-exempt: unit of the % choices
PARAMS: Final = ("release_pct", "bonus_pct", "noncompete", "notice", "vesting")


@dataclass(frozen=True, slots=True)
class Terms:
    """The clauses a package carries, as chosen; the defaults are a contract without any."""

    release_pct: int = 0  # % of a year's agreed salary
    bonus_pct: int = 0  # % of a year's agreed salary
    noncompete: int = 0  # months
    notice: int = 1  # months
    vesting: int = 0  # index of careers.clauses.vesting; 0 is 14.2's

    @property
    def plain(self) -> bool:
        return self == Terms()


def terms_of(params: Mapping[str, Any], balance: Balance) -> Terms:
    """The clauses in a contract talk's parameters, checked against the choices."""
    cfg = balance.careers.clauses
    try:
        got = {k: int(params.get(k, 0) or 0) for k in PARAMS}
    except (TypeError, ValueError) as exc:
        raise NegotiationRuleError("a contract's clauses are whole numbers") from exc
    terms = Terms(
        got["release_pct"],
        got["bonus_pct"],
        got["noncompete"],
        got["notice"] or cfg.notice_months[0],
        got["vesting"],
    )
    for value, choices, words in (
        (terms.release_pct, cfg.release_pct, "the release fee is one of {} % of salary"),
        (terms.bonus_pct, cfg.bonus_pct, "the loyalty bonus is one of {} % of salary"),
        (terms.noncompete, cfg.noncompete_months, "a non-compete is one of {} months"),
        (terms.notice, cfg.notice_months, "notice is one of {} months"),
        (terms.vesting, tuple(range(len(cfg.vesting))), "the vesting choice is one of {}"),
    ):
        if value not in choices:
            raise NegotiationRuleError(words.format(list(choices)))
    return terms


# --- The law of the place (noncompete.yaml) --------------------------------------------------


def rule_of(city: str, data: GameData) -> NoncompeteRule | None:
    """The city's rule, else its country's."""
    if data.noncompete is None:
        return None
    rules = {r.place: r for r in data.noncompete.noncompete}
    if city in rules:
        return rules[city]
    return rules.get(data.city(city).country or "") if data.has_city(city) else None


def law_months(rule: NoncompeteRule | None, turn: int) -> int:
    """The longest non-compete the law allows in the month of `turn`; 0: void."""
    if rule is None:
        return 0
    year, month = turn_to_ym(turn)
    now = f"{year:04d}-{month:02d}"
    limit = rule.max_months
    for start, months in rule.changes:
        if start <= now:
            limit = months
    return limit


def work_place(state: GameState, e: Employment, balance: Balance, data: GameData) -> str:
    from tst.sim.geo.cities import work_city

    return work_city(state, e, balance, data)


def allowed_months(state: GameState, person_id: int, balance: Balance, data: GameData) -> int:
    """The longest non-compete a contract with them can carry today (public)."""
    e = state.employment_of(person_id)
    if e is None:
        return 0
    return law_months(rule_of(work_place(state, e, balance, data), data), state.turn)


def enforceable(state: GameState, person_id: int, balance: Balance, data: GameData) -> int:
    """Months of non-compete in force if they left now: the lower of agreed and allowed."""
    c = state.careers.clause_of(person_id)
    if c is None or not c.noncompete_months:
        return 0
    return min(c.noncompete_months, allowed_months(state, person_id, balance, data))


# --- The reservation (71.4) ------------------------------------------------------------------


def ratio_part(
    terms: Terms, equity_bp: int, years: Fraction, loyalty: Fraction, balance: Balance
) -> Fraction:
    """What the clauses add to R / V: asks, softened by `loyalty` ((loyalty - 10.5) / 9.5, the
    true one for the acceptance check, HIDDEN), less the bonus."""
    cfg = balance.careers.clauses

    def q(x: float) -> Fraction:
        return Fraction(str(x))

    ask = min(q(cfg.release_ask_max), q(cfg.release_ask) * Fraction(terms.release_pct, PCT))
    ask += q(cfg.noncompete_ask) * Fraction(terms.noncompete, MONTHS_PER_YEAR)
    ask += q(cfg.notice_ask) * (terms.notice - cfg.notice_months[0])
    if equity_bp:
        base, chosen = cfg.vesting[0], cfg.vesting[terms.vesting]
        later = (chosen[0] - base[0]) + (chosen[1] - base[1])
        ask += q(cfg.vest_ask) * Fraction(later, MONTHS_PER_YEAR)
    bonus = q(cfg.bonus_worth) * Fraction(terms.bonus_pct, PCT) / max(Fraction(1), years)
    return ask * (1 - q(cfg.taste) * loyalty) - bonus


# --- Signing -----------------------------------------------------------------------------------


def put_clauses(state: GameState, item: ContractClauses | None, person_id: int) -> GameState:
    kept = [c for c in state.careers.clauses if c.person_id != person_id]
    if item is not None:
        kept.append(item)
    new = tuple(sorted(kept, key=lambda c: c.person_id))
    if new == state.careers.clauses:
        return state
    return state.evolve(careers=replace(state.careers, clauses=new))


def sign(
    state: GameState,
    person_id: int,
    company_id: int,
    salary_cents: int,
    equity_bp: int,
    until_turn: int,
    terms: Terms,
    balance: Balance,
) -> GameState:
    """A new contract's clauses replace the old one's; a loyalty bonus still to come carries
    over unless the new contract has its own, and so does the schedule of options held."""
    old = state.careers.clause_of(person_id)
    owed = old is not None and old.bonus_cents > 0 and not old.bonus_paid and not terms.bonus_pct
    cliff, months = (0, 0)
    if equity_bp:
        cliff, months = balance.careers.clauses.vesting[terms.vesting] if terms.vesting else (0, 0)
    elif old is not None:
        cliff, months = old.cliff_months, old.vesting_months
    if terms.plain and not owed and not months:
        return put_clauses(state, None, person_id)
    return put_clauses(
        state,
        ContractClauses(
            person_id=person_id,
            company_id=company_id,
            signed_turn=state.turn,
            until_turn=old.until_turn if owed and old is not None else until_turn,
            release_cents=times(salary_cents, Fraction(terms.release_pct, PCT)),
            bonus_cents=old.bonus_cents
            if owed and old is not None
            else times(salary_cents, Fraction(terms.bonus_pct, PCT)),
            noncompete_months=terms.noncompete,
            notice_months=terms.notice,
            cliff_months=cliff,
            vesting_months=months,
        ),
        person_id,
    )


# --- What they do each month -----------------------------------------------------------------


def notice_end(state: GameState, person_id: int) -> int:
    """The month someone who gives notice now has left: 1 month on, or their contract's."""
    c = state.careers.clause_of(person_id)
    return state.turn + (c.notice_months if c is not None else 1)


def bonus_due(c: ContractClauses | None) -> int:
    return c.bonus_cents if c is not None and not c.bonus_paid else 0


def before_cliff(state: GameState, person_id: int, balance: Balance) -> bool:
    """They hold options on a contract's own schedule and its cliff has not come."""
    c = state.careers.clause_of(person_id)
    e = state.employment_of(person_id)
    grant = state.grant_for(e.id) if e is not None else None
    if c is None or not c.vesting_months or grant is None:
        return False
    return state.turn - grant.start_turn + 1 < c.cliff_months


def poach_hold(state: GameState, person_id: int, balance: Balance, data: GameData | None) -> float:
    """What the clauses take off 15.6's poach score. Every part is agreed and known."""
    c = state.careers.clause_of(person_id)
    e = state.employment_of(person_id)
    if c is None or e is None or not e.salary_cents:
        return 0.0
    cfg = balance.careers.clauses
    # money-exact: ratio
    hold = cfg.bonus_hold * bonus_due(c) / e.salary_cents
    if before_cliff(state, person_id, balance):
        hold += cfg.cliff_hold
    months = enforceable(state, person_id, balance, data) if data else c.noncompete_months
    return hold + cfg.noncompete_pull * months / MONTHS_PER_YEAR


def leave_factor(state: GameState, person_id: int, balance: Balance) -> float:
    """What the clauses do to the monthly resignation chance."""
    c = state.careers.clause_of(person_id)
    if c is None:
        return 1.0
    cfg = balance.careers.clauses
    out = cfg.bonus_leave if bonus_due(c) else 1.0
    return out * cfg.cliff_leave if before_cliff(state, person_id, balance) else out


def meet_chance(state: GameState, approach: PoachApproach, balance: Balance) -> float:
    """The chance a rival with the cash meets a release fee: less the dearer it is."""
    c = state.careers.clause_of(approach.person_id)
    e = state.employment_of(approach.person_id)
    if c is None or not c.release_cents or e is None or not e.salary_cents:
        return 1.0
    cfg = balance.careers.clauses
    # money-exact: ratio
    return min(cfg.meet_max, cfg.meet_scale * e.salary_cents / c.release_cents)


def bonuses_month(
    state: GameState,
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    """Phase 8: a loyalty bonus is paid in the last month of its term to someone still here
    and not on notice; giving notice first loses it."""
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    for c in state.careers.clauses:
        e = state.employment_of(c.person_id)
        due = bonus_due(c) and state.turn >= c.until_turn - 1
        if not due or e is None or e.status != "active" or e.company_id != c.company_id:
            continue
        person = state.person(c.person_id)
        name = f"{person.first_name} {person.last_name}"
        entries.append(
            LedgerEntry.transfer(
                turn=state.turn,
                entity_id=c.company_id,
                memo=f"Loyalty bonus: {name}",
                debit=SALARIES,
                credit=CASH,
                amount=c.bonus_cents,
            )
        )
        logs.append(
            inbox_item(
                state.turn,
                c.company_id,
                "loyalty_bonus_paid",
                link_kind="person",
                link_id=c.person_id,
                name=name,
                bonus_cents=c.bonus_cents,
            )
        )
        state = put_clauses(state, replace(c, bonus_paid=True), c.person_id)
    return state, tuple(entries), tuple(logs)


def departure_payments(
    state: GameState, balance: Balance, data: GameData
) -> tuple[tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    """Phase 1, after approaches are answered: for each person who took a rival's offer this
    month, the rival pays the release fee it met, and the employer pays for the months of a
    non-compete where the law makes it."""
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    for a in state.approaches:
        c = state.careers.clause_of(a.person_id)
        e = state.employment_of(a.person_id)
        if a.status != "accepted" or a.resolved_turn != state.turn or c is None or e is None:
            continue
        person = state.person(a.person_id)
        name = f"{person.first_name} {person.last_name}"
        rival = state.company(a.rival_id)
        months = enforceable(state, a.person_id, balance, data)
        if c.release_cents:
            for entity, debit, credit in (
                (c.company_id, CASH, OTHER_INCOME),
                (rival.id, GENERAL_ADMIN, CASH),
            ):
                entries.append(
                    LedgerEntry.transfer(
                        turn=state.turn,
                        entity_id=entity,
                        memo=f"Release fee: {name}",
                        debit=debit,
                        credit=credit,
                        amount=c.release_cents,
                    )
                )
            logs.append(
                inbox_item(
                    state.turn,
                    c.company_id,
                    "release_fee_met",
                    link_kind="person",
                    link_id=person.id,
                    name=name,
                    rival=rival.name,
                    fee_cents=c.release_cents,
                )
            )
        if not months:
            continue
        rule = rule_of(work_place(state, e, balance, data), data)
        share = Fraction(str(rule.pay_share)) if rule is not None else Fraction(0)
        pay = times(e.salary_cents, share * Fraction(months, MONTHS_PER_YEAR))
        if pay:
            entries.append(
                LedgerEntry.transfer(
                    turn=state.turn,
                    entity_id=c.company_id,
                    memo=f"Non-compete pay: {name}",
                    debit=SALARIES,
                    credit=CASH,
                    amount=pay,
                )
            )
        logs.append(
            inbox_item(
                state.turn,
                c.company_id,
                "noncompete_starts",
                link_kind="person",
                link_id=person.id,
                name=name,
                rival=rival.name,
                months=months,
                until=format_turn(notice_end(state, person.id) + months),
                pay_cents=pay,
            )
        )
    return tuple(entries), tuple(logs)
