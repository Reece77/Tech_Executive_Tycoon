"""Pure formulas for mergers and acquisitions (docs/formulas.md section 28): value ranges,
reservation prices, the board's bar, a tender's chance, antitrust's block probability and
integration flight. No state; every number comes from the caller or balance.yaml."""

from __future__ import annotations

import math
from fractions import Fraction

from simcore.kernel import dmath
from simcore.kernel.money import BP_DENOMINATOR, exact, pct_of

from tst.sim.mna.data import AntitrustBalance, IntegrationBalance, MnaBalance, TenderBalance

CENTRE = 0.5  # tunable-exempt: a uniform's midpoint, as 21.7's lead ranges


def acquihire_value_cents(cash_cents: int, builders: float, mb: MnaBalance) -> int:
    """A company with ARR below mna.min_arr_cents: its cash plus a value per builder (28.1)."""
    return max(0, cash_cents) + round(exact(builders) * mb.min_value_per_builder_cents)


def value_range_cents(value_cents: int, u: float, half_share: float) -> tuple[int, int]:
    """V_f x (1 +- half) off-centre by (u - 0.5) x half (28.1, as 21.7): the range always
    contains the true value and its midpoint is not the truth."""
    half = abs(value_cents) * exact(half_share)
    offset = (exact(u) - exact(CENTRE)) * half
    low = math.floor(value_cents + offset - half)
    high = math.ceil(value_cents + offset + half)
    return max(0, low), max(max(0, low) + 1, high)


def displayed_range(value_range: tuple[int, int]) -> tuple[int, int]:
    """Round a value range outward to two significant figures of its high end (M14 decision,
    as 21.7's whole points): it still contains the truth, and nearby true values show the
    same range, so the display is no oracle."""
    low, high = value_range
    if high <= 0:
        return 0, 1
    step = 10 ** max(0, math.floor(dmath.log10(high)) - 1)  # tunable-exempt: 2 significant figures
    return (low // step) * step, -(-high // step) * step


def midpoint_cents(value_range: tuple[int, int]) -> int:
    """The estimate the player sees (28.1): the displayed range's midpoint."""
    return (value_range[0] + value_range[1]) // 2


def diligence_cost_cents(estimated_cents: int, mb: MnaBalance) -> int:
    """0.5% of the target's estimated value, at least $50,000 (28.2)."""
    d = mb.diligence
    return max(d.min_cents, round(Fraction(estimated_cents * d.cost_bp, BP_DENOMINATOR)))


def personality_premium(personality: str, mb: MnaBalance) -> float:
    """p for an incumbent or a named rival by its personality (28.3)."""
    return mb.premium[personality]


def founder_premium(ambition: float, mb: MnaBalance) -> float:
    """p for a startup: its founder's 0.25 + 0.02 x (ambition - 10) (28.3)."""
    fp = mb.founder_premium
    return fp.base + fp.per_ambition * (ambition - fp.neutral)


def reservation_cents(value_cents: int, premium: float, distressed: bool, mb: MnaBalance) -> int:
    """A private target accepts at least V_f x (1 + p), p less the distress discount when
    its cash covers fewer than mna.distress_months of costs (28.3)."""
    p = exact(premium) - (exact(mb.distress_discount) if distressed else 0)
    return round(value_cents * (1 + p))


def distressed(cash_cents: int, monthly_costs_cents: int, mb: MnaBalance) -> bool:
    """Cash covers fewer than mna.distress_months of costs (28.3)."""
    # money-exact: ratio
    return monthly_costs_cents > 0 and cash_cents < mb.distress_months * monthly_costs_cents


def counter_cents(reservation: int, z: float, mb: MnaBalance) -> int:
    """M14's single counter: reservation x (1 + N(0, sd)), z a standard normal, in whole
    dollars (rounded up), so bidding the counter as shown is accepted."""
    cents = round(reservation * (1 + exact(mb.counter_sd) * exact(z)))
    return -(-cents // 100) * 100  # tunable-exempt: cents in a dollar


def first_counter_exact(reservation: int, anchor: float, z: float, mb: MnaBalance) -> int:
    """M15b negotiation: the opening counter, reservation x anchor x (1 + N(0, sd)), never
    below the reservation."""
    return max(
        reservation, round(reservation * exact(anchor) * (1 + exact(mb.counter_sd) * exact(z)))
    )


def next_counter_exact(counter: int, reservation: int) -> int:
    """Each later round: half the gap to the reservation, never below it."""
    return max(reservation, counter - (counter - reservation) // 2)


def shown_counter(exact: int) -> int:
    """The counter as the seller says it: rounded up to two significant figures (as M14's
    value ranges), so it is at least the exact one and nearby reservations read the same."""
    return displayed_range((exact, exact))[1]


def board_bar(z: float, mb: MnaBalance) -> float:
    """A listed target's board accepts a premium over market cap of at least this (28.3)."""
    return mb.board.bar + mb.board.sd * z


def premium_over(price_cents: int, market_cap_cents: int) -> float:
    # money-exact: ratio
    return price_cents / market_cap_cents - 1 if market_cap_cents > 0 else math.inf


def tender_chance(premium: float, aggressive: bool, tb: TenderBalance) -> float:
    """A hostile tender succeeds with clamp((premium - 0.15) / 0.5, 0, 0.9), less the
    defence for an aggressive target (28.3)."""
    # money-exact: ratio: a score, share or weight, not money
    base = min(max((premium - tb.floor) / tb.span, 0.0), tb.cap)
    return max(0.0, base - (tb.defence if aggressive else 0.0))


def tender_fee_cents(price_cents: int, tb: TenderBalance) -> int:
    return pct_of(price_cents, tb.fee_bp)


def block_probability(combined_share: float, year: int, ab: AntitrustBalance) -> float:
    """In review (0.35 <= S_c < 0.50): (S_c - 0.35) / 0.15 x strictness(year) (28.4); 1 at
    or above the block line, 0 below the review line."""
    if combined_share < ab.review:
        return 0.0
    if combined_share >= ab.block:
        return 1.0
    return (combined_share - ab.review) / (ab.block - ab.review) * ab.strictness_in(year)


def antitrust_outcome(combined_share: float, ab: AntitrustBalance) -> str:
    """cleared, review or blocked (28.4), from the highest combined share."""
    if combined_share < ab.review:
        return "cleared"
    return "review" if combined_share < ab.block else "blocked"


def personality_distance(gaps: list[float], ib: IntegrationBalance) -> float:
    """0-1 between two companies: the mean gap of their people's average personality traits
    over integration.distance_span attribute points (M14 decision for 28.5)."""
    if not gaps:
        return 0.0
    return min(1.0, sum(abs(g) for g in gaps) / len(gaps) / ib.distance_span)


def flight_chance(distance: float, ib: IntegrationBalance, *, brand: bool = False) -> float:
    """An acquired key person's monthly flight chance: 3% for a kept brand; 2% + 6% x
    distance when integrated (28.5)."""
    if brand:
        return ib.flight_brand
    return ib.flight_base + ib.flight_per_distance * distance


def clash_step(
    morale: float, target_morale: float, distance: float, ib: IntegrationBalance
) -> float:
    """One month of culture clash: morale moves clash x distance of the gap (28.5)."""
    return morale + ib.clash * distance * (target_morale - morale)


def blended_lead(mine: float, theirs: float, ib: IntegrationBalance) -> float:
    """The research lead after integrating: the higher of the two + 20% of the lower (28.5)."""
    return max(mine, theirs) + ib.tech_lower_share * min(mine, theirs)


def goodwill_cents(price_cents: int, book_equity_cents: int) -> int:
    """Price - the target's book equity, posted to 1800 at closing (28.3); never negative
    (M67r-A, review 11 #10, ruling 4): a price below book equity is a bargain purchase."""
    return max(0, price_cents - book_equity_cents)


def bargain_gain_cents(price_cents: int, book_equity_cents: int) -> int:
    """Book equity - price when the price is below it (M67r-A, ruling 4): a bargain purchase,
    booked as a gain at closing (4900) instead of negative goodwill."""
    return max(0, book_equity_cents - price_cents)
