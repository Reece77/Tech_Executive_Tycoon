"""M62's monthly steps (docs/formulas.md 67), called from phase 2 around 15.3's decisions:
deals signed this month move relations (67.5); each January the relations decay and, once 67
acts, every strategic rival is reviewed (67.3) and its list prices step toward its target
(67.2); every month old price wars and copies are
pruned."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.products.models import ProductSegment
from tst.sim.rivals.strategy.archetypes import active, eligible, levers
from tst.sim.rivals.strategy.ledger import decay_year, in_war, observe_deals, prune
from tst.sim.rivals.strategy.review import yearly_review
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState, with_segments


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


def stepped_price_cents(old_cents: int, target: Fraction, step: Fraction) -> int:
    """old x (target / old) ^ step, to the nearest cent, ties to the even cent (M67r-A,
    review 11 #8): exact. With step = p / q the price n satisfies n^q = old^(q - p) x
    target^p; n is found by bisection on integers between the old price and the target, so no
    float decides a cent (27 cents toward 0.75 with step 1/2 is exactly 4.5: 4, not 5)."""
    p, q = step.numerator, step.denominator
    power = _int_power(Fraction(old_cents), q - p) * _int_power(target, p)  # new price ^ q
    # M60c: (n + 1/2)^q >= P/Q compared as (2n + 1)^q x Q >= P x 2^q, in integers: the same
    # comparisons as on Fractions (both sides positive), without a gcd on every product
    rhs = power.numerator * _int_power_int(2, q)
    den = power.denominator

    def at_least(n: int) -> bool:  # (n + 1/2)^q >= power: n is the price or above it
        return _int_power_int(2 * n + 1, q) * den >= rhs

    lo, hi = 0, max(old_cents, -(-target.numerator // target.denominator)) + 1
    while lo < hi:
        mid = (lo + hi) // 2
        if at_least(mid):
            hi = mid
        else:
            lo = mid + 1
    if _int_power_int(2 * lo + 1, q) * den == rhs and lo % 2 == 1:  # a tie: to the even cent
        lo += 1
    return lo


def _int_power_int(x: int, n: int) -> int:
    """x^n for n >= 0 by repeated multiplication, in integers (M60c)."""
    out = 1
    for _ in range(n):
        out *= x
    return out


def _int_power(x: Fraction, n: int) -> Fraction:
    """x^n for n >= 0 by repeated multiplication: exact rationals, no platform pow (M35a's
    guard reads every `**` in the sim as a float power)."""
    out = Fraction(1)
    for _ in range(n):
        out *= x
    return out


def reprice(
    state: GameState, strategic: tuple[CompanyState, ...], balance: Balance, data: GameData
) -> GameState:
    """67.2, each January after the review: every live product's priced home segments close
    reposition.yearly of the log gap to price_factor x p_ref (none in a price war), in exact
    arithmetic (`stepped_price_cents`, M67r-A)."""
    step = balance.strategy.reposition.yearly
    if step <= 0:
        return state
    # M60c: the new prices go into the state at once (`with_segments`): nothing read below
    # depends on a price set above, and one rebuild replaces a state per segment
    stepped: list[ProductSegment] = []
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
                target = Fraction(ref) * Fraction(str(arch.price_factor))
                if target <= 0:
                    continue
                price = stepped_price_cents(seg.price_cents, target, Fraction(str(step)))
                if price != seg.price_cents:
                    stepped.append(replace(seg, price_cents=max(1, price)))
    return with_segments(state, stepped, [])
