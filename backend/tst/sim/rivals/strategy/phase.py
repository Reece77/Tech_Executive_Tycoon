"""M62's monthly steps (docs/formulas.md 67), called from phase 2 around 15.3's decisions:
deals signed this month move relations (67.5); each January the relations decay and, once 67
acts, every strategic rival is reviewed (67.3) and its list prices step toward its target
(67.2); every month old price wars and copies are
pruned."""

from __future__ import annotations

from dataclasses import replace

from simcore.kernel import dmath

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.rivals.strategy.archetypes import active, eligible, levers
from tst.sim.rivals.strategy.ledger import decay_year, in_war, observe_deals, prune
from tst.sim.rivals.strategy.review import yearly_review
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState, with_product_segment


def strategic_rivals(
    state: GameState, balance: Balance, data: GameData
) -> tuple[CompanyState, ...]:
    """Rivals that hold a strategy and decide this month (67): eligible and not held to
    history by their own system, by company id."""
    from tst.sim.rivals.decisions import held

    return tuple(c for c in state.rivals() if eligible(c) and not held(state, c, balance, data))


def strategy_month_start(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> GameState:
    """Phase 2, before the rivals decide."""
    state = observe_deals(state, balance)  # 67.5: deals signed this month
    if state.turn % MONTHS_PER_YEAR == 0:
        state = decay_year(state, balance)
        if active(state, balance) and data.rivals is not None:
            strategic = strategic_rivals(state, balance, data)
            state = yearly_review(state, rng, balance, data, strategic)
            state = reprice(state, strategic, balance, data)
    return prune(state, balance)


def reprice(
    state: GameState, strategic: tuple[CompanyState, ...], balance: Balance, data: GameData
) -> GameState:
    """67.2, each January after the review: every live product's priced home segments close
    reposition.yearly of the log gap to price_factor x p_ref (none in a price war)."""
    step = balance.strategy.reposition.yearly
    if step <= 0:
        return state
    for company in strategic:
        arch = levers(state, company, balance, data)
        if arch is None:
            continue
        for product in state.company_products(company.id):
            if product.status != "live":
                continue
            category = data.category(product.category)
            for seg in state.segments_of(product.id):
                if not seg.price_cents or in_war(state, product.id, seg.segment):
                    continue
                ref = category.market(seg.segment).reference_price_cents
                # money-exact: estimate: only the target's log ratio to the price is used
                target = ref * arch.price_factor
                if target <= 0:
                    continue
                # money-exact: ratio: a log-space step toward the target, rounded to cents once
                factor = dmath.exp(step * dmath.log(target / seg.price_cents))
                # money-exact: rate: the new price, rounded to cents once
                price = round(seg.price_cents * factor)
                if price != seg.price_cents:
                    state = with_product_segment(state, replace(seg, price_cents=max(1, price)))
    return state
