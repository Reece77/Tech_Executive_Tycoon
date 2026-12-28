"""MVNOs: selling mobile on a network owner's capacity (docs/formulas.md 72.3, M78).

An agreement (`GameState.scale.mvnos`) names a company, a region and its **host**: a living operator
with a mobile line selling in the region. Where the company's own network does not reach, its
mobile lines sell on the host's, up to `scaleview.mvno.coverage` of the region's people:

- `hosted_share`: the part of what the company covers that is the host's, h;
- appeal x `1 - h + h x mvno.appeal` (its traffic waits behind the host's own customers);
- feature points: the host sells the region's best commercial generation, 5G over the region's 5G
  coverage that year and 4G elsewhere (telecom.yaml);
- the **wholesale bill** a customer a month: h x the region's rate that year (telecom.yaml
  `wholesale_share`) x the region's reference price for the segment, and a platform fee a month.

A host that is gone (bankrupt, or bought by the player) is replaced by the region's largest living
operator; with none, the agreement ends.
"""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

from simcore.kernel.money import exact

from tst.sim.data_models import Balance, GameData
from tst.sim.geo.formulas import price_ratio
from tst.sim.ledger import CASH, COGS, LedgerEntry
from tst.sim.log import LogItem, inbox_item
from tst.sim.products.models import SELLING
from tst.sim.scaleview.models import Mvno
from tst.sim.state import GameState
from tst.sim.telecom.data import TINY, end_year_at, file, is_telecom_rival


def hosts(
    state: GameState, region: str, home: str, balance: Balance, data: GameData
) -> list[tuple[int, float]]:
    """(company, mobile customers there) of the region's network owners, largest first."""
    out: dict[int, float] = {}
    for p in state.products:
        if p.category != balance.telecom.mobile or p.status not in SELLING:
            continue
        owner = state.company(p.company_id)
        if owner is None or owner.is_player or not owner.alive or not is_telecom_rival(owner, data):
            continue
        n = sum(
            r.customers
            for r in state.regional_segments_of(p.id)
            if r.region == region and r.price_cents is not None
        )
        if region == home:
            n += sum(s.customers for s in state.segments_of(p.id) if s.price_cents is not None)
        if n > TINY:
            out[owner.id] = out.get(owner.id, 0.0) + n
    return sorted(out.items(), key=lambda x: (-x[1], x[0]))


def hosted(state: GameState, company_id: int, region: str, own: float, balance: Balance) -> float:
    """The share of the region's people the company reaches only on a host's network."""
    if not state.scale.mvnos or state.scale.mvno(company_id, region) is None:
        return 0.0
    return max(0.0, balance.scaleview.mvno.coverage - own)


def hosted_share(own: float, on_host: float) -> float:
    """h: the host's part of the coverage the company has there."""
    total = own + on_host
    return on_host / total if total > TINY else 0.0


def host_points(state: GameState, region: str, balance: Balance, data: GameData) -> float:
    """Feature points of the region's best commercial generation, as its operators run it."""
    f = file(data)
    r = f.region(region)
    points = {g.key: g.feature_points for g in f.generations}
    low = max(
        (
            g.feature_points
            for g in f.generations
            if not g.mid_band_needed
            and g.first_turn is not None
            and state.turn >= (r.lte_turn if g.key == "g4" else g.first_turn)
        ),
        default=0.0,
    )
    if state.turn < r.nr_turn or not r.nr_coverage:
        return low
    cov = min(1.0, max(0.0, r.nr_coverage_at(end_year_at(state.turn))))
    return cov * max(low, points.get("g5", low)) + (1.0 - cov) * low


def reference_cents(
    region: str, home: str, segment: str, balance: Balance, data: GameData
) -> Fraction:
    """The region's reference price for a mobile segment, a customer a month (exact)."""
    category = data.category(balance.telecom.mobile)
    return category.market(segment).reference_price_cents * price_ratio(
        region, home, data, category.key
    )


def wholesale_cents(
    state: GameState, region: str, home: str, segment: str, balance: Balance, data: GameData
) -> Fraction:
    """What the host charges for a customer wholly on its network, a month (exact)."""
    rate = file(data).wholesale_share_at(region, end_year_at(state.turn))
    return exact(rate) * reference_cents(region, home, segment, balance, data)


def month(
    state: GameState, home: str, balance: Balance, data: GameData
) -> tuple[GameState, list[LedgerEntry], list[LogItem]]:
    """The platform fee of each agreement, and a gone host's replacement (module docstring)."""
    scale = state.scale
    if not scale.mvnos:
        return state, [], []
    fee = balance.scaleview.mvno.monthly_cents
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    kept: list[Mvno] = []
    for m in scale.mvnos:
        owner = state.company(m.company_id)
        if owner is None or not owner.alive:
            continue
        there = hosts(state, m.region, home, balance, data)
        if m.host_id not in {cid for cid, _ in there}:
            old = state.company(m.host_id)
            name = old.name if old is not None else "Your host"
            new = state.company(there[0][0]) if there else None
            logs.append(
                inbox_item(
                    state.turn,
                    m.company_id,
                    "mvno_host_changed" if new is not None else "mvno_ended",
                    host=name,
                    region=data.region(m.region).label,
                    new=new.name if new is not None else "",
                )
            )
            if new is None:
                continue
            m = replace(m, host_id=new.id)
        kept.append(m)
        if fee > 0:
            entries.append(
                LedgerEntry.transfer(
                    turn=state.turn,
                    entity_id=m.company_id,
                    memo="MVNO platform fee",
                    debit=COGS,
                    credit=CASH,
                    amount=fee,
                )
            )
    if tuple(kept) != scale.mvnos:
        state = state.evolve(scale=replace(scale, mvnos=tuple(kept)))
    return state, entries, logs
