"""The analysts' guess (docs/formulas.md 67.6): the player's strategy staff read a rival's
observed moves and price position and name the archetype that best explains them, with a
confidence. Only observed inputs: never the stored archetype, a switch draw or a relation
score (CLAUDE.md section 8; the paired-state test).

Randomness: stream `strategy`, key `(2, year, *rival key)`, one normal draw per archetype in
rivals.yaml order. Read-only: the guess is computed when shown and never stored."""

from __future__ import annotations

import math
from dataclasses import dataclass

from simcore.kernel import dmath

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.rivals.models import stream_key
from tst.sim.rivals.strategy.config import ArchetypeDef
from tst.sim.rivals.strategy.review import year_of
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState

GUESS_FAMILY = 2  # tunable-exempt: stream strategy's key family of the analysts' guess
STRATEGY_SKILL = "strategy"  # tunable-exempt: the attribute analysts read with (skills.yaml)
CONFIDENCES = ("low", "medium", "high")  # tunable-exempt: shown words
LEVER_OF_MOVE = {  # 67.6: an observed move kind -> the lever whose weight explains it
    "price_cut": "price_cut",
    "price_rise": "price_rise",
    "feature_push": "feature_push",
    "quality_push": "quality_push",
    "cut_costs": "cut_costs",
    "brand_push": "marketing",
    "enter_segment": "entry",
    "enter_region": "entry",
    "research": "research",
    "poach": "poach_appetite",
    "price_war": "price_war",
    "copy": "copy",
    "buy_threat": "acquisition",
    "buy_threat_tender_failed": "acquisition",  # M67r-A: a public bid that failed
    "acquired": "acquisition",
}


@dataclass(frozen=True, slots=True)
class Guess:
    archetype: str | None  # None: not enough to go on
    confidence: str | None
    moves: int  # observed moves read


def lever(arch: ArchetypeDef, name: str) -> float:
    if name == "marketing":
        return arch.marketing
    if name == "entry":
        return arch.entry
    if name == "research":
        return arch.research
    if name == "poach_appetite":
        return arch.poach_appetite
    if name == "price_war":
        return arch.price_war
    if name == "copy":
        return arch.copy_
    if name == "acquisition":
        return arch.acquisition
    return arch.action(name)


def observed_index(state: GameState, window: int) -> dict[int, dict[str, int]]:
    """Every company's market-news moves of the last `window` months, counted by lever."""
    since = state.turn - window
    out: dict[int, dict[str, int]] = {}
    for m in state.rival_moves:
        name = LEVER_OF_MOVE.get(m.action)
        if name is None or m.turn <= since:
            continue
        row = out.setdefault(m.company_id, {})
        row[name] = row.get(name, 0) + 1
    return out


def observed_moves(state: GameState, company_id: int, window: int) -> dict[str, int]:
    """One rival's counts (observed_index's row)."""
    return observed_index(state, window).get(company_id, {})


def price_position(state: GameState, company_id: int, data: GameData) -> float | None:
    """mean ln(price / p_ref) over the rival's priced home segments (public list prices)."""
    logs = []
    for product in state.company_products(company_id):
        if product.status != "live":
            continue
        category = data.category(product.category)
        for seg in state.segments_of(product.id):
            if seg.price_cents is None or seg.price_cents <= 0:
                continue
            ref = category.market(seg.segment).reference_price_cents
            if ref > 0:
                logs.append(dmath.log(seg.price_cents / ref))  # money-exact: ratio
    return sum(logs) / len(logs) if logs else None


def analyst_skill(state: GameState, balance: Balance) -> float:
    """The mean of the best guess.analysts strategy attributes among the player's staff (1
    with no staff)."""
    skills = sorted(
        (state.person(e.person_id).skills[STRATEGY_SKILL] for e in state.staff(state.player.id)),
        reverse=True,
    )[: balance.strategy.guess.analysts]
    return sum(skills) / len(skills) if skills else 1.0


def scores(
    moves: dict[str, int],
    position: float | None,
    noise: list[float],
    balance: Balance,
    data: GameData,
) -> dict[str, float]:
    """S_a = sum_k n_k ln(e_a,k) - price_weight (x - ln a.price_factor)^2 + e_a, with
    e_a,k = base_k m_a,k / sum_j base_j m_a,j the move mix the archetype's levers give."""
    assert data.rivals is not None
    gb = balance.strategy.guess
    out: dict[str, float] = {}
    for (key, arch), e in zip(data.rivals.archetypes.items(), noise, strict=True):
        weights = {
            k: max(base * lever(arch, k), 1e-6)  # tunable-exempt: log floor
            for k, base in gb.base.items()
        }
        total = sum(weights.values())
        s = sum(n * dmath.log(weights[k] / total) for k, n in moves.items() if k in weights)
        if position is not None:
            gap = position - dmath.log(arch.price_factor)  # money-exact: ratio (log price position)
            s -= gb.price_weight * gap * gap
        out[key] = s + e
    return out


def guess(
    state: GameState,
    company: CompanyState,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    moves: dict[str, int] | None = None,
    skill: float | None = None,
) -> Guess:
    """The analysts' reading of `company` this year; `moves` and `skill` may be passed in
    when guessing for every rival at once."""
    gb = balance.strategy.guess
    if moves is None:
        moves = observed_moves(state, company.id, gb.window)
    n = sum(moves.values())
    if data.rivals is None or n < gb.min_moves:
        return Guess(None, None, n)
    skill = max(1.0, analyst_skill(state, balance) if skill is None else skill)
    sd = gb.noise_sd * dmath.pow(gb.mid_skill / skill, gb.skill_power)
    january = state.turn - state.turn % MONTHS_PER_YEAR  # one reading a year (67.6)
    key = stream_key(company.id, company.rival_key)
    gen = rng.stream(january, "strategy_guess", GUESS_FAMILY, year_of(january), *key)
    noise = [float(gen.normal(0.0, sd)) for _ in data.rivals.archetypes]
    s = scores(moves, price_position(state, company.id, data), noise, balance, data)
    ranked = sorted(s, key=lambda k: (-s[k], k))
    margin = s[ranked[0]] - s[ranked[1]] if len(ranked) > 1 else math.inf
    lo, hi = gb.confidence.lo, gb.confidence.hi
    confidence = (
        CONFIDENCES[0] if margin < lo else CONFIDENCES[2] if margin > hi else CONFIDENCES[1]
    )
    return Guess(ranked[0], confidence, n)
