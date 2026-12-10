"""Geology at game start (docs/formulas.md 34.1): blocks, their hidden deposits, the ore body's
drill positions, and suppliers' starting licences.

Every block draws the same fixed list of numbers on stream `geology` (turn 0, key
(text_key(region key), block index); M67r-A: was the region's index in regions.yaml) whether or
not it holds a deposit, so appending a commodity or a region to the data never changes another
block (ADR-0013)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from simcore.kernel import dmath

from tst.sim.data_models import Balance, GameData
from tst.sim.exploration.config import GeologyFile
from tst.sim.exploration.draws import GEOLOGY_TURN, geology_draws
from tst.sim.exploration.m17 import buyers_of
from tst.sim.exploration.models import GeoBlock, SupplierLicence
from tst.sim.rng import RngFactory, text_key
from tst.sim.state import GameState

CELLS_TAG = 1  # key (region, block, 1): the ore body's drill positions
SIGNAL_TAG = 2  # key (region, block, 2): the suppliers' view of a block (34.4)


def _pick(weights: dict[str, float], u: float) -> str:
    total = sum(weights.values())
    acc = 0.0
    for key, w in weights.items():
        acc += w / total
        if u < acc:
            return key
    return next(reversed(weights))


def draw_block(
    gen: np.random.Generator, region: str, index: int, geo: GeologyFile, balance: Balance
) -> GeoBlock:
    """One block (34.1): at most one deposit, of commodity c with chance prospectivity x
    deposit_rate (one uniform picks it), then its type, tonnage, grade, recovery, depth,
    distance to infrastructure, permitting difficulty and community sensitivity."""
    gb = balance.geology
    ground = geo.regions[region]
    draws = gen.random(5)  # tunable-exempt: five uniforms a block
    u_dep, u_kind, u_rec, u_depth, u_infra = (float(x) for x in draws)
    z_t, z_g, z_diff, z_sens = (float(x) for x in gen.standard_normal(4))  # tunable-exempt: draws
    lo, hi = gb.depth_m
    depth = lo + (hi - lo) * u_depth
    ilo, ihi = gb.infra_km
    infra = dmath.exp(dmath.log(ilo) + (dmath.log(ihi) - dmath.log(ilo)) * u_infra)
    difficulty = dmath.exp(gb.difficulty_sd * z_diff)
    sensitivity = min(1.0, max(0.0, ground.sensitivity + gb.sensitivity_sd * z_sens))
    block = GeoBlock(
        region=region,
        index=index,
        depth_m=depth,
        true_infra_km=infra,
        true_difficulty=difficulty,
        true_sensitivity=sensitivity,
    )
    acc = 0.0
    for c in geo.commodities:
        p = ground.prospectivity[c.key]
        # money-exact: ratio: a score, share or weight, not money
        acc += p * gb.deposit_rate
        if u_dep < acc:
            lift = 1 - gb.size_lift / 2 + gb.size_lift * p
            rlo, rhi = c.recovery
            return replace(
                block,
                true_commodity=c.key,
                true_kind=_pick(geo.kinds_of(region, c.key), u_kind),
                true_tonnage_mt=c.tonnage_median_mt * lift * dmath.exp(c.tonnage_sd * z_t),
                true_grade=min(
                    gb.max_grade,
                    c.grade_median * gb.grade_scale * lift * dmath.exp(c.grade_sd * z_g),
                ),
                true_recovery=rlo + (rhi - rlo) * u_rec,
            )
    return block


def generate_blocks(rng: RngFactory, balance: Balance, data: GameData) -> tuple[GeoBlock, ...]:
    geo = data.geology
    if geo is None:
        return ()
    out = []
    for region in data.region_keys:
        r = text_key(region)  # M67r-A (F42): the region's key, never its position
        for b in range(balance.geology.blocks_per_region):
            gen = geology_draws(rng, r, b)
            out.append(draw_block(gen, region, b, geo, balance))
    return tuple(sorted(out, key=lambda b: (b.region, b.index)))  # the database's order


def cell_deviations(rng: RngFactory, region_key: int, block: int, cells: int) -> tuple[float, ...]:
    """The ore body's drill positions (34.2, M18 decision): standard normal deviations of each
    position's log grade from the deposit's, re-centred and re-scaled so their mean is exactly
    0 and their sd exactly 1. The deposit's true grade is then the geometric mean of its
    positions, which the running mean of distinct holes converges to. `region_key` is
    text_key(the region's key) (M67r-A: was its regions.yaml index)."""
    z = geology_draws(rng, region_key, block, CELLS_TAG).standard_normal(cells)
    z = z - z.mean()
    sd = float(z.std())
    return tuple(float(x) / sd for x in z) if sd > 0 else tuple(0.0 for _ in z)


def supplier_licences(
    rng: RngFactory, blocks: tuple[GeoBlock, ...], balance: Balance, data: GameData
) -> tuple[SupplierLicence, ...]:
    """34.4: in each region, for each commodity some supplier produces, its suppliers in turn
    licence the `supplier_blocks` free blocks with the highest signal: what a desk study at a
    range factor of 1 would score, never the truth itself (so a held block says no more than a
    desk study would)."""
    geo, db = data.geology, balance.exploration.desk
    if geo is None or balance.geology.supplier_blocks == 0:
        return ()
    out: list[SupplierLicence] = []
    held: set[tuple[str, int]] = set()
    for region in data.region_keys:
        r = text_key(region)  # M67r-A (F42): the region's key, never its position
        mine = [b for b in blocks if b.region == region]
        noise = {
            b.index: geology_draws(rng, r, b.index, SIGNAL_TAG).standard_normal(
                len(geo.commodities)
            )
            for b in mine
        }
        for c, commodity in enumerate(geo.commodities):
            own = sorted(  # its suppliers, those based in the region first
                (
                    s
                    for s in buyers_of(data, commodity.key, GEOLOGY_TURN)
                    if commodity.key in s.goods
                ),
                key=lambda s: s.region != region,
            )
            if not own:
                continue
            scored = sorted(
                (
                    -(
                        (db.signal if b.true_commodity == commodity.key else 0.0)
                        + db.noise_sd * float(noise[b.index][c])
                    ),
                    b.index,
                )
                for b in mine
                if (region, b.index) not in held
            )
            for n, (_, index) in enumerate(scored[: balance.geology.supplier_blocks]):
                s = own[(r + n) % len(own)]
                held.add((region, index))
                out.append(SupplierLicence(region, index, s.key, s.name))
    return tuple(sorted(out, key=lambda x: (x.region, x.block)))  # the database's order


def with_geology(state: GameState, rng: RngFactory, balance: Balance, data: GameData) -> GameState:
    """A new game's geology (any start: campaign, Sandbox or scenario)."""
    blocks = generate_blocks(rng, balance, data)
    return state.evolve(
        geo_blocks=blocks, supplier_licences=supplier_licences(rng, blocks, balance, data)
    )


def block_of(state: GameState, region: str, index: int) -> GeoBlock | None:
    for b in state.geo_blocks:
        if b.region == region and b.index == index:
            return b
    return None
