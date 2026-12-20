"""Incumbents become rival companies (docs/formulas.md 15.1): personality, workforce pools
sized from revenue, 8 key people, a marketing budget and opening cash.

Used at new game and when an older save is upgraded (migration 0013_rivals). Key people use
stream `people_gen` keyed `(company_id, 0)`: two-part keys never meet a search's one-part key.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import numpy as np
from simcore.kernel.money import exact, times

from tst.sim.calendar import START_2008, TURN_ZERO, start_turn_of, turn_to_ym
from tst.sim.data_models import FUNCTIONS, LEVELS, Balance, GameData, IncumbentCompany
from tst.sim.hiring.formulas import benefits_cents, market_mid_cents, monthly_salary_cents
from tst.sim.hiring.models import INCUMBENT_PEOPLE_BLOCK, INCUMBENT_PEOPLE_IDS_FROM, PersonState
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry
from tst.sim.people.generator import generate_pool, people_gen_stream
from tst.sim.people.models import Employment
from tst.sim.people.reveal import new_reveal_state
from tst.sim.products.formulas import hosting_cents, sale_rate
from tst.sim.products.models import SELLING
from tst.sim.products.setup import (
    addressable_at,
    incumbent_product,
    launch_turn,
    regional_addressable_at,
)
from tst.sim.rivals import formulas as f
from tst.sim.rivals.models import INCUMBENT_KEY, Function, WorkforcePool, stream_key
from tst.sim.rng import RngFactory
from tst.sim.state import (
    CompanyState,
    GameState,
    with_company,
    with_employment,
    with_person,
    with_person_state,
    with_pool,
    with_product,
    with_reveal,
)

KEY_PEOPLE_STREAM_PART = 0  # tunable-exempt: second key part for incumbent key people
HALF = 0.5  # tunable-exempt: midpoint of each key person's slot in the level spread


def monthly_revenue_cents(
    state: GameState, company_id: int, data: GameData | None = None
) -> Fraction:
    """Customers x price over every selling product of the company, this month; with `data`,
    a unit-sale market's customers buy at its steady-state rate (M12b, 26.1). Exact (M36r)."""
    total = Fraction()
    for product in state.company_products(company_id):
        if product.status not in SELLING:
            continue
        category = data.category(product.category) if data is not None else None
        for seg in state.segments_of(product.id):
            rate = sale_rate(category, seg.segment) if category else 1.0
            total += exact(seg.customers) * (seg.price_cents or 0) * exact(rate)
        for rseg in state.regional_segments_of(product.id):  # other regions (M9, 19.5)
            rate = sale_rate(category, rseg.segment) if category else 1.0
            total += exact(rseg.customers) * (rseg.price_cents or 0) * exact(rate)
    return total


def main_category(state: GameState, company_id: int) -> str | None:
    """The category of the company's biggest product by revenue (its function mix)."""
    best: tuple[float, str] | None = None
    for product in state.company_products(company_id):
        # money-exact: estimate
        revenue = sum(s.customers * (s.price_cents or 0) for s in state.segments_of(product.id))
        revenue += sum(
            # money-exact: estimate
            r.customers * (r.price_cents or 0)
            for r in state.regional_segments_of(product.id)
        )
        if best is None or revenue > best[0]:
            best = (revenue, product.category)
    return None if best is None else best[1]


def function_mix(state: GameState, company_id: int, balance: Balance) -> dict[str, float]:
    category = main_category(state, company_id)
    mix = balance.rivals.function_mix.get(category or "")
    return dict(mix) if mix else {fn: 1 / len(FUNCTIONS) for fn in FUNCTIONS}


def market_salary_cents(role: str, level: str, balance: Balance, data: GameData) -> int:
    region = data.region(balance.founder.default_region)
    return market_mid_cents(
        data.role(role).salary_band_mid_cents[level], region.salary_multiplier_bp
    )


def loaded_cost_cents(function: str, balance: Balance, data: GameData) -> int:
    """Monthly cost of one pool member: mid-level salary, benefits, office, tools (15.1)."""
    salary = monthly_salary_cents(
        market_salary_cents(balance.rivals.function_roles[function], "mid", balance, data)
    )
    return (
        salary
        + benefits_cents(salary, balance.payroll)
        + balance.payroll.office_cost_per_head_cents
        + balance.costs.tools_per_head_cents
    )


def key_people_split(count: int, mix: dict[str, float]) -> list[str]:
    """`count` functions by largest remainder of the mix, in FUNCTIONS order."""
    exact = {fn: count * mix[fn] for fn in FUNCTIONS}
    whole = {fn: int(exact[fn]) for fn in FUNCTIONS}
    left = count - sum(whole.values())
    for fn in sorted(FUNCTIONS, key=lambda fn: -(exact[fn] - whole[fn]))[:left]:
        whole[fn] += 1
    return [fn for fn in FUNCTIONS for _ in range(whole[fn])]


def _level_for(index: int, count: int, balance: Balance) -> str:
    """Deterministic level spread over key_people_levels (senior first)."""
    levels = [lv for lv in LEVELS if lv in balance.rivals.key_people_levels]
    total = sum(balance.rivals.key_people_levels[lv] for lv in levels)
    point = (index + HALF) / count * total
    acc = 0.0
    for lv in levels:
        acc += balance.rivals.key_people_levels[lv]
        if point < acc:
            return lv
    return levels[-1]


def hire_key_people(
    state: GameState,
    company: CompanyState,
    functions: list[str],
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    *,
    stream_part: int,
    salary_mult: float = 1.0,
    levels: list[str] | None = None,
    gen: np.random.Generator | None = None,
    first_id: int | None = None,
) -> GameState:
    """Generated individuals employed by the rival, strangers to the player (15.1, 15.5).
    `gen` replaces stream people_gen keyed (rival key, stream_part) (entrants, 18.7).
    `first_id`: person and employment ids from this block instead of the rival counters (a
    new game's incumbents, ADR-0013 amendment)."""
    if gen is None:
        key = stream_key(company.id, company.rival_key)
        gen = people_gen_stream(rng, state.turn, *key, stream_part)
    for index, function in enumerate(functions):
        role = data.role(balance.rivals.function_roles[function])
        level = levels[index] if levels else _level_for(index, len(functions), balance)
        if first_id is None:
            person_id, ids = state.next_ids.take("rival_person")
            emp_id, ids = ids.take("rival_employment")
        else:
            person_id = emp_id = first_id + index
            ids = state.next_ids
        (person,) = generate_pool(
            gen, data, balance, state.turn, role, [level], first_person_id=person_id
        )
        person = replace(person, salary_expectation_cents=None)
        salary = times(market_salary_cents(role.key, level, balance, data), salary_mult)
        state = (with_person(state, person)).evolve(next_ids=ids)
        state = with_employment(
            state,
            Employment(
                id=emp_id,
                person_id=person.id,
                company_id=company.id,
                role=role.key,
                level=level,
                salary_cents=salary,
                equity_bp=0,
                start_turn=state.turn,
                end_turn=None,
                status="active",
            ),
        )
        state = with_person_state(
            state, PersonState(person_id=person.id, morale=balance.rivals.pool_morale)
        )
        state = with_reveal(
            state,
            new_reveal_state(
                observer_company_id=state.player.id,
                person=person,
                turn=state.turn,
                rng=rng,
                data=data,
                balance=balance,
            ),
        )
    return state


def opening_cash_cents(state: GameState, company_id: int, data: GameData) -> int:
    """An incumbent's starting cash: the table's months of its revenue (15.1)."""
    company = state.company(company_id)
    spec = next((i for i in data.incumbents if i.name == company.name), None)
    if spec is None or company.is_player or company.is_startup:
        return 0
    return round(monthly_revenue_cents(state, company_id, data) * exact(spec.cash_months))


def key_people_monthly_cents(state: GameState, company_id: int, balance: Balance) -> int:
    total = 0
    for e in state.staff(company_id):
        salary = monthly_salary_cents(e.salary_cents)
        total += (
            salary
            + benefits_cents(salary, balance.payroll)
            + balance.payroll.office_cost_per_head_cents
            + balance.costs.tools_per_head_cents
        )
    return total


def sized_pools(
    revenue: float,
    hosting: float,
    marketing: float,
    key_cents: int,
    margin_bp: int,
    mix: dict[str, float],
    balance: Balance,
    data: GameData,
) -> dict[str, float]:
    """Each function's headcount a month's revenue pays for at the company's target margin,
    after hosting, marketing and its key people (15.1)."""
    budget = f.pool_budget_cents(revenue, margin_bp, hosting, marketing)
    budget = max(0.0, budget - key_cents)
    # money-exact: ratio (the headcount a budget pays for)
    return {fn: budget * mix[fn] / loaded_cost_cents(fn, balance, data) for fn in FUNCTIONS}


def sized_from_all_regions(categories: list[str], balance: Balance) -> bool:
    """M72: every product in a category whose costs are 15.1's sizing, so staff are sized from
    every region's sales (rivals.follow_revenue_categories; the rest keep the home region's)."""
    sized = balance.rivals.follow_revenue_categories
    return bool(categories) and all(c in sized for c in categories)


def early_ratio(turn: int, spec: IncumbentCompany) -> float | None:
    """M72: the company's size in a start year's January over January 2010's, if listed."""
    year, month = turn_to_ym(turn)
    return spec.early_size.get(year) if month == 1 else None


def january_2010_size(
    state: GameState,
    company_id: int,
    spec: IncumbentCompany,
    key_cents: int,
    balance: Balance,
    data: GameData,
) -> tuple[dict[str, float], int]:
    """M72: the pools and opening cash the company's lines would size in January 2010, as a
    2010 game's setup_incumbent sizes them (nothing is added to the state)."""
    home = data.city(state.player.hq_city or balance.geo.default_hq_city).region
    regional = bool(data.region_markets)
    ai = data.compute_index.of(TURN_ZERO[0])
    rv = balance.rivals
    every_region = sized_from_all_regions([p.category for p in spec.products], balance)
    revenue = hosting = marketing = every = 0.0
    lines: dict[str, float] = {}
    for spec_product in spec.products:
        cat = data.category(spec_product.category)
        demand = {
            (cat.key, m.segment): addressable_at(data, cat.key, m.segment, 0) for m in cat.markets
        }
        abroad_demand = {
            (cat.key, m.segment, region): regional_addressable_at(
                data, cat.key, m.segment, region, home, 0
            )
            for m in cat.markets
            for region in (data.region_keys if regional else ())
            if region != home
        }
        built = incumbent_product(
            data, spec_product, company_id, 0, 0, home, regional, demand, abroad_demand
        )
        line = 0.0
        sold = [(s.segment, s.customers, s.price_cents, True) for s in built.segments]
        sold += [(s.segment, s.customers, s.price_cents, False) for s in built.abroad]
        for segment, customers, price, at_home in sold:
            rate = sale_rate(cat, segment)
            # money-exact: estimate (a size that sizes headcount; never posted)
            sales = customers * (price or 0) * rate
            every += sales  # opening cash: every region's revenue (opening_cash_cents)
            if at_home:  # marketing: the home region's sales, as setup_incumbent's
                marketing += sales * float(rv.start_marketing_share)
            if at_home or every_region:
                line += sales
                hosting += customers * hosting_cents(cat, segment, ai) * rate
        revenue += line
        lines[cat.key] = lines.get(cat.key, 0.0) + line
    main = max(sorted(lines), key=lambda k: lines[k]) if lines else ""
    mix = balance.rivals.function_mix.get(main)
    mix_of = dict(mix) if mix else {fn: 1 / len(FUNCTIONS) for fn in FUNCTIONS}
    pools = sized_pools(
        revenue, hosting, marketing, key_cents, spec.target_margin_bp, mix_of, balance, data
    )
    return pools, round(exact(every) * exact(spec.cash_months))


def setup_incumbents(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LedgerEntry, ...]]:
    """Every incumbent without a personality becomes a rival (15.1)."""
    specs = {inc.name: inc for inc in data.incumbents}
    entries: list[LedgerEntry] = []
    for company in state.companies:
        spec = specs.get(company.name)
        if company.is_player or company.is_startup or company.personality or spec is None:
            continue
        state, entry = setup_incumbent(state, company, spec, rng, balance, data)
        if entry is not None:
            entries.append(entry)
    return state, tuple(entries)


def setup_incumbent(
    state: GameState,
    company: CompanyState,
    spec: IncumbentCompany,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, LedgerEntry | None]:
    """One incumbent becomes a rival (15.1): at a new game, or in its founding month (M72)."""
    rv = balance.rivals
    company = replace(
        company,
        personality=spec.personality,
        builder_skill=spec.builder_skill,
        target_margin_bp=spec.target_margin_bp,
    )
    state = with_company(state, company)
    revenue = 0.0
    for product in state.company_products(company.id):
        cat = data.category(product.category)
        product_revenue = sum(
            (
                exact(s.customers) * (s.price_cents or 0) * exact(sale_rate(cat, s.segment))
                for s in state.segments_of(product.id)
            ),
            Fraction(),
        )
        revenue += float(product_revenue)
        budget = round(product_revenue * exact(rv.start_marketing_share))
        state = with_product(state, replace(product, marketing_budget_cents=budget))
    # M72: a company whose costs are 15.1's sizing (rivals.follow_revenue_categories) is sized
    # from every region's sales (SAP's line sells mostly abroad), as it follows them from 2010;
    # the marketing budgets above stay the home region's
    every_region = sized_from_all_regions([p.category for p in spec.products], balance)
    if every_region:
        revenue = float(monthly_revenue_cents(state, company.id, data))
    hosting = 0.0
    for product in state.company_products(company.id):
        category = data.category(product.category)
        ai = data.compute_index.of(turn_to_ym(state.turn)[0])  # game start: history
        sold = [(s.segment, s.customers) for s in state.segments_of(product.id)]
        if every_region:
            sold += [(s.segment, s.customers) for s in state.regional_segments_of(product.id)]
        for segment, customers in sold:  # a unit's cost of goods (M12b)
            rate = sale_rate(category, segment)
            # money-exact: estimate
            hosting += customers * hosting_cents(category, segment, ai) * rate
    marketing = sum(p.marketing_budget_cents for p in state.company_products(company.id))
    mix = function_mix(state, company.id, balance)
    count = spec.key_people if spec.key_people is not None else rv.key_people  # M12b
    functions = key_people_split(count, mix)
    block = None
    if company.rival_key[:1] == (INCUMBENT_KEY,):  # a new game: ids by data position
        block = INCUMBENT_PEOPLE_IDS_FROM + company.rival_key[1] * INCUMBENT_PEOPLE_BLOCK
    state = hire_key_people(
        state,
        company,
        functions,
        rng,
        balance,
        data,
        stream_part=KEY_PEOPLE_STREAM_PART,
        first_id=block,
    )
    key_cents = key_people_monthly_cents(state, company.id, balance)
    margin = spec.target_margin_bp
    heads = sized_pools(revenue, hosting, marketing, key_cents, margin, mix, balance, data)
    ratio = early_ratio(state.turn, spec)
    reference_cash = 0
    if ratio is not None:  # M72 (ruling 7): at least the start year's share of January 2010's
        reference, cash_2010 = january_2010_size(state, company.id, spec, key_cents, balance, data)
        heads = {fn: max(heads[fn], ratio * reference[fn]) for fn in FUNCTIONS}
        reference_cash = round(cash_2010 * exact(ratio))
    for function in FUNCTIONS:
        skill = spec.builder_skill if function == "builder" else rv.pool_skill_other
        fn: Function = function  # type: ignore[assignment]
        state = with_pool(
            state, WorkforcePool(company.id, fn, heads[function], float(skill), rv.pool_morale)
        )
    cash = opening_cash_cents(state, company.id, data)
    if not cash and not state.company_products(company.id) and spec.products:
        # M50: every product launches after a 2008 start: runway for its key people
        # (M50b: at least to its first launch and rv.prelaunch_after_months beyond, as a
        # 2000 world's waits are longer; a 2008 world's are all within 36 months)
        first = min(launch_turn(p) or state.turn for p in spec.products)
        months = max(rv.prelaunch_cash_months, first - state.turn + rv.prelaunch_after_months)
        cash = round(key_people_monthly_cents(state, company.id, balance) * exact(months))
    if state.turn < start_turn_of(START_2008) and spec.products:
        # M50b (60.6): a 2000 world's incumbents were far smaller than in 2010, and many
        # ran on venture money: at least the runway prelaunch_cash_months gives
        floor = round(
            key_people_monthly_cents(state, company.id, balance) * exact(rv.prelaunch_cash_months)
        )
        cash = max(cash, floor)
    cash = max(cash, reference_cash)
    if not cash:
        return state, None
    return state, LedgerEntry.transfer(
        turn=state.turn,
        entity_id=company.id,
        memo="Opening cash",
        debit=CASH,
        credit=COMMON_EQUITY,
        amount=cash,
    )
