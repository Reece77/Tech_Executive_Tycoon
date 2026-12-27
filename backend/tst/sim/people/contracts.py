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
to the engine as the deal's zone (`DealRef.zones`) and nowhere else. The opening, ranges and
Skip come from the same formula on what the player sees (`public_inputs`, M67r-B ruling 2,
and V at the shown CA, `shown_ability`: M71r-A, review 12 ruling 4)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import TYPE_CHECKING, Any, Final, Literal

from simcore.kernel.money import Cents, format_money

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import NegotiationRuleError
from tst.sim.people import clauses as cl
from tst.sim.people.careers_config import OCCASIONS
from tst.sim.people.clauses import Terms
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
    clauses: Terms = field(default_factory=Terms)  # M77 (71.4)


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


def months_overdue(state: GameState, person_id: int, balance: Balance) -> int:
    """Months the person's contract has run on past its end without a renewal (ruling 6:
    it rolls on month by month at current pay); 0 for anyone not on the player's staff."""
    if not renewal_due(state, person_id, balance):
        return 0
    until = contract_until(state, person_id, balance)
    assert until is not None
    return state.turn - until


def overdue_leave_factor(state: GameState, person_id: int, balance: Balance) -> float:
    """Ruling 6: the resignation chance x (1 + overdue_leave x months overdue), the months
    capped where the morale cost stops."""
    cfg = balance.careers.contract
    months = months_overdue(state, person_id, balance)
    if not months:
        return 1.0
    cap = math.ceil(cfg.overdue_morale_max / cfg.overdue_morale) if cfg.overdue_morale else 0
    return 1.0 + cfg.overdue_leave * min(months, cap)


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
    return Package(equity, bool(params.get("title", False)), term, cl.terms_of(params, balance))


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


def check_package(
    state: GameState,
    occasion: Occasion,
    pid: int,
    package: Package,
    balance: Balance,
    data: GameData,
) -> None:
    from tst.sim.actions.org import next_level

    if occasion in CANDIDATE_OCCASIONS and (package.title or package.term):
        raise NegotiationRuleError("a hire's package is salary and options only")
    if occasion in CANDIDATE_OCCASIONS and not package.clauses.plain:
        raise NegotiationRuleError("clauses are agreed with someone who already works here")
    if package.clauses.noncompete:
        allowed = cl.allowed_months(state, pid, balance, data)
        if package.clauses.noncompete > allowed:
            raise NegotiationRuleError(
                f"the law where they work allows a non-compete of at most {allowed} months"
                if allowed
                else "a non-compete is void where they work"
            )
    if package.clauses.vesting and not package.equity_bp:
        raise NegotiationRuleError("a vesting schedule needs options in the package")
    if package.title:
        e = state.employment_of(pid)
        if e is None or next_level(e.level) is None:
            raise NegotiationRuleError("there is no level above theirs")
    if package.equity_bp and occasion in EMPLOYEE_OCCASIONS:
        e = state.employment_of(pid)
        if e is not None and state.grant_for(e.id) is not None:
            raise NegotiationRuleError("they already hold options")


# --- 68.6: market value and reservation (HIDDEN) ------------------------------------------


def shown_skills(state: GameState, pid: int) -> dict[str, float]:
    """The person's skills as the player sees them: the middles of the ranges the player's
    company is shown, or the scale's middle with no reveal record (M71r-A, ruling 4)."""
    from tst.sim.people.ambitions import MID_TRAIT
    from tst.sim.people.reveal import revealed_range

    person = state.person(pid)
    reveal = state.reveal(state.player.id, pid)
    return {
        k: (sum(revealed_range(person, reveal, k)) / 2) if reveal is not None else MID_TRAIT
        for k, _ in person.skills.items
    }


def shown_ability(state: GameState, pid: int, data: GameData) -> float:
    """The person's CA as the player sees it: section 1's CA of the middles of the skill
    ranges the player's company is shown (formulas.md 4; M71r-A, review 12 ruling 4). With no
    reveal record, the scale's middle for every skill."""
    from tst.sim.people.models import growth_role, role_ability

    person = state.person(pid)
    mids = tuple(shown_skills(state, pid).items())
    return role_ability(replace(person.skills, items=mids), growth_role(person, data))


def market_value(
    state: GameState,
    pid: int,
    occasion: Occasion,
    title: bool,
    balance: Balance,
    data: GameData,
    *,
    shown: bool = False,
) -> Cents:
    """V: section 2's salary expectation at their current CA, role and level (the next level's
    band with a title), in the city they work in; a candidate's own expectation.

    `shown`: at the CA the player sees (`shown_ability`), the public V the opening, ranges and
    Skip come from (M71r-A, review 12 item 1). Without it, at the true CA: HIDDEN, the
    acceptance check's."""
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
        ca=shown_ability(state, pid, data) if shown else current_ability(person, data),
        level_mean=balance.people.level_ca[level].mean,
        region_multiplier_bp=work_multiplier_bp(state, e, balance, data),
        round_to_cents=balance.payroll.salary_round_to_cents,
    )


@dataclass(frozen=True, slots=True)
class Inputs:
    """What 68.6's reservation reads about the person: the true values (HIDDEN, the
    acceptance check's) or the public ones (`public_inputs`, the opening's, ranges' and
    Skip's: M67r-B, review 11 ruling 2)."""

    ambitions: tuple[str, ...]
    morale: float | None  # None: none to read (a hire), counted at the midpoint
    loyalty: float


def true_inputs(
    state: GameState, pid: int, occasion: Occasion, rng: RngFactory, balance: Balance
) -> Inputs:
    """HIDDEN: the stored ambitions, the morale here (a poach candidate's at the rival, 68.7;
    a hire has none) and true loyalty."""
    from tst.sim.people.ambitions import ambitions_of

    morale = state.person_state(pid).morale if occasion != "hire" else None
    loyalty = state.person(pid).personality["loyalty"]
    return Inputs(ambitions_of(state, pid, rng, balance), morale, loyalty)


def public_inputs(state: GameState, pid: int, occasion: Occasion) -> Inputs:
    """What the player sees: only the ambitions the person has stated (68.2), their morale if
    they work here (a candidate's is not shown), and the middle of the loyalty range the
    company is shown (the scale's middle if none)."""
    from tst.sim.people.ambitions import MID_TRAIT
    from tst.sim.people.reveal import revealed_range

    record = state.careers.record(pid)
    stated = record.stated if record is not None and occasion in EMPLOYEE_OCCASIONS else ()
    morale = state.person_state(pid).morale if occasion in EMPLOYEE_OCCASIONS else None
    reveal = state.reveal(state.player.id, pid)
    loyalty = MID_TRAIT
    if reveal is not None:
        lo, hi = revealed_range(state.person(pid), reveal, "loyalty")
        loyalty = (lo + hi) / 2
    return Inputs(stated, morale, loyalty)


def _q(x: float) -> Fraction:
    """A tunable or a trait as an exact rational (a balance value as its decimal)."""
    return Fraction(str(x))


def share_fraction(
    inputs: Inputs, occasion: Occasion, package: Package, balance: Balance
) -> Fraction:
    """R / V = clamp(1 + money + mood + loyalty + occasion - package, r_clamp) (68.6), exact
    (M67r-B, review 11 item 8: a float product decided a cent)."""
    from tst.sim.people.ambitions import MID_TRAIT, TRAIT_SPAN

    cfg = balance.careers.contract
    ambitions = inputs.ambitions
    morale = inputs.morale if inputs.morale is not None else cfg.morale_mid
    mood = _q(cfg.morale_weight) * (_q(cfg.morale_mid) - _q(morale)) / 100
    loyalty = -_q(cfg.loyalty_weight) * (_q(inputs.loyalty) - _q(MID_TRAIT)) / _q(TRAIT_SPAN)
    money = _q(cfg.money_premium) if "money" in ambitions else Fraction(0)
    package_part = Fraction(package.equity_bp, PCT_BP) * _q(cfg.equity_value)
    if package.title:
        package_part += _q(cfg.title_value[1 if "title" in ambitions else 0])
    if package.term and "stability" in ambitions:
        package_part += _q(cfg.term_value) * max(0, package.term // MONTHS_A_YEAR - 1)
    if not package.clauses.plain:  # M77 (71.4)
        years = Fraction(package.term or cfg.default_term, MONTHS_A_YEAR)
        tie = (_q(inputs.loyalty) - _q(MID_TRAIT)) / _q(TRAIT_SPAN)
        package_part -= cl.ratio_part(package.clauses, package.equity_bp, years, tie, balance)
    share = 1 + money + mood + loyalty + _q(cfg.occasion[occasion]) - package_part
    return max(_q(cfg.r_clamp.lo), min(_q(cfg.r_clamp.hi), share))


def reservation_share(
    state: GameState,
    pid: int,
    occasion: Occasion,
    package: Package,
    rng: RngFactory,
    balance: Balance,
) -> float:
    """HIDDEN. R / V from the person's true ambitions, morale and loyalty."""
    inputs = true_inputs(state, pid, occasion, rng, balance)
    return float(share_fraction(inputs, occasion, package, balance))


@dataclass(frozen=True, slots=True)
class Reservation:
    """A contract talk's subject and its reservation, true (HIDDEN) and as the player could
    estimate it (`public`, from `public_inputs`, the shown V and the shown offer band's
    middle). `value` is the true V (HIDDEN)."""

    occasion: Occasion
    pid: int
    package: Package
    value: Cents
    true: Cents
    public: Cents


def reservation_of(
    state: GameState,
    params: Params,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> Reservation:
    """(occasion, person, package, V, R, public R) for a contract talk's parameters."""
    from tst.sim.negotiation.actions import pending_approach
    from tst.sim.negotiation.deals import offer_band

    occasion, pid = subject_of(state, params)
    if occasion == "renewal" and not renewal_due(state, pid, balance):
        raise NegotiationRuleError("their contract has not come up for renewal")
    package = package_of(params, balance)
    check_package(state, occasion, pid, package, balance, data)
    v = market_value(state, pid, occasion, package.title, balance, data)
    v_seen = market_value(state, pid, occasion, package.title, balance, data, shown=True)
    true = share_fraction(
        true_inputs(state, pid, occasion, rng, balance), occasion, package, balance
    )
    seen = share_fraction(public_inputs(state, pid, occasion), occasion, package, balance)
    r, public = math.ceil(v * true), math.ceil(v_seen * seen)  # exact: rationals (item 8)
    if occasion == "counter":
        counter = _q(balance.careers.contract.counter_share)
        offer = pending_approach(state, int(params["approach_id"])).offer_cents
        lo, hi = offer_band(offer)
        r = max(r, math.ceil(offer * counter))
        public = max(public, math.ceil(Fraction(lo + hi, 2) * counter))
    return Reservation(occasion, pid, package, v, r, public)


def reservation_cents(
    state: GameState,
    params: Params,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[Occasion, int, Package, Cents, Cents]:
    """HIDDEN. (occasion, person, package, V, R) for a contract talk's parameters."""
    res = reservation_of(state, params, rng, balance, data)
    return res.occasion, res.pid, res.package, res.value, res.true


def agreement_energy(state: GameState, params: Params, balance: Balance) -> int:
    """The founder energy a contract talk's agreement spends: an offer for a hire or a poach;
    a raise (and a promotion, for a title) for an employee. Checked when the talks open, so
    Skip, always available (ADR-0023 point 5), isn't refused for energy (M67r-B, item 17)."""
    from tst.sim.hiring.formulas import energy_cost

    occasion = str(params.get("occasion", ""))
    if occasion in CANDIDATE_OCCASIONS:
        return energy_cost("offer", balance)
    cost = energy_cost("give_raise", balance)
    if bool(params.get("title", False)):
        cost += energy_cost("promote", balance)
    return cost


def check_agreement_energy(
    state: GameState, actor_id: int, params: Params, balance: Balance
) -> None:
    """Raise InsufficientEnergyError if the actor can't pay for the agreement this month."""
    from tst.sim.errors import InsufficientEnergyError

    energy = state.person_state(actor_id).energy
    need = agreement_energy(state, params, balance)
    if energy is not None and energy < need:
        raise InsufficientEnergyError(
            f"agreeing this contract needs {need} energy; {energy} left this month"
        )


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
    release_pct: int = 0  # M77 (71.4): the clauses, as chosen
    bonus_pct: int = 0
    noncompete: int = 0
    notice: int = 0  # 0 for the default
    vesting: int = 0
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
    before = state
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
    package = Package(
        action.equity_bp,
        action.title,
        action.term,
        cl.terms_of({k: getattr(action, k) for k in cl.PARAMS}, balance),
    )
    if not package.clauses.plain:  # a hand-made action is held to the same rules (71.4)
        check_package(before, "renewal", action.person_id, package, balance, data)
    state = cl.sign(
        state,
        action.person_id,
        company,
        action.salary_cents,
        action.equity_bp,
        state.turn + (action.term or balance.careers.contract.default_term),
        package.clauses,
        balance,
    )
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
    if package.clauses.release_pct:
        bits.append(f"a release fee of {package.clauses.release_pct / PCT_BP:g}x salary")
    if package.clauses.bonus_pct:
        bits.append(f"a loyalty bonus of {package.clauses.bonus_pct}% of salary")
    if package.clauses.noncompete:
        bits.append(f"a {package.clauses.noncompete}-month non-compete")
    if package.clauses.notice > 1:
        bits.append(f"{package.clauses.notice} months' notice")
    if package.clauses.vesting:
        cliff, months = balance.careers.clauses.vesting[package.clauses.vesting]
        bits.append(f"options vesting over {months} months with a {cliff}-month cliff")
    offer = "The package includes " + ", ".join(bits) if bits else "The offer is salary only"
    why = {
        "hire": "We are hiring for the role",
        "poach": f"{name} would leave their employer to join",
        "renewal": "Their contract is up for renewal",
        "raise": f"{name} asked for a raise",
        "counter": "A rival has approached them",
    }[occasion]
    if occasion == "counter":
        # M71r-A (playtest 7 card 5): the approach the person told of, its rival named, and the
        # told offer's band (never an untold approach's)
        told = [
            a
            for a in state.approaches
            if a.person_id == pid
            and a.status == "pending"
            and ((note := state.careers.note(a.id)) is None or note.told)
        ]
        if told:
            approach = min(told, key=lambda a: a.id)
            lo, hi = offer_band(approach.offer_cents)
            rival = state.company(approach.rival_id).name
            why = f"{rival} offered {name} {format_money(lo)} to {format_money(hi)} a year"
    return (pay, why, offer)
