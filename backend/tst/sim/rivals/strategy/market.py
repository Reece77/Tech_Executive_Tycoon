"""What a rival can see of a market (docs/formulas.md 67.3-67.4, 67.7): served shares by
company and category, share changes over rivals.window_turns, and breakouts. Indexes built
once per state (or per share history), so 67's monthly checks stay proportional to what they
read (M60's turn-time budget)."""

from __future__ import annotations

from dataclasses import dataclass

from tst.sim.data_models import Balance
from tst.sim.products.models import SELLING
from tst.sim.state import GameState, derived, from_all, from_inputs


def _customers(state: GameState) -> dict[str, dict[int, float]]:
    """Home served customers by category, then by company, of selling products."""

    def index() -> dict[str, dict[int, float]]:
        out: dict[str, dict[int, float]] = {}
        for product in state.products:
            if product.status not in SELLING:
                continue
            for seg in state.segments_of(product.id):
                row = out.setdefault(product.category, {})
                row[product.company_id] = row.get(product.company_id, 0.0) + seg.customers
        return out

    return derived(state, "strategy_customers", index)


def category_share(state: GameState, company_id: int, category: str) -> float:
    """The company's share of its category's home served customers (0 with none served)."""
    row = _customers(state).get(category, {})
    total = sum(row.values())
    return row.get(company_id, 0.0) / total if total > 0 else 0.0


def share_changes(state: GameState, window: int) -> dict[tuple[int, str], float]:
    """Each product-segment's share now less `window` months ago (15.3's memory); a product
    with less history than that gained its whole share (it had none before it sold)."""
    shares = state.segment_shares

    def index() -> dict[tuple[int, str], float]:
        return {
            (s.product_id, s.segment): s.history[-1]
            - (s.history[-1 - window] if len(s.history) > window else 0.0)
            for s in shares
            if s.history
        }

    return from_inputs(shares, ("strategy_share_changes", window), index)


def current_shares(state: GameState) -> dict[tuple[int, str], float]:
    """Each product-segment's share at the last month end (15.3's memory)."""
    shares = state.segment_shares

    def index() -> dict[tuple[int, str], float]:
        return {(s.product_id, s.segment): s.history[-1] for s in shares if s.history}

    return from_inputs(shares, "strategy_current_shares", index)


@dataclass(frozen=True, slots=True)
class Breakout:
    """A product whose share of a home segment rose fast (67.4): copied by followers and
    platform builders, and the mark of a hot category (67.7)."""

    product_id: int
    company_id: int
    category: str
    segment: str
    gain: float


def breakouts(state: GameState, balance: Balance) -> tuple[Breakout, ...]:
    """Live products that gained >= copy.growth share points over the window to at least
    copy.min_share, largest gain first (ties by product id, segment)."""
    cb = balance.strategy.copy_

    def compute() -> tuple[Breakout, ...]:
        changes = share_changes(state, balance.rivals.window_turns)
        now = current_shares(state)
        out = []
        for (product_id, segment), gain in changes.items():
            if gain < cb.growth or now.get((product_id, segment), 0.0) < cb.min_share:
                continue
            product = state.product(product_id)
            if product is None or product.status != "live":
                continue
            out.append(Breakout(product_id, product.company_id, product.category, segment, gain))
        return tuple(sorted(out, key=lambda b: (-b.gain, b.product_id, b.segment)))

    # kept while the share history and the products are the same objects (M60's budget: a
    # rival's move makes a new state, not new shares)
    key = ("strategy_breakouts", balance.rivals.window_turns, cb.growth, cb.min_share)
    return from_all((state.segment_shares, state.products), key, compute)
