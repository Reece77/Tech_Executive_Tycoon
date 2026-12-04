"""Contract talks (docs/formulas.md 68.6, M63): M47's deal kind `contract`.

Pure. A talk negotiates salary a year (the player wants it lower); the package (options, a
title, the term) is set before talks open and moves the person's reservation. The occasion
says who is across the table:

- `hire`, `poach`: an interviewed candidate (a poach candidate from the poach channel); the
  agreement is M47's agreed `make_offer` with the package's options (no title or term: the
  term is the default from joining).
- `renewal`: an employee whose contract term has ended.
- `raise`: an employee with an open raise request (68.3).
- `counter`: an employee with a rival's approach the player knows of.

The reservation and the person's ambitions, morale and loyalty behind it are HIDDEN: they go
to the engine as the deal's zone (`DealRef.zones`) and nowhere else."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Final, Literal

from simcore.kernel.money import Cents, format_money

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import NegotiationRuleError
from tst.sim.people.careers_config import OCCASIONS
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

if TYPE_CHECKING:
    from tst.sim.actions.hiring import Outcome

type Params = Mapping[str, Any]
type Occasion = Literal["hire", "renewal", "raise", "counter", "poach"]

EMPLOYEE_OCCASIONS: Final = ("renewal", "raise", "counter")
CANDIDATE_OCCASIONS: Final = ("hire", "poach")
MONTHS_A_YEAR: Final = 12  # tunable-exempt: calendar
PCT_BP: Final = 100  # tunable-exempt: basis points in 1%


@dataclass(frozen=True, slots=True)
class Package:
    """Set by the player before talks open (68.6)."""

    equity_bp: int = 0
    title: bool = False
    term: int = 0  # months; 0 for the default term


def contract_until(state: GameState, person_id: int, balance: Balance) -> int | None:
    """The month the person's contract term ends: the recorded one, else from joining."""
    e = state.employment_of(person_id)
    if e is None:
        return None
    record = state.careers.record(person_id)
    if record is not None and record.contract_until is not None:
        return record.contract_until
    return e.start_turn + balance.careers.contract.default_term


def renewal_due(state: GameState, person_id: int, balance: Balance) -> bool:
    until = contract_until(state, person_id, balance)
    e = state.employment_of(person_id)
    return (
        until is not None
        and e is not None
        and e.company_id == state.player.id
        and e.status == "active"
        and state.turn >= until
    )


def _occasion(params: Params) -> Occasion:
    occasion = params.get("occasion")
    for o in OCCASIONS:
        if o == occasion:
            return o
    raise NegotiationRuleError(f"the occasion is one of {', '.join(OCCASIONS)}")


def package_of(params: Params, balance: Balance) -> Package:
    cfg = balance.careers.contract
    try:
        equity = int(params.get("equity_bp", 0) or 0)
        term = int(params.get("term", 0) or 0)
    except (TypeError, ValueError) as exc:
        raise NegotiationRuleError("the package's options and term are whole numbers") from exc
    if equity not in cfg.equity_bp:
        raise NegotiationRuleError(f"options are one of {list(cfg.equity_bp)} bp")
    if term and term not in cfg.terms:
        raise NegotiationRuleError(f"the term is one of {list(cfg.terms)} months")
    return Package(equity, bool(params.get("title", False)), term)


def subject_of(state: GameState, params: Params) -> tuple[Occasion, int]:
    """(occasion, the person's id) for the deal's parameters, checked against the state."""
    from tst.sim.hiring.models import Candidate
    from tst.sim.negotiation.actions import pending_approach

    occasion = _occasion(params)
    if occasion == "counter":
        try:
            aid = int(params["approach_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise NegotiationRuleError("the deal needs approach_id") from exc
        approach = pending_approach(state, aid)
        note = state.careers.note(aid)
        if note is not None and not note.told:
            raise NegotiationRuleError(f"no open approach {aid}")
        return occasion, approach.person_id
    try:
        pid = int(params["person_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise NegotiationRuleError("the deal needs person_id") from exc
    if occasion in CANDIDATE_OCCASIONS:
        c = state.candidate(pid)
        if not isinstance(c, Candidate) or c.status != "open" or c.company_id != state.player.id:
            raise NegotiationRuleError(f"candidate {pid} is not open")
        if c.interviewed_turn is None:
            raise NegotiationRuleError("interview the candidate before talking terms (ADR-0016)")
        if state.pending_offer_for(pid) is not None:
            raise NegotiationRuleError("the candidate already has a pending offer")
        if (c.channel == "poach") != (occasion == "poach"):
            raise NegotiationRuleError("a poach talk is with a candidate from the poach channel")
        return occasion, pid
    e = state.employment_of(pid)
    if e is None or e.company_id != state.player.id or e.status != "active":
        raise NegotiationRuleError("they are not one of your active people")
    founder = state.founder_of(state.player.id)
    if founder is not None and founder.id == pid:
        raise NegotiationRuleError("the founder has no contract")
    if occasion == "raise":
        record = state.careers.record(pid)
        if record is None or record.raise_asked_turn is None:
            raise NegotiationRuleError("they have not asked for a raise")
    return occasion, pid


def check_package(state: GameState, occasion: Occasion, pid: int, package: Package) -> None:
    from tst.sim.actions.org import next_level

    if occasion in CANDIDATE_OCCASIONS and (package.title or package.term):
        raise NegotiationRuleError("a hire's package is salary and options only")
    if package.title:
        e = state.employment_of(pid)
        if e is None or next_level(e.level) is None:
            raise NegotiationRuleError("there is no level above theirs")
    if package.equity_bp and occasion in EMPLOYEE_OCCASIONS:
        e = state.employment_of(pid)
        if e is not None and state.grant_for(e.id) is not None:
            raise NegotiationRuleError("they already hold options")


# --- 68.6: market value and reservation (HIDDEN) ------------------------------------------


def market_value(
    state: GameState, pid: int, occasion: Occasion, title: bool, balance: Balance, data: GameData
) -> Cents:
    """V: section 2's salary expectation at their current CA, role and level (the next level's
    band with a title), in the city they work in; a candidate's own expectation."""
    from tst.sim.actions.org import next_level
    from tst.sim.geo.cities import work_multiplier_bp
    from tst.sim.people.formulas import salary_expectation_cents
    from tst.sim.people.models import current_ability

    person = state.person(pid)
    if occasion in CANDIDATE_OCCASIONS:
        if not person.salary_expectation_cents:
            raise NegotiationRuleError("the candidate has no salary expectation")
        return person.salary_expectation_cents
    e = state.employment_of(pid)
    assert e is not None
    level = (next_level(e.level) if title else None) or e.level
    role = data.role(e.role)
    return salary_expectation_cents(
        band_mid_cents=role.salary_band_mid_cents[level],
        ca=current_ability(person, data),
        level_mean=balance.people.level_ca[level].mean,
        region_multiplier_bp=work_multiplier_bp(state, e, balance, data),
        round_to_cents=balance.payroll.salary_round_to_cents,
    )


def reservation_share(
    state: GameState,
    pid: int,
    occasion: Occasion,
    package: Package,
    rng: RngFactory,
    balance: Balance,
) -> float:
    """HIDDEN. R / V = clamp(1 + money + mood + loyalty + occasion - package, r_clamp)."""
    from tst.sim.people.ambitions import MID_TRAIT, TRAIT_SPAN, ambitions_of

    cfg = balance.careers.contract
    ambitions = ambitions_of(state, pid, rng, balance)
    person = state.person(pid)
    # an employee's morale here, a poach candidate's at the rival (68.7); a hire has none
    morale = state.person_state(pid).morale if occasion != "hire" else None
    mood = cfg.morale_weight * (cfg.morale_mid - (morale if morale is not None else cfg.morale_mid))
    loyalty = -cfg.loyalty_weight * (person.personality["loyalty"] - MID_TRAIT) / TRAIT_SPAN
    money = cfg.money_premium if "money" in ambitions else 0.0
    # money-exact: ratio (an equity grant's worth as a share of salary)
    package_part = package.equity_bp / PCT_BP * cfg.equity_value
    if package.title:
        package_part += cfg.title_value[1 if "title" in ambitions else 0]
    if package.term and "stability" in ambitions:
        package_part += cfg.term_value * max(0, package.term // MONTHS_A_YEAR - 1)
    share = 1 + money + mood / 100 + loyalty + cfg.occasion[occasion] - package_part
    return max(cfg.r_clamp.lo, min(cfg.r_clamp.hi, share))


def reservation_cents(
    state: GameState,
    params: Params,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[Occasion, int, Package, Cents, Cents]:
    """HIDDEN. (occasion, person, package, V, R) for a contract talk's parameters."""
    from tst.sim.negotiation.actions import pending_approach

    occasion, pid = subject_of(state, params)
    if occasion == "renewal" and not renewal_due(state, pid, balance):
        raise NegotiationRuleError("their contract has not come up for renewal")
    package = package_of(params, balance)
    check_package(state, occasion, pid, package)
    v = market_value(state, pid, occasion, package.title, balance, data)
    share = reservation_share(state, pid, occasion, package, rng, balance)
    r = math.ceil(v * share)  # money-exact: a share of V (68.6)
    if occasion == "counter":
        offer = pending_approach(state, int(params["approach_id"])).offer_cents
        floor = math.ceil(offer * balance.careers.contract.counter_share)  # money-exact: share
        r = max(r, floor)
    return occasion, pid, package, v, r


# --- Agreement and walk-away (68.6) ---------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AgreeContract:
    """An employee's agreed contract: renewal, raise or counter (a hire agrees by make_offer)."""

    actor_id: int
    person_id: int
    occasion: str
    salary_cents: int
    equity_bp: int = 0
    title: bool = False
    term: int = 0
    approach_id: int = 0
    kind: Literal["agree_contract"] = "agree_contract"


ACTION_TYPES: Final[dict[str, type]] = {"agree_contract": AgreeContract}


def _set_term(state: GameState, pid: int, term: int, balance: Balance) -> GameState:
    from tst.sim.people.ambitions import put_record

    record = state.careers.record(pid)
    if record is None:
        return state
    months = term or balance.careers.contract.default_term
    return put_record(
        state, replace(record, contract_until=state.turn + months, raise_asked_turn=None)
    )


def apply_contract(
    state: GameState, action: AgreeContract, balance: Balance, data: GameData
) -> Outcome:
    from tst.sim.actions.hiring import Outcome, acting_company
    from tst.sim.actions.org import GiveRaise, Promote, give_raise, promote
    from tst.sim.log import inbox_item
    from tst.sim.negotiation.actions import pending_approach
    from tst.sim.state import with_approach
    from tst.sim.talks.actions import _grant

    company = acting_company(state, action.actor_id)
    if action.occasion not in EMPLOYEE_OCCASIONS:
        raise NegotiationRuleError("a hire's contract is agreed by its offer")
    e = state.employment_of(action.person_id)
    if e is None or e.company_id != company or e.status != "active":
        raise NegotiationRuleError("they are not one of your active people")
    if action.salary_cents <= 0:
        raise NegotiationRuleError("salary must be positive")
    entries: tuple[Any, ...] = ()
    logs: tuple[Any, ...] = ()
    if action.salary_cents != e.salary_cents:
        out = give_raise(
            state, GiveRaise(action.actor_id, action.person_id, action.salary_cents), balance
        )
        state, entries, logs = out.state, out.entries, out.log
    if action.title:
        out = promote(state, Promote(action.actor_id, action.person_id), balance, data)
        state, entries, logs = out.state, (*entries, *out.entries), (*logs, *out.log)
    if action.equity_bp:
        try:
            state = _grant(state, action.person_id, action.equity_bp)
        except Exception as exc:  # the pool or an existing grant (TalkRuleError)
            raise NegotiationRuleError(str(exc)) from exc
    state = _set_term(state, action.person_id, action.term, balance)
    if action.occasion == "counter":
        approach = pending_approach(state, action.approach_id)
        state = with_approach(state, replace(approach, status="declined", resolved_turn=state.turn))
        person = state.person(action.person_id)
        logs = (
            *logs,
            inbox_item(
                state.turn,
                company,
                "poach_declined",
                link_kind="person",
                link_id=person.id,
                name=f"{person.first_name} {person.last_name}",
                rival=state.company(approach.rival_id).name,
            ),
        )
    return Outcome(state, entries, logs)


def walk_contract(state: GameState, person_id: int, occasion: str, balance: Balance) -> GameState:
    """68.6: a renewal's or raise's walk-away costs walk_morale with its reason (and answers the
    raise request); a counter's leaves the approach standing; a hire's loses the candidate."""
    from tst.sim.actions.org import bump_morale
    from tst.sim.people.reasons import add_reason
    from tst.sim.state import with_candidate

    if occasion in CANDIDATE_OCCASIONS:
        c = state.candidate(person_id)
        if c is not None and c.status == "open":
            state = with_candidate(state, replace(c, status="declined", resolved_turn=state.turn))
        return state
    if occasion not in ("renewal", "raise"):
        return state
    cost = balance.careers.contract.walk_morale
    state = bump_morale(state, person_id, -cost)
    state = add_reason(state, person_id, "contract_walk", -cost, balance)
    if occasion == "raise":
        from tst.sim.people.ambitions import put_record

        record = state.careers.record(person_id)
        if record is not None:
            state = put_record(state, replace(record, raise_asked_turn=None))
    return state


def contract_facts(
    state: GameState, occasion: Occasion, pid: int, package: Package, balance: Balance
) -> tuple[str, ...]:
    """Public facts the player may cite: their pay now, the occasion and the package."""
    from tst.sim.negotiation.deals import offer_band

    e = state.employment_of(pid)
    person = state.person(pid)
    name = f"{person.first_name} {person.last_name}"
    pay = (
        f"{name} earns {format_money(e.salary_cents)} a year now"
        if e is not None and occasion in EMPLOYEE_OCCASIONS
        else f"{name} is a candidate"
    )
    bits = []
    if package.equity_bp:
        bits.append(f"{package.equity_bp / PCT_BP:g}% in options")
    if package.title:
        bits.append("a promotion")
    if package.term:
        bits.append(f"a {package.term}-month term")
    offer = "The package includes " + ", ".join(bits) if bits else "The offer is salary only"
    why = {
        "hire": "We are hiring for the role",
        "poach": f"{name} would leave their employer to join",
        "renewal": "Their contract is up for renewal",
        "raise": f"{name} asked for a raise",
        "counter": "A rival has approached them",
    }[occasion]
    if occasion == "counter":
        approach = next(
            (a for a in state.approaches if a.person_id == pid and a.status == "pending"), None
        )
        if approach is not None:
            lo, hi = offer_band(approach.offer_cents)
            why = f"A rival offered {format_money(lo)} to {format_money(hi)} a year"
    del balance
    return (pay, why, offer)
