"""Reactions (docs/formulas.md 67.4): within the month, from what a rival can see (prices,
launches, shares), a strategic rival may start a price war, copy a breakout or buy a threat.

Randomness: stream `strategy`, key `(1, *rival key, month, i)` with i the reaction's index
(price war 0, copy 1, buy a threat 2), drawn only when its trigger holds; a copy's launch delay
is the same generator's next draw, as are a listed threat's board bar and tender (M67r-A).
Poaching is M63's (`poaching.py`); M62 sets its appetite.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np
from simcore.kernel.money import times

from tst.sim.data_models import Balance, CategoryDef, GameData
from tst.sim.ledger import CASH, GENERAL_ADMIN, LedgerBalances, LedgerEntry, account_balance
from tst.sim.products.models import Product, ProductSegment
from tst.sim.research import levels
from tst.sim.research.history_eras import category_open
from tst.sim.rivals.models import RivalMove, stream_key
from tst.sim.rivals.setup import main_category
from tst.sim.rivals.strategy.archetypes import reaction_mult
from tst.sim.rivals.strategy.config import ArchetypeDef
from tst.sim.rivals.strategy.ledger import in_war, score, start_war
from tst.sim.rivals.strategy.market import breakouts, share_changes
from tst.sim.rivals.strategy.models import CopyLaunch, PriceWar
from tst.sim.rng import RngFactory
from tst.sim.state import (
    CompanyState,
    GameState,
    derived,
    from_all,
    from_inputs,
    ultimate_owner,
    with_deal,
    with_product,
    with_product_segment,
    with_rival_move,
)

REACTION_FAMILY = 1  # tunable-exempt: stream strategy's key family of reactions
PRICE_WAR, COPY, BUY_THREAT, PROGRAMME = 0, 1, 2, 3  # tunable-exempt: each draw's index in its key
PERCENT = 100  # tunable-exempt: the relation's scale
TENDER_FAILED = "buy_threat_tender_failed"  # M67r-A: a rival's failed tender for a threat


def startup_category(category: CategoryDef) -> bool:
    """A category rival startups are founded in (15.4's skips): the ones 67.4 copies into."""
    return not (
        category.capacity_market
        or category.sells_units
        or category.assembly_market
        or category.medical
        or category.space
        or category.telecom
        or category.finance
        or category.media
    )


def relation_factor(state: GameState, a: int, b: int, balance: Balance) -> float:
    """67.5: x (1 + grudge x max(0, -s) / 100) x (1 - ally x max(0, s) / 100)."""
    rb = balance.relations
    s = score(state, a, b)
    return (1 + rb.grudge * max(0.0, -s) / PERCENT) * (1 - rb.ally * max(0.0, s) / PERCENT)


def _gen(
    rng: RngFactory, state: GameState, company: CompanyState, index: int
) -> np.random.Generator:
    """The reaction's generator: stream `strategy`'s (1, *rival key, month, index)."""
    key = stream_key(company.id, company.rival_key)
    return rng.stream(state.turn, "strategy", REACTION_FAMILY, *key, state.turn, index)


def _draw(rng: RngFactory, state: GameState, company: CompanyState, index: int) -> float:
    return float(_gen(rng, state, company, index).random())


def _record(
    state: GameState,
    company: CompanyState,
    action: str,
    detail: str,
    product_id: int | None,
    segment: str | None = None,
) -> tuple[GameState, RivalMove]:
    move_id, ids = state.next_ids.take("rival_move")
    move = RivalMove(
        id=move_id,
        company_id=company.id,
        turn=state.turn,
        action=action,
        product_id=product_id,
        segment=segment,
        detail=f"{company.name} {detail}",
    )
    return with_rival_move(state.evolve(next_ids=ids), move), move


# --- Price war -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class WarTarget:
    product: Product
    segment: ProductSegment
    other: Product
    other_price: int
    gain: float


def war_target(
    state: GameState, company: CompanyState, balance: Balance, data: GameData
) -> WarTarget | None:
    """67.4's price-war trigger: in a home segment of the rival's core category, a competitor
    outside its group at <= (1 - undercut) x its price that gained >= gain share points over
    the window while the rival's own share did not rise. The largest gain wins (ties by the
    rival's product id, segment, the competitor's product id)."""
    pw = balance.strategy.price_war
    since = state.turn - pw.cooldown
    if any(w.company_id == company.id and w.start_turn > since for w in state.rival_strategy.wars):
        return None
    core = main_category(state, company.id)
    if core is None:
        return None
    from tst.sim.rivals.decisions import _rivals_in

    changes = share_changes(state, balance.rivals.window_turns)
    owner: int | None = None  # looked up once a competitor qualifies (M60's budget)
    best: tuple[tuple[float, int, str, int], WarTarget] | None = None
    for product in sorted(state.company_products(company.id), key=lambda p: p.id):
        if product.status != "live" or product.category != core:
            continue
        for seg in state.segments_of(product.id):
            if seg.price_cents is None or in_war(state, product.id, seg.segment):
                continue
            if changes.get((product.id, seg.segment), 0.0) > 0:
                continue
            # M67r-A (review 11 #39): price <= own x (1 - undercut), compared in integers
            undercut = Fraction(str(pw.undercut))
            ceiling = Fraction(seg.price_cents) * (1 - undercut)
            for other, oseg in _rivals_in(state, core, seg.segment):
                if other.company_id == company.id or oseg.price_cents is None:
                    continue
                if oseg.price_cents > ceiling:
                    continue
                gain = changes.get((other.id, seg.segment), 0.0)
                if gain < pw.gain:
                    continue
                if owner is None:
                    owner = ultimate_owner(state, company.id)
                if ultimate_owner(state, other.company_id) == owner:
                    continue
                rank = (-gain, product.id, seg.segment, other.id)
                if best is None or rank < best[0]:
                    best = (rank, WarTarget(product, seg, other, oseg.price_cents, gain))
    return None if best is None else best[1]


def start_price_war(
    state: GameState, company: CompanyState, target: WarTarget, balance: Balance, data: GameData
) -> tuple[GameState, RivalMove]:
    pw = balance.strategy.price_war
    own = target.segment.price_cents or 0
    price = max(times(target.other_price, pw.match), times(own, pw.floor), 1)
    state = with_product_segment(state, replace(target.segment, price_cents=price))
    rival_of = target.other.company_id
    war = PriceWar(
        company_id=company.id,
        target_id=rival_of,
        product_id=target.product.id,
        segment=target.segment.segment,
        start_turn=state.turn,
        end_turn=state.turn + pw.months - 1,
    )
    state = start_war(state, war, balance)
    label = data.segment(target.segment.segment).label
    detail = (
        f"started a price war on {target.product.name} in {label}, answering "
        f"{state.company(rival_of).name}"
    )
    return _record(state, company, "price_war", detail, target.product.id, target.segment.segment)


# --- Copy ------------------------------------------------------------------------------------


def copy_source(
    state: GameState, company: CompanyState, balance: Balance, data: GameData
) -> tuple[int, str] | None:
    """67.4's copy trigger: (breakout product id, segment) of the first breakout outside the
    rival's group, in a startup category it sells nothing in and (M72) related to one it sells
    (copy.related), copied by fewer than
    copy.per_breakout rivals; only for a rival whose core category is a startup one, with no
    copy under way and none decided within copy.cooldown months."""
    cb = balance.strategy.copy_
    mine = [c for c in state.rival_strategy.copies if c.company_id == company.id]
    if any(c.product_id is None for c in mine):
        return None
    if any(c.decided_turn > state.turn - cb.cooldown for c in mine):
        return None
    core = main_category(state, company.id)
    if core is None or not startup_category(data.category(core)):
        return None
    owner = ultimate_owner(state, company.id)
    sold = {p.category for p in state.company_products(company.id) if p.status != "retired"}
    copied: dict[int, int] = {}
    for c in state.rival_strategy.copies:
        copied[c.source_product_id] = copied.get(c.source_product_id, 0) + 1
    related = cb.related
    reach = {r for c in sold for r in related.get(c, ())}  # M72: categories it may copy into
    for b in breakouts(state, balance):
        if b.category in sold or ultimate_owner(state, b.company_id) == owner:
            continue
        if related and b.category not in reach:
            continue  # M72: a game studio does not copy a payments breakout (item 23)
        if copied.get(b.product_id, 0) >= cb.per_breakout:
            continue
        if not startup_category(data.category(b.category)):
            continue
        if not category_open(state, data, b.category):
            continue
        return b.product_id, b.segment
    return None


def plan_copy(
    state: GameState,
    company: CompanyState,
    source: tuple[int, str],
    delay_u: float,
    balance: Balance,
) -> GameState:
    lo, hi = balance.strategy.copy_.delay.lo, balance.strategy.copy_.delay.hi
    delay = int(lo + delay_u * (hi - lo + 1))
    copy = CopyLaunch(company.id, None, source[0], source[1], state.turn, state.turn + delay)
    st = state.rival_strategy
    return state.evolve(rival_strategy=replace(st, copies=(*st.copies, copy)))


def launch_copies(
    state: GameState, company: CompanyState, arch: ArchetypeDef, balance: Balance, data: GameData
) -> tuple[GameState, tuple[RivalMove, ...]]:
    """Each copy due this month launches (67.4): a live product in the breakout's category and
    segment at copy.quality x its quality (capped by the rival's builder skill), copy.feature_share
    x its feature score, the brand of the rival's best product x copy.quality, the archetype's
    price. A copy whose breakout is gone is dropped."""
    from tst.sim.rivals.decisions import _feature

    cb = balance.strategy.copy_
    moves: list[RivalMove] = []
    st = state.rival_strategy
    for i, copy in enumerate(st.copies):
        if copy.company_id != company.id or copy.product_id is not None:
            continue
        if copy.launch_turn > state.turn:
            continue
        source = state.product(copy.source_product_id)
        if source is None or source.status == "retired":
            copies = tuple(c for j, c in enumerate(st.copies) if j != i)
            state = state.evolve(rival_strategy=replace(st, copies=copies))
            st = state.rival_strategy
            continue
        category = data.category(source.category)
        cap = balance.rivals.qcap_per_skill * (company.builder_skill or 0.0)
        own = [p for p in state.company_products(company.id) if p.status == "live"]
        product_id, ids = state.next_ids.take("product")
        state = state.evolve(next_ids=ids)
        product = Product(
            id=product_id,
            company_id=company.id,
            category=category.key,
            name=f"{company.name} {category.label}",
            status="live",
            quality=min(cap, source.quality * cb.quality)
            if cap > 0
            else source.quality * cb.quality,
            feature_points=0.0,
            brand=max((p.brand for p in own), default=0.0) * cb.quality,
            marketing_budget_cents=max((p.marketing_budget_cents for p in own), default=0),
            created_turn=copy.decided_turn,
            launched_turn=state.turn,
            held_feature=_feature(source, data, state.turn) * cb.feature_share,
        )
        state = with_product(state, product)
        reference = category.market(copy.segment).reference_price_cents
        state = with_product_segment(
            state,
            ProductSegment(
                product_id,
                copy.segment,
                max(1, times(reference, arch.price_factor)),
                0.0,
                False,
                state.turn,
            ),
        )
        st = state.rival_strategy
        copies = tuple(
            replace(c, product_id=product_id) if j == i else c for j, c in enumerate(st.copies)
        )
        state = state.evolve(rival_strategy=replace(st, copies=copies))
        st = state.rival_strategy
        state, move = _record(
            state,
            company,
            "copy",
            f"launched {product.name}, following {source.name}",
            product_id,
            copy.segment,
        )
        moves.append(move)
    return state, tuple(moves)


# --- Buy a threat ----------------------------------------------------------------------------


def _last_buy(state: GameState) -> dict[int, int]:
    """Each company's latest buy-a-threat month (an index per move list, M60's budget)."""
    moves = state.rival_moves

    def index() -> dict[int, int]:
        out: dict[int, int] = {}
        for m in moves:
            if m.action in ("buy_threat", TENDER_FAILED):
                out[m.company_id] = max(out.get(m.company_id, m.turn), m.turn)
        return out

    return from_inputs(moves, "strategy_last_buy", index)


def _gainers(state: GameState, balance: Balance) -> dict[str, dict[int, float]]:
    """By category, each company's largest window gain of >= buy_threat.gain on a live product
    (an index per state, M60's budget)."""
    floor = balance.strategy.buy_threat.gain

    def index() -> dict[str, dict[int, float]]:
        out: dict[str, dict[int, float]] = {}
        for (product_id, _segment), gain in share_changes(
            state, balance.rivals.window_turns
        ).items():
            if gain < floor:
                continue
            product = state.product(product_id)
            if product is None or product.status != "live":
                continue
            row = out.setdefault(product.category, {})
            row[product.company_id] = max(row.get(product.company_id, 0.0), gain)
        return out

    key = ("strategy_gainers", balance.rivals.window_turns, floor)
    return from_all((state.segment_shares, state.products), key, index)


def _top_gain(state: GameState, balance: Balance) -> dict[str, float]:
    """By category, the largest window gain of any live product-segment (an index per state:
    a reaction whose trigger needs a gain above this skips its draw, M60's budget)."""

    def index() -> dict[str, float]:
        out: dict[str, float] = {}
        for (product_id, _segment), gain in share_changes(
            state, balance.rivals.window_turns
        ).items():
            product = state.product(product_id)
            if product is None or product.status != "live":
                continue
            out[product.category] = max(out.get(product.category, gain), gain)
        return out

    key = ("strategy_top_gain", balance.rivals.window_turns)
    return from_all((state.segment_shares, state.products), key, index)


def _revenue(state: GameState, company_id: int) -> Fraction:
    """28.1's monthly revenue, memoised per state (M60's budget: rivals' checks repeat it)."""
    from tst.sim.rivals.setup import monthly_revenue_cents

    # M67r-A (review 11 #26): one memo entry per company, so MEMO_CHECK can recompute it
    # (a shared dict filled in place differed from a fresh `{}`)
    return derived(
        state, ("strategy_revenue", company_id), lambda: monthly_revenue_cents(state, company_id)
    )


def threat(
    state: GameState,
    company: CompanyState,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[CompanyState, int] | None:
    """67.4's buy-a-threat trigger: (target, price) for the first company (by its largest gain)
    outside the buyer's group, never a player's, that gained >= buy_threat.gain share points in
    the buyer's core category over the window, with revenue <= size x the buyer's, no deal
    open and able to integrate; the buyer keeps cash_months of costs after the price and
    antitrust clears it (28.6). The buyer is never a subsidiary, and a listed target's price
    is at least its board's central bar over market cap (M67r-A, ADR-0010)."""
    from tst.sim.mna import antitrust, deals
    from tst.sim.mna.integration import can_integrate

    bt = balance.strategy.buy_threat
    if company.parent_id is not None:  # M67r-A (review 11 #12): a subsidiary never buys
        return None
    never = -(10**9)  # tunable-exempt: a turn before any bid
    if _last_buy(state).get(company.id, never) > state.turn - bt.cooldown:
        return None
    core = main_category(state, company.id)
    if core is None:
        return None
    gains = _gainers(state, balance).get(core, {})
    if not gains:
        return None
    owner = ultimate_owner(state, company.id)
    own_revenue: Fraction | None = None  # computed once a target qualifies (M60's budget)
    for target_id in sorted(gains, key=lambda c: (-gains[c], c)):
        target = state.company(target_id)
        if target.is_player or not target.alive or target.parent_id is not None:
            continue
        if ultimate_owner(state, target_id) in (owner, state.player.id):
            continue
        if deals.open_deal(state, target_id) is not None or not can_integrate(
            state, target_id, balance
        ):
            continue
        if own_revenue is None:
            own_revenue = _revenue(state, company.id)
        if _revenue(state, target_id) > own_revenue * Fraction(str(bt.size)):
            continue
        price = listed_bid_cents(state, target_id, balances, balance, data)
        cash = account_balance(balances, company.id, CASH)
        keep = times(deals.monthly_costs_cents(state, company.id, balance, data), bt.cash_months)
        if price <= 0 or cash - price < keep:  # money-exact: ratio: a threshold
            continue
        share, _ = antitrust.combined_share(state, company.id, target_id, balance, data)
        if share >= balance.antitrust.review:
            continue
        return target, price
    return None


def listed_bid_cents(
    state: GameState,
    target_id: int,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> int:
    """What a rival offers for a threat (M67r-A, review 11 #12): the target's reservation
    (28.3, at least its net cash), and for a listed target at least its market cap x (1 +
    mna.board.bar), the centre of the board's bar, as a player's offer must clear it (28.3)."""
    from tst.sim.mna import deals, valuation

    price = deals.reservation_cents(state, target_id, balances, balance, data)
    if not valuation.is_listed(state, target_id, data):
        return price
    cap = valuation.market_cap_cents(state, target_id, balances, balance, data) or 0
    bar = Fraction(cap) * (1 + Fraction(str(balance.mna.board.bar)))
    return max(price, math.ceil(bar))


def approach(
    state: GameState,
    company: CompanyState,
    target: CompanyState,
    price: int,
    gen: np.random.Generator,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, RivalMove, tuple[LedgerEntry, ...]]:
    """M67r-A (review 11 #12, ADR-0010): a rival's bid for a threat follows a player's rules.
    A private target sells at its reservation. A listed target's board accepts a premium over
    market cap of at least its bar (28.3, z the generator's next normal); below it, the buyer
    tenders at the same price, which succeeds with 28.3's chance (the next uniform; an
    aggressive target defends). A failed tender costs mna.tender's fee and counts as the
    buyer's bid for the cooldown."""
    from tst.sim.mna import formulas as mf
    from tst.sim.mna import valuation

    if not valuation.is_listed(state, target.id, data):
        state, move = buy(state, company, target, price)
        return state, move, ()
    mb = balance.mna
    cap = valuation.market_cap_cents(state, target.id, balances, balance, data) or 0
    premium = mf.premium_over(price, cap)
    if premium >= mf.board_bar(float(gen.standard_normal()), mb):
        state, move = buy(state, company, target, price)
        return state, move, ()
    aggressive = target.personality == "aggressive"
    if float(gen.random()) < mf.tender_chance(premium, aggressive, mb.tender):
        state, move = buy(state, company, target, price)
        return state, move, ()
    fee = mf.tender_fee_cents(price, mb.tender)
    entry = LedgerEntry.transfer(
        turn=state.turn,
        entity_id=company.id,
        memo=f"Failed tender for {target.name}: fees",
        debit=GENERAL_ADMIN,
        credit=CASH,
        amount=fee,
    )
    state, move = _record(
        state, company, TENDER_FAILED, f"failed in a tender for {target.name}", None
    )
    return state, move, (entry,)


def buy(
    state: GameState, company: CompanyState, target: CompanyState, price: int
) -> tuple[GameState, RivalMove]:
    """Agree the purchase now; it closes in this month's phase 7 as 28.6's do."""
    from tst.sim.mna.models import Deal

    deal_id, ids = state.next_ids.take("deal")
    state = with_deal(
        state.evolve(next_ids=ids),
        Deal(
            id=deal_id,
            acquirer_id=company.id,
            target_id=target.id,
            price_cents=price,
            cash_share=1.0,
            made_turn=state.turn,
            close_turn=state.turn + 1,
            mode="integrate",
        ),
    )
    return _record(state, company, "buy_threat", f"agreed to buy {target.name}", None)


# --- The research programme (67.1) -----------------------------------------------------------


def research_programme(
    state: GameState,
    company: CompanyState,
    arch: ArchetypeDef,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[RivalMove, ...]]:
    """A research-led archetype with no research running starts one this month with chance
    strategy.research_rate x (a.research - 1), in its domain of highest need (ties by domain)
    among those where its level is more than strategy.research_margin below the threshold of
    the domain's next era not yet here, dynasty years' included; 21.6's research action
    otherwise, news included. A programme so never pulls an era forward itself."""
    from tst.sim.research.rivals import research_needs, researching, start_research

    rate = balance.strategy.research_rate * max(0.0, arch.research - 1)
    if rate <= 0 or researching(state, company.id):
        return state, ()
    if _draw(rng, state, company, PROGRAMME) >= min(1.0, rate):
        return state, ()
    margin = balance.strategy.research_margin
    needs = [
        n
        for n in research_needs(state, company, balance, data)
        if levels.level(state, data, balance, company.id, n.domain) + margin
        < _next_threshold(state, data, balance, n.domain)
    ]
    if not needs:
        return state, ()
    domain = min(needs, key=lambda n: (-n.need, n.domain)).domain
    state, detail = start_research(state, company, domain, balance, data)
    state, move = _record(state, company, "research", detail, None, domain)
    return state, (move,)


def _next_threshold(state: GameState, data: GameData, balance: Balance, domain: str) -> float:
    """The lowest 21.4 threshold of the domain's eras not yet here (infinite when all are);
    M37's gate is not read, so the bound is the same with dynasty years shifted."""
    return min(
        (
            levels.threshold(data, balance, e)
            for e in levels.eras_in(data, domain)
            if state.era_arrival(e.key) is None
        ),
        default=math.inf,
    )


# --- The month (67.4) ------------------------------------------------------------------------


def react(
    state: GameState,
    company: CompanyState,
    arch: ArchetypeDef,
    rng: RngFactory,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[RivalMove, ...], tuple[LedgerEntry, ...]]:
    """A strategic rival's copies due this month launch and its research programme may start
    (67.1); then at most one reaction fires, the first in order whose trigger holds and whose
    draw is under its chance. Entries: a failed tender's fee (M67r-A)."""
    state, moves = launch_copies(state, company, arch, balance, data)
    state, started = research_programme(state, company, arch, rng, balance, data)
    moves = (*moves, *started)
    mult = reaction_mult(state, balance)
    # Each reaction's draw is a pure function of its own key, so it is drawn before its
    # trigger is searched, and the search runs only when the draw could pass; a draw is made
    # only when a cheap necessary condition of its trigger holds (M60's budget; the same
    # reactions fire as when the trigger came first)
    # its core category is looked up only when some category's top gain could trigger a
    # reaction that reads it (the same `top` wherever it is read)
    gains = _top_gain(state, balance)
    floor = min(balance.strategy.price_war.gain, balance.strategy.buy_threat.gain)
    top = 0.0
    if (arch.price_war > 0 or arch.buy_threat > 0) and max(gains.values(), default=0.0) >= floor:
        core = main_category(state, company.id)
        top = gains.get(core, 0.0) if core is not None else 0.0
    if arch.price_war > 0 and top >= balance.strategy.price_war.gain:
        u = _draw(rng, state, company, PRICE_WAR)
        p = arch.price_war * mult  # money-exact: ratio (a monthly chance)
        # the relation factor is at most 1 + grudge (a score of -100); the margin keeps float
        # rounding from skipping a war that would fire
        ceiling = p * (1 + balance.relations.grudge) * (1 + 1e-9)  # tunable-exempt: rounding
        target = war_target(state, company, balance, data) if u < min(1.0, ceiling) else None
        if target is not None:
            p *= relation_factor(state, company.id, target.other.company_id, balance)
            if u < min(1.0, p):
                state, move = start_price_war(state, company, target, balance, data)
                return state, (*moves, move), ()
    if arch.copy_ > 0 and breakouts(state, balance):
        gen = _gen(rng, state, company, COPY)
        if float(gen.random()) < min(1.0, arch.copy_ * mult):
            source = copy_source(state, company, balance, data)
            if source is not None:
                planned = plan_copy(state, company, source, float(gen.random()), balance)
                return planned, moves, ()
    if (
        arch.buy_threat > 0
        and company.rival_key[:1] != (2,)
        and not company.is_startup
        and top >= balance.strategy.buy_threat.gain
        and company.parent_id is None
    ):
        gen = _gen(rng, state, company, BUY_THREAT)
        if float(gen.random()) < min(1.0, arch.buy_threat * mult):
            found = threat(state, company, balances, balance, data)
            if found is not None:
                state, move, entries = approach(
                    state, company, *found, gen, balances, balance, data
                )
                return state, (*moves, move), entries
    return state, moves, ()
