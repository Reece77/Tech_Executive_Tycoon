"""Rival startups (docs/formulas.md 15.4): founded in phase 9, built and launched like the
player's products by their own individuals, funded or cut back when cash runs low, and gone
when bankrupt (14.7).

Randomness: founding uses stream `rival_spawn`, key `(text_key(category key),)` (M67r-A: was the
category's position), one generator per category per month, draws in this order: the founding roll;
then, if founded, the name, the personality, the team size, the cash, the number of segments and the
segments. The team is generated with stream `people_gen`, key `(company_id, 1)`. Funding answers
draw from the startup's monthly `rivals` generator (decisions.py), after its action noise.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from simcore.kernel.money import times

from tst.sim.calendar import ym_to_turn
from tst.sim.data_models import FUNCTIONS, Balance, CategoryDef, EntrantDef, GameData
from tst.sim.finance.fundraising import climate
from tst.sim.geo import formulas as gf
from tst.sim.geo.cities import home_region
from tst.sim.geo.models import ProductRegion, RegionalSegment
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry
from tst.sim.log import LogItem
from tst.sim.mna.style import style  # M14 (28.5): a kept brand's directive
from tst.sim.modes.models import world_start_turn
from tst.sim.products import formulas as pf
from tst.sim.products.models import Product, ProductSegment
from tst.sim.research.eras import annual_growth
from tst.sim.research.history_eras import category_open
from tst.sim.rivals.models import ENTRANT_KEY, STARTUP_KEY, RivalMove, stream_key
from tst.sim.rivals.setup import hire_key_people, key_people_split
from tst.sim.rng import RngFactory, text_key
from tst.sim.state import (
    CompanyState,
    GameState,
    with_company,
    with_product,
    with_product_region,
    with_product_segment,
    with_regional_segment,
    with_rival_move,
)

STARTUP_STAGE = 1  # tunable-exempt: a founded startup is a garage startup (spec section 3)
TEAM_STREAM_PART = 1  # tunable-exempt: second key part of a startup team's people_gen stream
FOUNDER_LEVEL = "exec"  # tunable-exempt: the startup's founder is its top person
TEAM_LEVEL = "mid"  # tunable-exempt: a startup's first employees (15.4 does not say)
ENTRANT_LEVEL = "senior"  # tunable-exempt: every entrant's people (18.7)
ENTRANT_REGION = "north_america"  # tunable-exempt: entrants start in North America (19.6)
# added to a used-up name list's names, in this order (M45; startups too from M73)
NAME_SUFFIXES = ("Labs", "Systems", "Works", "Group", "Dynamics", "Industries", "Technologies")


def free_names(pool: tuple[str, ...], taken: set[str]) -> list[str]:
    """Startup names not in use; once the pool is used up (it has a few dozen), the pool's names
    with a suffix, the first suffix that frees any."""
    free = [n for n in pool if n not in taken]
    for suffix in NAME_SUFFIXES:
        if free:
            break
        free = [f"{n} {suffix}" for n in pool if f"{n} {suffix}" not in taken]
    return free


def alive_startups(state: GameState, data: GameData | None = None) -> list[CompanyState]:
    """Startups in business; with `data`, without the scheduled entrants (18.7)."""
    return [
        c
        for c in state.companies
        if c.is_startup and c.failed_turn is None and not (data and is_entrant(c, data))
    ]


def _record(
    state: GameState, company: CompanyState, action: str, detail: str, product_id: int | None = None
) -> tuple[GameState, RivalMove]:
    move_id, ids = state.next_ids.take("rival_move")
    move = RivalMove(
        id=move_id,
        company_id=company.id,
        turn=state.turn,
        action=action,
        product_id=product_id,
        detail=f"{company.name} {detail}",
    )
    return with_rival_move(state.evolve(next_ids=ids), move), move


def record_move(
    state: GameState, company: CompanyState, action: str, detail: str
) -> tuple[GameState, RivalMove]:
    """A market-news move for another module (M50b: an exit)."""
    return _record(state, company, action, detail)


def found_startups(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[RivalMove, ...]]:
    """Phase 9: each category may found a startup (15.4), by categories.yaml order; from
    strategy.from_turn by 67.7's climate (empty categories first, weighted chances)."""
    sb = balance.rivals.startup
    entries: list[LedgerEntry] = []
    moves: list[RivalMove] = []
    mood = climate(state, data)
    from tst.sim.rivals.strategy import founding  # M62 (67.7)

    climates = founding.climates(state, balance, data)
    keys = [c.key for c in data.categories]
    extra = balance.strategy.founding.empty_extra if climates else 0
    for index in founding.order(list(range(len(keys))), keys, climates):
        category = data.categories[index]
        weather = climates.get(category.key)
        cap = sb.max_alive + (extra if weather is not None and weather.empty else 0)
        alive = len(alive_startups(state, data))
        if alive >= cap:  # entrants do not count (18.7)
            if not climates:
                break
            continue
        if category.capacity_market:  # M12a (22.3): selling capacity needs data centres
            continue
        if category.sells_units or category.assembly_market:  # M12b (26): scheduled only
            continue
        if category.medical:  # M41 (50.1): medical rivals are scheduled only
            continue
        if category.space:  # M40 (56): space rivals are scheduled only
            continue
        if category.telecom:  # M53 (62.4): operators and vendors are scheduled only
            continue
        if category.finance:  # M54 (64.5): banks, networks and insurers are scheduled only
            continue
        if category.media:  # M55 (65.7): media rivals are scheduled only
            continue
        if not category_open(state, data, category.key):  # M50b (60.5): its era is ahead
            continue
        # M67r-A (F42): keyed by the category's key, never its categories.yaml position
        gen = rng.stream(state.turn, "rival_spawn", text_key(category.key))
        growth = annual_growth(state, data, category.key)  # with era boosts (M11, 21.4)
        chance = sb.found_rate * mood * (1 + growth)
        if weather is not None:
            chance *= weather.mult
        if float(gen.random()) >= chance:
            continue
        taken = {c.name for c in state.companies}
        names = free_names(data.startup_names, taken)  # M73: suffixes once the list is used up
        if not names:
            continue
        name = names[int(gen.integers(0, len(names)))]
        personality = sb.personalities[int(gen.integers(0, len(sb.personalities)))]
        team = int(gen.integers(int(sb.team.lo), int(sb.team.hi), endpoint=True))
        cash = round(float(gen.uniform(sb.cash_cents.lo, sb.cash_cents.hi)))
        segments_all = list(category.segment_keys)
        count = min(len(segments_all), 1 + int(gen.integers(0, 2)))
        picks = sorted(
            (int(i) for i in gen.choice(len(segments_all), size=count, replace=False)),
        )
        state, company, entry = found_company(
            state,
            name,
            personality,
            category,
            [segments_all[i] for i in picks],
            cash,
            ["builder", *key_people_split(team, _mix(category.key, balance))],
            [FOUNDER_LEVEL, *([TEAM_LEVEL] * team)],
            rng,
            balance,
            data,
            rival_key=startup_key(state, index),
        )
        product_id = state.company_products(company.id)[0].id
        state = founding.founded_as(state, company.id, weather)
        entries.append(entry)
        region = founding_region(state, rng, company, category, balance, data)
        state = sell_first_in(state, company, product_id, region, balance, data)
        where = f" in {data.region(region).label}" if region != _home(state, balance, data) else ""
        state, move = _record(
            state, company, "founded", f"was founded in {category.label}{where}", product_id
        )
        moves.append(move)
    return state, tuple(entries), tuple(moves)


def startup_key(state: GameState, category_index: int) -> tuple[int, ...]:
    """(STARTUP_KEY, category index, n): the nth startup founded in the category, counting
    every one ever founded (failed ones stay in the state) (ADR-0013 amendment, M12a)."""
    n = sum(1 for c in state.companies if c.rival_key[:2] == (STARTUP_KEY, category_index))
    return (STARTUP_KEY, category_index, n)


def _home(state: GameState, balance: Balance, data: GameData) -> str | None:
    return home_region(state, balance, data) if data.cities and data.region_markets else None


def founding_region(
    state: GameState,
    rng: RngFactory,
    company: CompanyState,
    category: CategoryDef,
    balance: Balance,
    data: GameData,
) -> str:
    """A startup's region, drawn by its category's addressable demand in each region (19.6):
    one uniform from stream `rival_region`, key the startup's rival key (ADR-0013 amendment,
    M12a; its company id before), in regions.yaml order."""
    home = _home(state, balance, data)
    if home is None:
        return ""
    weights: list[float] = []
    for region in data.region_keys:
        total = 0.0
        for seg in category.segment_keys:
            if region == home:
                market = state.market(category.key, seg)
                total += market.addressable if market is not None else 0.0
            else:
                rmarket = state.regional_market(category.key, seg, region)
                total += rmarket.addressable if rmarket is not None else 0.0
        weights.append(total)
    key = stream_key(company.id, company.rival_key)
    u = float(rng.stream(state.turn, "rival_region", *key).random()) * sum(weights)
    acc = 0.0
    for region, w in zip(data.region_keys, weights, strict=True):
        acc += w
        if u < acc:
            return region
    return data.region_keys[-1]


def sell_first_in(
    state: GameState,
    company: CompanyState,
    product_id: int,
    region: str,
    balance: Balance,
    data: GameData,
) -> GameState:
    """A new rival's product sells first in `region` (19.6): its home segments move there,
    at that region's prices."""
    home = _home(state, balance, data)
    if home is None or region in ("", home):
        return state
    product = state.product(product_id)
    assert product is not None
    factor = balance.rivals.price_factor[style(state, company)]
    category = data.category(product.category)
    for seg in state.segments_of(product_id):
        reference = category.market(seg.segment).reference_price_cents
        price = gf.regional_price_cents(reference, region, home, data, factor)  # M10r
        state = with_regional_segment(
            state, RegionalSegment(product_id, region, seg.segment, price, added_turn=state.turn)
        )
    state = state.evolve(
        product_segments=tuple(s for s in state.product_segments if s.product_id != product_id),
    )
    return with_product_region(state, ProductRegion(product_id, region, state.turn, state.turn))


def launch_ready(
    state: GameState, balance: Balance, data: GameData
) -> tuple[GameState, tuple[RivalMove, ...]]:
    """Phase 9: a startup launches its product as soon as it is allowed (11.2)."""
    from tst.sim.actions.products import launch_problems

    moves: list[RivalMove] = []
    for company in alive_startups(state):
        for product in state.company_products(company.id):
            if product.status != "in_development":
                continue
            # rivals' manufacturing is abstract (26.1): no contract or plant is needed (M15a)
            if launch_problems(state, product, balance, data, needs_source=False):
                continue
            state = with_product(state, replace(product, status="live", launched_turn=state.turn))
            category = data.category(product.category)
            state, move = _record(
                state, company, "launched", f"launched in {category.label}", product.id
            )
            moves.append(move)
    return state, tuple(moves)


def startup_funding(
    state: GameState,
    company: CompanyState,
    draw: float,
    months: float,
    monthly_cost: int,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[LedgerEntry, ...], RivalMove | None, bool]:
    """15.4: with cash for fewer than 6 months, a startup tries once a quarter to raise 18
    months of costs (chance 0.6 x climate). Returns (state, entries, move, failed): a failed
    attempt means it cuts costs instead. M73 (60.3 target 2): in a funding slump (the climate
    below `slump_climate`) the chance is also x `slump_chance`."""
    sb = balance.rivals.startup
    quarter = 3  # tunable-exempt: "once a quarter"
    if months >= sb.low_cash_months:
        return state, (), None, False
    if company.last_raise_turn is not None and state.turn - company.last_raise_turn < quarter:
        return state, (), None, False
    company = replace(company, last_raise_turn=state.turn)
    state = with_company(state, company)
    mood = climate(state, data)
    slump = sb.slump_chance if mood < sb.slump_climate else 1.0  # M73: investors' follow-ons stop
    if draw >= sb.raise_chance * mood * slump:
        return state, (), None, True
    amount = times(monthly_cost, sb.raise_months)
    entry = LedgerEntry.transfer(
        turn=state.turn,
        entity_id=company.id,
        memo="Funding round",
        debit=CASH,
        credit=COMMON_EQUITY,
        amount=amount,
    )
    state, move = _record(state, company, "funded", f"raised ${amount // 100:,}")
    return state, (entry,), move, False


def record_failures(
    state: GameState, logs: tuple[LogItem, ...]
) -> tuple[GameState, tuple[RivalMove, ...]]:
    """Each rival_failed note in phase 7 becomes a market-news move."""
    moves: list[RivalMove] = []
    for item in logs:
        if item.template != "rival_failed":
            continue
        company = state.company(item.company_id or 0)
        why = (  # M15a: a startup small for rivals.startup.small_months closes with cash left
            "closed after too long as a tiny team: shut down or acqui-hired"
            if company.small_since_turn is not None and company.insolvent_months == 0
            else "ran out of money and closed"
        )
        state, move = _record(state, company, "failed", why)
        moves.append(move)
    return state, tuple(moves)


def _mix(category: str, balance: Balance) -> dict[str, float]:
    """The new company's function mix: its only product's category (15.1)."""
    mix = balance.rivals.function_mix.get(category)
    return dict(mix) if mix else {fn: 1 / len(FUNCTIONS) for fn in FUNCTIONS}


def found_company(
    state: GameState,
    name: str,
    personality: str,
    category: CategoryDef,
    segments: list[str],
    cash: int,
    functions: list[str],
    levels: list[str],
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    gen: np.random.Generator | None = None,
    rival_key: tuple[int, ...] = (),
) -> tuple[GameState, CompanyState, LedgerEntry]:
    """A rival startup with one product in development, its people and its opening cash
    (15.4). People come from `gen`, else stream people_gen keyed (company_id, 1)."""
    company_id = max(c.id for c in state.companies) + 1
    product_id, ids = state.next_ids.take("product")
    state = state.evolve(next_ids=ids)
    company = CompanyState(
        id=company_id,
        name=name,
        is_player=False,
        stage=STARTUP_STAGE,
        founded_turn=state.turn,
        root_product_id=product_id,
        personality=personality,
        is_startup=True,
        rival_key=rival_key,
    )
    state = with_company(state, company)
    state = with_product(
        state,
        Product(
            id=product_id,
            company_id=company_id,
            category=category.key,
            name=name,
            status="in_development",
            quality=balance.products.start_quality,
            # M15a (30.7 V5): a share of what the market has learned since 2010 comes free,
            # so late founders can reach the launch bar (11.4); 0 in January 2010
            feature_points=balance.rivals.startup.start_feature_share
            * (pf.expected_features(category, state.turn) - category.features_at_start),
            brand=0.0,
            marketing_budget_cents=0,
            created_turn=state.turn,
        ),
    )
    factor = balance.rivals.price_factor[personality]
    for segment in segments:
        market = category.market(segment)
        state = with_product_segment(
            state,
            ProductSegment(
                product_id=product_id,
                segment=market.segment,
                price_cents=max(1, times(market.reference_price_cents, factor)),
                added_turn=state.turn,
            ),
        )
    state = hire_key_people(
        state,
        company,
        functions,
        rng,
        balance,
        data,
        stream_part=TEAM_STREAM_PART,
        salary_mult=balance.rivals.startup.salary_mult,
        levels=levels,
        gen=gen,
    )
    entry = LedgerEntry.transfer(
        turn=state.turn,
        entity_id=company_id,
        memo="Founders' and angels' money",
        debit=CASH,
        credit=COMMON_EQUITY,
        amount=cash,
    )
    return state, company, entry


def is_entrant(company: CompanyState, data: GameData) -> bool:
    """A scheduled entrant (18.7): a startup named in entrants.yaml."""
    return company.is_startup and any(e.name == company.name for e in data.entrants)


def founding_turn(entrant: EntrantDef, begun: int) -> int:
    """The month an entrant is founded in a world begun at `begun` (M50): its real month when
    the world began before it (`early`), else the month it has in a 2010 game."""
    if entrant.early is not None and ym_to_turn(*entrant.early) >= begun:
        return ym_to_turn(*entrant.early)
    return ym_to_turn(entrant.year, entrant.month)


def found_entrants(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[RivalMove, ...]]:
    """Phase 9: each entrant founded in its real month, on every seed (18.7). Founding draws
    nothing; its people (all senior) come from stream `entrants`, key (text_key(name),)."""
    entries: list[LedgerEntry] = []
    moves: list[RivalMove] = []
    begun = world_start_turn(state.mode)
    for entrant in data.entrants:
        if founding_turn(entrant, begun) != state.turn:
            continue
        if any(c.name == entrant.name for c in state.companies):
            continue
        category = data.category(entrant.category)
        team = entrant.staff - 1
        functions = ["builder", *key_people_split(team, _mix(category.key, balance))]
        segments = [s for s in category.segment_keys if s in entrant.segments]
        state, company, entry = found_company(
            state,
            entrant.name,
            entrant.personality,
            category,
            segments,
            entrant.cash_cents,
            functions,
            [ENTRANT_LEVEL] * entrant.staff,
            rng,
            balance,
            data,
            # M67r-A (F42): keyed by the entrant's name (its data key), never its list position
            gen=rng.stream(state.turn, "entrants", text_key(entrant.name)),
            # M72 (B14): keyed by its name, as its people are; a save from before M72 keeps the
            # list position it stored (tst.sim.rivals.models.entrant_of reads both)
            rival_key=(ENTRANT_KEY, text_key(entrant.name)),
        )
        entries.append(entry)
        product_id = state.company_products(company.id)[0].id
        if entrant.quality is not None:  # M23a: an established group's unit, launched at once
            product = state.company_products(company.id)[0]
            state = with_product(
                state,
                replace(
                    product,
                    status="live",
                    quality=entrant.quality,
                    feature_points=max(product.feature_points, category.features_at_start),
                    launched_turn=state.turn,
                ),
            )
        first = entrant.region or ENTRANT_REGION  # 19.6; M23a: a Chinese entrant in East Asia
        state = sell_first_in(state, company, product_id, first, balance, data)
        state, move = _record(
            state, company, "founded", f"was founded in {category.label}", product_id
        )
        moves.append(move)
    return state, tuple(entries), tuple(moves)
