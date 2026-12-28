"""After closing (docs/formulas.md 28.5, M14 sub-task 5): keep the target as a brand
(a company with parent_id, deciding under a directive, its cash swept to the parent) or
integrate it (its products, key people and the pool staff its products need move to the
acquirer; the rest are let go with severance), then 12 months of culture clash.

Monthly draws: stream `integration` (id 38), key (person_id,), for acquired key people's
flight; generated pool staff on stream `people_gen` keyed by the target's stable key."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Literal

from simcore.kernel.money import exact

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import MnaRuleError
from tst.sim.events.models import Modifier
from tst.sim.ledger import (
    CASH,
    COMMON_EQUITY,
    INVESTMENT_SUBSIDIARIES,
    SALARIES,
    LedgerBalances,
    LedgerEntry,
    account_balance,
    apply_entries,
)
from tst.sim.log import LogItem, inbox_item
from tst.sim.mna import formulas as mf
from tst.sim.mna.data import IntegrationBalance
from tst.sim.mna.models import AcquiredPerson, Acquisition, Directive
from tst.sim.org.models import OrgUnit
from tst.sim.people.models import Employment
from tst.sim.products import formulas as pf
from tst.sim.products.models import SELLING, Product
from tst.sim.research.models import ResearchLead
from tst.sim.rivals.models import WorkforcePool
from tst.sim.rng import RngFactory
from tst.sim.scale import clamp_morale
from tst.sim.state import (
    GameState,
    with_acquired_person,
    with_acquisition,
    with_company,
    with_employment,
    with_ownership,
    with_person_state,
    with_product,
    with_research_lead,
    with_stake,
    with_unit,
    without_acquired_person,
)

FUNCTIONS = ("builder", "seller", "marketer")
LEVEL_SKILL = (("junior", 8.5), ("mid", 11.5), ("senior", 14.0))  # tunable-exempt: level bands
TOP_LEVEL = "staff"
POOL_STREAM_PART = 38  # tunable-exempt: people_gen sub-key for pool staff kept (28.5)
SKILL_NEUTRAL = 10.0  # tunable-exempt: output = d / 10 (11.3)


@dataclass(frozen=True, slots=True)
class SetDirective:
    """Energy 2: grow, harvest or defend for a kept brand (28.5)."""

    actor_id: int
    company_id: int
    directive: Directive
    kind: Literal["set_directive"] = "set_directive"


def set_directive(state: GameState, action: SetDirective, parent_id: int) -> GameState:
    company = state.company(action.company_id)
    if company.parent_id != parent_id:
        raise MnaRuleError(f"{company.name} is not one of your brands")
    acquisition = next(a for a in reversed(state.acquisitions) if a.target_id == company.id)
    return with_acquisition(state, replace(acquisition, directive=action.directive))


# --- Culture distance ---------------------------------------------------------------------


def _traits(state: GameState, company_id: int, data: GameData) -> dict[str, float]:
    people = [state.person(e.person_id) for e in state.staff(company_id)]
    keys = [t.key for t in data.personality]
    if not people:
        return {}
    return {k: sum(p.personality[k] for p in people) / len(people) for k in keys}


def distance_between(state: GameState, a: int, b: int, balance: Balance, data: GameData) -> float:
    """0-1: the mean gap of the two companies' average personality traits (28.5)."""
    ta, tb = _traits(state, a, data), _traits(state, b, data)
    gaps = [ta[k] - tb[k] for k in ta if k in tb]
    return mf.personality_distance(gaps, balance.integration)


# --- Closing -----------------------------------------------------------------------------


def after_closing(
    state: GameState,
    acquisition: Acquisition,
    rng: RngFactory,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, Acquisition, list[LedgerEntry], list[LogItem]]:
    """The chosen mode at closing (28.5)."""
    distance = distance_between(
        state, acquisition.acquirer_id, acquisition.target_id, balance, data
    )
    key_people = [e.person_id for e in state.staff(acquisition.target_id)]
    acquisition = replace(acquisition, distance=distance, key_people=len(key_people))
    risky = _risky_person(state, acquisition, key_people)
    until = state.turn + balance.integration.months
    brand = acquisition.mode == "brand"
    tracked = state.company(acquisition.acquirer_id).is_player  # culture clash: the player's
    for pid in key_people if tracked else ():
        mult = balance.mna.problems.key_person_flight_mult if pid == risky else 1.0
        state = with_acquired_person(
            state, AcquiredPerson(pid, acquisition.deal_id, until, brand, mult)
        )
    if brand:
        target = state.company(acquisition.target_id)
        state = with_company(state, replace(target, parent_id=acquisition.acquirer_id))
        kept = tuple(p.id for p in state.company_products(target.id) if p.status != "retired")
        acquisition = replace(acquisition, person_ids=tuple(key_people), product_ids=kept)
        return _liabilities(state, acquisition, balance), acquisition, [], []
    state, acquisition, entries, logs = integrate(state, acquisition, rng, balances, balance, data)
    return _liabilities(state, acquisition, balance), acquisition, entries, logs


def _liabilities(state: GameState, acquisition: Acquisition, balance: Balance) -> GameState:
    """The target's problems after closing, in either mode, on the products' owning company
    (28.2; M15r, Codex review 4 finding 7): customer_concentration multiplies the acquired
    products' churn for the problems.churn_months after closing. tech_debt's quality loss runs
    monthly in _products. Integration's own churn penalty stays in `integrate`."""
    pb = balance.mna.problems
    if "customer_concentration" not in acquisition.problems:
        return state
    for pid in acquisition.product_ids:
        product = state.product(pid)
        if product is not None:
            state = _modifier(
                state, product.company_id, pid, pb.churn_mult, pb.churn_months, state.turn + 1
            )
    return state


def _risky_person(state: GameState, acquisition: Acquisition, people: list[int]) -> int | None:
    """key_person_risk names the target's best-paid key person (28.2; M14 decision)."""
    if "key_person_risk" not in acquisition.problems or not people:
        return None
    pay = {e.person_id: e.salary_cents for e in state.staff(acquisition.target_id)}
    return max(people, key=lambda p: (pay.get(p, 0), -p))


def integrate(
    state: GameState,
    acquisition: Acquisition,
    rng: RngFactory,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, Acquisition, list[LedgerEntry], list[LogItem]]:
    """Fold the target in (28.5): products and their customers, one new unit per product
    with the key people and the pool staff it needs, severance for the rest, the higher
    research lead plus 20% of the lower, and the churn penalty for 6 months."""
    from tst.sim.rivals.setup import hire_key_people

    ib = balance.integration
    acquirer, target = acquisition.acquirer_id, acquisition.target_id
    company = state.company(target)
    products = [p for p in state.company_products(target) if p.status != "retired"]
    if not state.company(acquirer).is_player:
        return _rival_integrate(state, acquisition, products, balances, balance, data)
    unit_ids: list[int] = []
    for product in products:
        held = product.held_feature
        moved = replace(product, company_id=acquirer)
        if held is not None:  # a static incumbent product starts developing (ADR-0017)
            points = pf.held_feature_points(held, data.category(product.category), state.turn)
            moved = replace(moved, held_feature=None, feature_points=points)
        state = with_product(state, moved)
        unit_id, ids = state.next_ids.take("unit")
        state = with_unit(
            state.evolve(next_ids=ids),
            OrgUnit(
                id=unit_id,
                company_id=acquirer,
                kind="team",
                name=f"{product.name} team",
                parent_id=None,
                leader_id=None,
                policy=None,
                created_turn=state.turn,
                product_id=product.id,
            ),
        )
        unit_ids.append(unit_id)
        state = _modifier(state, acquirer, product.id, ib.churn_mult, ib.churn_months)
    # M57r-A (review 10 item 17): a finance line's charter comes with it
    from tst.sim.finserv.charters import on_integrate

    state = on_integrate(state, acquirer, products, balance, data)
    key = [e for e in state.staff(target)]
    arrived = [e.person_id for e in key]
    for index, employment in enumerate(sorted(key, key=lambda e: e.id)):
        unit = unit_ids[index % len(unit_ids)] if unit_ids else None
        state = move_person(state, employment, acquirer, unit)
    kept, let_go, severance = 0, 0, 0
    shares = revenue_shares(state, products)
    sells = {
        p.category
        for p in state.company_products(acquirer)
        if p.status in SELLING and p.id not in {q.id for q in products}
    }
    for function in FUNCTIONS:
        pool = next((p for p in state.company_pools(target) if p.function == function), None)
        if pool is None or pool.headcount <= 0:
            continue
        headcount = round(pool.headcount)
        wanted = [
            round(headcount * share * (1 - synergy(function, product.category in sells, ib)))
            for product, share in zip(products, shares, strict=True)
        ]
        keep = min(headcount, sum(wanted))
        level = level_for(pool.skill)
        before = {e.id for e in state.staff(target)}
        state = hire_key_people(
            state,
            state.company(target),
            [function] * keep,
            rng,
            balance,
            data,
            stream_part=POOL_STREAM_PART + FUNCTIONS.index(function),
            levels=[level] * keep,
        )
        new = sorted((e for e in state.staff(target) if e.id not in before), key=lambda e: e.id)
        slots = [unit_ids[i] for i, n in enumerate(wanted) for _ in range(n)]
        pool_pay = _pool_pay(function, balance, data)
        for employment, unit in zip(new, slots, strict=False):
            # they keep the pay they had in the pool (the function role's mid rate, 15.1)
            employment = replace(employment, salary_cents=pool_pay)
            state = move_person(state, employment, acquirer, unit)
            arrived.append(employment.person_id)
        kept += keep
        gone = headcount - keep
        let_go += gone
        role = balance.rivals.function_roles[function]
        from tst.sim.hiring.formulas import market_mid_cents

        mid = data.role(role).salary_band_mid_cents["mid"]
        bp = data.region(balance.founder.default_region).salary_multiplier_bp
        severance += round(
            exact(gone) * market_mid_cents(mid, bp) / 12 * exact(ib.severance_months)
        )  # tunable-exempt: months a year
        state = _zero_pool(state, pool)
    state, gone_people, paid = _let_go_others(state, acquirer, arrived, ib, data)
    let_go += len(gone_people)
    severance += paid
    arrived = [pid for pid in arrived if pid not in gone_people]
    for lead in [r for r in state.research_leads if r.company_id == target]:
        mine = state.research_lead(acquirer, lead.domain)
        blended = mf.blended_lead(mine, lead.lead, ib)
        state = with_research_lead(state, ResearchLead(acquirer, lead.domain, blended))
    state = with_company(state, replace(company, failed_turn=state.turn))
    state = _reparent(state, target, acquirer, balances, data)
    acquisition = replace(
        acquisition,
        pool_kept=kept,
        let_go=let_go,
        product_ids=tuple(p.id for p in products),
        unit_ids=tuple(unit_ids),
        person_ids=tuple(arrived),
    )
    entries = []
    if severance > 0:
        entries.append(
            LedgerEntry.transfer(
                turn=state.turn,
                entity_id=acquirer,
                memo=f"Severance: {let_go} people let go after acquiring {company.name}",
                debit=SALARIES,
                credit=CASH,
                amount=severance,
            )
        )
    return state, acquisition, entries, []


def _rival_integrate(
    state: GameState,
    acquisition: Acquisition,
    products: list[Product],
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, Acquisition, list[LedgerEntry], list[LogItem]]:
    """A rival folds in a startup (28.6): its products, key people and pool staff join the
    rival (pools merge, skill weighted by headcount); no severance, no culture clash."""
    acquirer, target = acquisition.acquirer_id, acquisition.target_id
    for product in products:
        state = with_product(state, replace(product, company_id=acquirer))
    for employment in sorted(state.staff(target), key=lambda e: e.id):
        state = move_person(state, employment, acquirer, None)
    kept = 0
    for pool in state.company_pools(target):
        if pool.headcount <= 0:
            continue
        mine = next((p for p in state.company_pools(acquirer) if p.function == pool.function), None)
        if mine is None:
            merged = replace(pool, company_id=acquirer)
        else:
            total = mine.headcount + pool.headcount
            skill = (mine.skill * mine.headcount + pool.skill * pool.headcount) / total
            merged = replace(mine, headcount=total, skill=skill)
        from tst.sim.state import with_pool

        state = with_pool(_zero_pool(state, pool), merged)
        kept += round(pool.headcount)
    for lead in [r for r in state.research_leads if r.company_id == target]:
        mine_lead = state.research_lead(acquirer, lead.domain)
        blended = mf.blended_lead(mine_lead, lead.lead, balance.integration)
        state = with_research_lead(state, ResearchLead(acquirer, lead.domain, blended))
    state = with_company(state, replace(state.company(target), failed_turn=state.turn))
    state = _reparent(state, target, acquirer, balances, data)
    state = _clear_rows(state, target)
    acquisition = replace(acquisition, pool_kept=kept, product_ids=tuple(p.id for p in products))
    return state, acquisition, [], []


def _reparent(
    state: GameState, target: int, acquirer: int, balances: LedgerBalances, data: GameData
) -> GameState:
    """M71r-A (review 12 A40): what a folded-in company owned passes to its acquirer with the
    1810, 1820 and 1830 lines closing moved (28.3): its brands' parent, its holdings of them
    (ended and reopened at their carrying amount, as forming a holding passes them, 31.2) and
    its stakes, so nothing is left on a company that is gone."""
    from tst.sim.group.models import Ownership
    from tst.sim.group.ownership import carrying_cents, equity_cents, goodwill_of

    for company in [c for c in state.companies if c.parent_id == target]:
        state = with_company(state, replace(company, parent_id=acquirer))
    for held in [o for o in state.ownerships if o.owner_id == target and o.is_open]:
        carrying = carrying_cents(held, balances, data) if held.id else 0
        goodwill = goodwill_of(state, held) if held.id else 0
        if held.id:
            state = with_ownership(
                state, replace(held, to_turn=state.turn, end_reason="transferred")
            )
        state = with_ownership(
            state,
            Ownership(
                id=0,
                company_id=held.company_id,
                owner_id=acquirer,
                from_turn=state.turn,
                book_cents=carrying,
                equity_cents=equity_cents(balances, held.company_id, data),
                stake_bp=held.stake_at(),
                goodwill_cents=goodwill,
                common_control=True,
            ),
        )
    for stake in [x for x in state.stakes if x.owner_id == target and x.is_open]:
        state = with_stake(state, replace(stake, owner_id=acquirer))
    return state


def _clear_rows(state: GameState, target: int) -> GameState:
    """M67r-A (review 11 #12): a company folded into a rival leaves nothing running: its
    listing row goes, its research projects stop, and its strategy, price wars and planned
    copies end (its relations stay: the record of what happened)."""
    st = state.rival_strategy
    if any(x.company_id == target for x in state.rival_listings):
        state = state.evolve(
            rival_listings=tuple(x for x in state.rival_listings if x.company_id != target)
        )
    projects = tuple(
        replace(p, status="stopped", end_turn=state.turn)
        if p.company_id == target and p.is_active
        else p
        for p in state.research_projects
    )
    if projects != state.research_projects:
        state = state.evolve(research_projects=projects)
    cleared = replace(
        st,
        strategies=tuple(x for x in st.strategies if x.company_id != target),
        wars=tuple(x for x in st.wars if x.company_id != target),
        copies=tuple(x for x in st.copies if x.company_id != target),
    )
    if cleared != st:
        state = state.evolve(rival_strategy=cleared)
    return state


def level_for(skill: float) -> str:
    """The level whose generated skills sit nearest a pool's skill d (M14 decision)."""
    for level, below in LEVEL_SKILL:
        if skill < below:
            return level
    return TOP_LEVEL


def _pool_pay(function: str, balance: Balance, data: GameData) -> int:
    """A pool member's annual pay: the function role's mid-level market rate, as phase 6
    pays the pool (15.1)."""
    from tst.sim.hiring.formulas import market_mid_cents
    from tst.sim.hiring.phases import _mid_region

    role = data.role(balance.rivals.function_roles[function])
    return market_mid_cents(role.salary_band_mid_cents["mid"], _mid_region(balance, data))


def revenue_shares(state: GameState, products: list[Product]) -> list[float]:
    """Each acquired product's share of the target's staff: its share of the target's MRR
    (all of it for one product; equal shares with no revenue) (2026-11-05)."""
    from tst.sim.org.pitches import product_mrr

    if not products:
        return []
    mrr = [product_mrr(state, p.id) for p in products]
    total = sum(mrr)
    if total <= 0:
        return [1 / len(products)] * len(products)
    return [m / total for m in mrr]


def synergy(function: str, overlap: bool, ib: IntegrationBalance) -> float:
    """The share of a function's staff let go (2026-11-05): sellers and marketers 0.40 where
    the acquirer already sells in the category, 0.15 otherwise; builders 0.10."""
    if function == "builder":
        return ib.synergy_builders
    return ib.synergy_overlap if overlap else ib.synergy_new


def _let_go_others(
    state: GameState,
    acquirer: int,
    arrived: list[int],
    ib: IntegrationBalance,
    data: GameData,
) -> tuple[GameState, set[int], int]:
    """Key people in functions other than building, selling and marketing: integration.
    synergy_other of them are let go, the lowest paid first, with severance at their own pay."""
    others = []
    for pid in arrived:
        e = state.employment_of(pid)
        if e is None or e.company_id != acquirer:
            continue
        if data.role(e.role).product_function in FUNCTIONS:
            continue
        if state.person(pid).is_founder:
            continue
        others.append(e)
    count = round(len(others) * ib.synergy_other)
    gone = sorted(others, key=lambda e: (e.salary_cents, e.id))[:count]
    paid = 0
    for e in gone:
        state = with_employment(
            state, replace(e, status="ended", end_turn=state.turn, end_reason="fired")
        )
        months = exact(ib.severance_months)
        paid += round(Fraction(e.salary_cents, 12) * months)  # tunable-exempt: months a year
    return state, {e.person_id for e in gone}, paid


def staff_of(state: GameState, company_id: int) -> int:
    """A company's staff: key people plus its pools' headcount (28.5's integration limit)."""
    pools = sum(p.headcount for p in state.company_pools(company_id))
    return len(state.staff(company_id)) + round(pools)


def can_integrate(state: GameState, company_id: int, balance: Balance) -> bool:
    return staff_of(state, company_id) <= balance.integration.max_staff


def _modifier(
    state: GameState,
    company_id: int,
    product_id: int,
    mult: float,
    months: int,
    start: int | None = None,
) -> GameState:
    from tst.sim.state import with_modifier

    mod_id, ids = state.next_ids.take("modifier")
    return with_modifier(
        state.evolve(next_ids=ids),
        Modifier(
            id=mod_id,
            company_id=company_id,
            event_id=None,
            target=f"product:{product_id}",
            stat="churn",
            value_pct=(mult - 1) * 100,  # tunable-exempt: percent
            start_turn=state.turn if start is None else start,
            end_turn=(state.turn if start is None else start) + months,
        ),
    )


def _zero_pool(state: GameState, pool: WorkforcePool) -> GameState:
    pools = tuple(replace(p, headcount=0.0) if p is pool else p for p in state.pools)
    return state.evolve(pools=pools)


def move_person(
    state: GameState, employment: Employment, company_id: int, unit_id: int | None
) -> GameState:
    """End the employment at the target and continue it at the acquirer, same role, level
    and pay (28.5)."""
    state = with_employment(
        state, replace(employment, status="ended", end_turn=state.turn, end_reason="acquired")
    )
    # rivals' employments keep the rival id block (from 1,000,001; ADR-0013, migration 0013)
    if state.company(company_id).is_player:
        emp_id, ids = state.next_ids.take("employment")
    else:
        emp_id, ids = state.next_ids.take("rival_employment")
    return with_employment(
        state.evolve(next_ids=ids),
        Employment(
            id=emp_id,
            person_id=employment.person_id,
            company_id=company_id,
            role=employment.role,
            level=employment.level,
            salary_cents=employment.salary_cents,
            equity_bp=0,
            start_turn=state.turn,
            end_turn=None,
            status="active",
            unit_id=unit_id,
        ),
    )


# --- Every month --------------------------------------------------------------------------


def integration_month(
    state: GameState,
    rng: RngFactory,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    """Phase 7 after closings: brands' cash sweeps; acquired people's flight and culture
    clash; integrated products' brand blend and tech debt (28.2, 28.5)."""
    if not state.acquisitions:
        return state, (), ()
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    entries += _sweeps(state, balances, balance, data)
    entries += _fund_brands(state, apply_entries(balances, entries), balance, data)
    logs += _loss_warnings(state, balance)
    state, left = _flight(state, rng, balance)
    logs += left
    state = _clash(state, balance)
    state = _products(state, balance)
    return state, tuple(entries), tuple(logs)


def _sweeps(
    state: GameState, balances: LedgerBalances, balance: Balance, data: GameData
) -> list[LedgerEntry]:
    """A brand's cash above mna.sweep_months of its costs goes to its parent (28.5): the
    brand's equity and the parent's investment fall by the same amount. With a mandate it
    keeps the mandate's months; with minorities it pays a dividend instead (31.4)."""
    from tst.sim.group.subsidiaries import keep_months, payout_cap, stake_of
    from tst.sim.mna.deals import monthly_costs_cents

    out = []
    for company in state.companies:
        if company.parent_id is None or not company.alive:
            continue
        if not state.company(company.parent_id).alive:  # M71r-A (review 12 A40)
            continue
        closed = max(
            (a.closed_turn for a in state.acquisitions if a.target_id == company.id), default=0
        )
        if closed >= state.turn:  # from the month after closing
            continue
        costs = monthly_costs_cents(state, company.id, balance, data)
        cash = account_balance(balances, company.id, CASH)
        # M16 (31.4): a mandate sets how much it keeps; without one, M14's sweep_months
        months = keep_months(state, company.id, balance)
        keep = balance.mna.sweep_months if months is None else months
        sweep = cash - round(exact(keep) * costs)
        cap = payout_cap(state, company.id, balance)
        if cap is not None:  # "grow" reinvests: it pays up only a share of its profit (31.4)
            sweep = min(sweep, cap)
        if sweep <= 0:
            continue
        stake = stake_of(state, company.id)
        out += dividend_entries(state, company.id, company.parent_id, sweep, stake)
    return out


def dividend_entries(
    state: GameState, company_id: int, parent_id: int, amount: int, stake: Fraction
) -> list[LedgerEntry]:
    """Cash moved up from a company to its parent: a sweep when wholly owned; with minorities only
    as a dividend, pro rata (31.4)."""
    if stake < 1:
        return _dividend(state, company_id, parent_id, amount, stake)
    return [
        LedgerEntry.transfer(
            turn=state.turn,
            entity_id=company_id,
            memo=f"Cash swept to {state.company(parent_id).name}",
            debit=COMMON_EQUITY,
            credit=CASH,
            amount=amount,
        ),
        LedgerEntry.transfer(
            turn=state.turn,
            entity_id=parent_id,
            memo=f"Cash swept from {state.company(company_id).name}",
            debit=CASH,
            credit=INVESTMENT_SUBSIDIARIES,
            amount=amount,
        ),
    ]


def _dividend(
    state: GameState, company_id: int, parent_id: int, amount: int, stake: Fraction
) -> list[LedgerEntry]:
    """A dividend paid to every holder pro rata (31.4): the subsidiary's equity and cash fall
    by the whole; the parent's share comes in against its investment (its stake of the
    equity change, tst.sim.group.ownership.carrying_cents)."""
    mine = round(stake * amount)
    name, parent = state.company(company_id).name, state.company(parent_id).name
    return [
        LedgerEntry.transfer(
            turn=state.turn,
            entity_id=company_id,
            memo=f"Dividend to shareholders ({parent} {float(stake):.0%})",
            debit=COMMON_EQUITY,
            credit=CASH,
            amount=amount,
        ),
        LedgerEntry.transfer(
            turn=state.turn,
            entity_id=parent_id,
            memo=f"Dividend from {name}",
            debit=CASH,
            credit=INVESTMENT_SUBSIDIARIES,
            amount=mine,
        ),
    ]


def _fund_brands(
    state: GameState, balances: LedgerBalances, balance: Balance, data: GameData
) -> list[LedgerEntry]:
    """A brand short of cash is funded by its parent, up to mna.funding_months of its costs
    and what the parent has (Reece's playtest 3): the parent's investment and the brand's
    equity rise by the same amount, the mirror of a sweep."""
    from tst.sim.group.subsidiaries import stake_of
    from tst.sim.mna.deals import monthly_costs_cents

    out: list[LedgerEntry] = []
    paid: dict[int, int] = {}
    for company in state.companies:
        if company.parent_id is None or not company.alive:
            continue
        if not state.company(company.parent_id).alive:  # M71r-A (review 12 A40)
            continue
        if stake_of(state, company.id) < 1:  # with minorities, no funding from the parent (31.4)
            continue
        shortfall = -account_balance(balances, company.id, CASH)
        if shortfall <= 0:
            continue
        costs = monthly_costs_cents(state, company.id, balance, data)
        cap = max(round(exact(balance.mna.funding_months) * costs), 0)
        parent = company.parent_id
        available = account_balance(balances, parent, CASH) - paid.get(parent, 0)
        amount = min(shortfall, cap, max(available, 0))
        if amount <= 0:
            continue
        paid[parent] = paid.get(parent, 0) + amount
        out.append(
            LedgerEntry.transfer(
                turn=state.turn,
                entity_id=parent,
                memo=f"Funding for {company.name}",
                debit=INVESTMENT_SUBSIDIARIES,
                credit=CASH,
                amount=amount,
            )
        )
        out.append(
            LedgerEntry.transfer(
                turn=state.turn,
                entity_id=company.id,
                memo=f"Funding from {state.company(parent).name}",
                debit=CASH,
                credit=COMMON_EQUITY,
                amount=amount,
            )
        )
    return out


def _loss_warnings(state: GameState, balance: Balance) -> list[LogItem]:
    """A player's brand whose operating result (rivals' op_history, recorded in phase 11)
    has been negative for mna.loss_warning_months months running since closing raises one
    warning per losing streak (Reece's playtest 3)."""
    months = balance.mna.loss_warning_months
    logs: list[LogItem] = []
    for company in state.companies:
        parent = company.parent_id
        if parent is None or not company.alive or not state.company(parent).is_player:
            continue
        closed = max(
            (a.closed_turn for a in state.acquisitions if a.target_id == company.id), default=0
        )
        since = state.turn - closed - 1  # whole months recorded after the closing month
        history = company.op_history[-since:] if since > 0 else ()
        streak = 0
        for result in reversed(history):
            if result >= 0:
                break
            streak += 1
        if streak != months:
            continue
        logs.append(
            inbox_item(
                state.turn,
                parent,
                "deal_update",
                link_kind="rival",
                link_id=company.id,
                title=f"{company.name} has lost money for {months} months",
                detail=(
                    f"{company.name} made an operating loss each of the last {months} months. "
                    "You cover its cash shortfall each month while you can. To change its "
                    "course, set its directive (Finance, Deals): Harvest runs it for cash."
                ),
            )
        )
    return logs


def _flight(state: GameState, rng: RngFactory, balance: Balance) -> tuple[GameState, list[LogItem]]:
    logs: list[LogItem] = []
    for person in state.acquired_people:
        if state.turn >= person.until_turn:
            state = without_acquired_person(state, person.person_id)
            continue
        employment = state.employment_of(person.person_id)
        acquisition = next(a for a in state.acquisitions if a.deal_id == person.deal_id)
        if acquisition.closed_turn >= state.turn:  # from the month after closing
            continue
        if employment is None or not employment.counts_as_staff:
            state = without_acquired_person(state, person.person_id)
            continue
        chance = mf.flight_chance(acquisition.distance, balance.integration, brand=person.brand)
        u = float(rng.stream(state.turn, "integration", person.person_id).random())
        if u >= min(1.0, chance * person.flight_mult):
            continue
        state = with_employment(
            state, replace(employment, status="ended", end_turn=state.turn, end_reason="resigned")
        )
        state = without_acquired_person(state, person.person_id)
        state = with_acquisition(state, replace(acquisition, departed=acquisition.departed + 1))
        if state.company(acquisition.acquirer_id).is_player:
            p = state.person(person.person_id)
            logs.append(
                inbox_item(
                    state.turn,
                    acquisition.acquirer_id,
                    "deal_update",
                    link_kind="person",
                    link_id=p.id,
                    title=f"{p.first_name} {p.last_name} left after the acquisition",
                    detail=(
                        f"Culture clash after buying "
                        f"{state.company(acquisition.target_id).name}: "
                        f"{acquisition.departed + 1} of {acquisition.key_people} acquired key "
                        "people have left."
                    ),
                )
            )
    return state, logs


def _clash(state: GameState, balance: Balance) -> GameState:
    """Integrated people's morale moves toward the acquirer's average (28.5)."""
    for person in state.acquired_people:
        if person.brand:
            continue
        acquisition = next(a for a in state.acquisitions if a.deal_id == person.deal_id)
        if acquisition.closed_turn >= state.turn:
            continue
        company = acquisition.acquirer_id
        others = [
            state.person_state(e.person_id).morale
            for e in state.staff(company)
            if e.person_id not in {p.person_id for p in state.acquired_people}
        ]
        known = [m for m in others if m is not None]
        ps = state.person_state(person.person_id)
        if not known or ps.morale is None:
            continue
        target = sum(known) / len(known)
        morale = mf.clash_step(ps.morale, target, acquisition.distance, balance.integration)
        state = with_person_state(state, replace(ps, morale=clamp_morale(morale)))
    return state


def _products(state: GameState, balance: Balance) -> GameState:
    """Acquired products: integrated ones' brand toward the acquirer's average; tech debt's
    quality loss spread over its months in either mode, on the products' owner (28.2, 28.5;
    M15r finding 7: a kept brand's products too)."""
    ib, pb = balance.integration, balance.mna.problems
    for acquisition in state.acquisitions:
        if not acquisition.product_ids:
            continue
        months = state.turn - acquisition.closed_turn
        if months <= 0:
            continue
        integrated = acquisition.mode == "integrate"
        owner = acquisition.acquirer_id if integrated else acquisition.target_id
        debt = "tech_debt" in acquisition.problems and months <= pb.tech_debt_months
        if not integrated and not debt:
            continue
        own = [
            p.brand
            for p in state.company_products(acquisition.acquirer_id)
            if integrated and p.status in SELLING and p.id not in acquisition.product_ids
        ]
        for pid in acquisition.product_ids:
            product = state.product(pid)
            if product is None or product.company_id != owner:
                continue
            brand = product.brand
            if own:
                brand += ib.brand_blend * (sum(own) / len(own) - brand)
            quality = product.quality
            if debt:
                # money-exact: ratio: quality points of tech debt, not money
                quality -= pb.tech_debt_quality / pb.tech_debt_months
            state = with_product(
                state,
                replace(product, brand=pf.clamp_score(brand), quality=pf.clamp_score(quality)),
            )
    return state


def subsidiaries_text(state: GameState, parent_id: int) -> str:
    names = [c.name for c in state.companies if c.parent_id == parent_id and c.alive]
    return ", ".join(names) or "none"
