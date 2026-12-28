"""One way in to every scale preview (docs/formulas.md 72.2, M78): a capital-heavy order as the
order screens describe it, checked, and the project its industry's module makes of it.

A preview only reads the state: it places no order, draws no random number and posts nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, cast, get_args

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import ScalePreviewError
from tst.sim.pharma.config import Modality
from tst.sim.pharma.data import file as pharma_file
from tst.sim.pharma.demand import KINDS
from tst.sim.scaleview import bank, pharma, plants, space, telecom
from tst.sim.scaleview.preview import Project, ScalePreview, preview
from tst.sim.space.actions import PlanConstellation
from tst.sim.space.config import REUSE_LEVELS, ReuseLevel
from tst.sim.state import GameState
from tst.sim.telecom import actions as ta
from tst.sim.telecom.config import BANDS, Band
from tst.sim.vehicles.config import CHEMISTRIES

type OrderKind = Literal[
    "spectrum",
    "towers",
    "radios",
    "city",
    "mvno",
    "fibre",
    "cable",
    "partner_bank",
    "charter",
    "fab",
    "refinery",
    "power_plant",
    "cell_plant",
    "vehicle_plant",
    "assembly",
    "data_centre",
    "depot",
    "drug_plant",
    "programme",
    "launch_vehicle",
    "constellation",
]
ORDER_KINDS: tuple[str, ...] = get_args(OrderKind.__value__)


@dataclass(frozen=True, slots=True)
class Order:
    """An order as its screen has it. Each kind reads its own fields; `size` is the order's size
    in its kind's unit (sites, thousands of homes, starts a month, MW, pads)."""

    kind: OrderKind
    region: str | None = None
    regions: tuple[str, ...] = ()
    city: str | None = None
    country: str | None = None
    size: float = 0
    # telecom
    auction_id: int | None = None
    blocks: int = 0
    limit_cents: int = 0
    host_id: int | None = None
    band: str | None = None
    generation: str | None = None
    vendor: str | None = None
    km: float = 0
    # what is made: a node, a recipe, a plant type, a chemistry, a category, an indication
    what: str | None = None
    duv: bool = False
    own_tools: bool = False
    prepay: bool = False
    on_site: bool = False
    modality: str = "small_molecule"
    ai: bool = False
    programme_id: int | None = None
    # space
    product_id: int | None = None
    payload_kg: float = 0
    reuse: str = "expendable"
    constellation_kind: str = "broadband"
    shells: int = 1
    mass_kg: float = 0
    life_months: int = 0
    build_per_month: int = 0
    launches_per_month: int = 0
    vehicle_product_id: int | None = None
    d2d: bool = False
    insured: bool = True


def _need[T](value: T | None, name: str) -> T:
    if value is None:
        raise ScalePreviewError(f"choose a {name} first")
    return value


def _one_of(value: str | None, name: str, known: tuple[str, ...]) -> str:
    chosen = _need(value, name)
    if chosen not in known:
        raise ScalePreviewError(f"unknown {name}: {chosen}")
    return chosen


def project(
    state: GameState, company: int, order: Order, balance: Balance, data: GameData
) -> Project:
    """The order's project, from its industry's module."""
    b, d = balance, data
    founder = state.founder_of(company)
    if founder is None:
        raise ScalePreviewError("only the founder places orders")
    actor = founder.id
    size = int(order.size)

    def region() -> str:
        return _one_of(order.region, "region", tuple(d.region_keys))

    def sized() -> int:
        if size <= 0:
            raise ScalePreviewError("choose a size first")
        return size

    def city() -> str:
        return _one_of(order.city, "city", tuple(c.key for c in d.cities))

    match order.kind:
        case "spectrum":
            auction = _need(order.auction_id, "licence")
            return telecom.spectrum_bid(
                state, company, auction, order.blocks, order.limit_cents, b, d
            )
        case "towers":
            build = ta.BuildTowers(
                actor,
                region(),
                sized(),
                _need(order.generation, "generation"),
                _need(order.vendor, "vendor"),
                city() if order.city else None,
            )
            return telecom.towers(state, build, company, b, d)
        case "radios":
            add = ta.AddRadios(
                actor,
                region(),
                sized(),
                _need(order.generation, "generation"),
                _need(order.vendor, "vendor"),
            )
            return telecom.towers(state, add, company, b, d)
        case "city":
            band = cast(Band, _one_of(order.band, "band", BANDS))
            return telecom.city(state, company, city(), band, b, d)
        case "mvno":
            return telecom.start_mvno(state, company, region(), _need(order.host_id, "host"), b, d)
        case "fibre":
            fibre = ta.BuildFibre(actor, region(), sized(), city() if order.city else None)
            return telecom.fibre(state, fibre, company, b, d)
        case "cable":
            for r in order.regions:
                _one_of(r, "region", tuple(d.region_keys))
            cable = ta.BuildCable(actor, "The cable", order.regions, order.km, sized())
            return telecom.cable(state, cable, company, b, d)
        case "partner_bank":
            return bank.partner(state, company, region(), b, d)
        case "charter":
            return bank.charter(state, company, region(), b, d)
        case "fab":
            return plants.fab(
                state,
                company,
                _need(order.what, "process"),
                region(),
                sized(),
                b,
                d,
                duv=order.duv,
                country=order.country,
                own_tools=order.own_tools,
                prepay=order.prepay,
            )
        case "refinery":
            recipe = _one_of(order.what, "recipe", tuple(b.refining.recipes))
            return plants.refinery(state, company, recipe, region(), sized(), b, d)
        case "power_plant":
            types = tuple(t.key for t in d.power.plant_types) if d.power else ()
            key = _one_of(order.what, "plant type", types)
            if order.size <= 0:
                raise ScalePreviewError("choose a size first")
            return plants.power_plant(
                state, company, key, order.size, region(), b, d, order.on_site
            )
        case "cell_plant":
            chemistry = _one_of(order.what, "chemistry", CHEMISTRIES)
            return plants.cell_plant(state, company, chemistry, region(), sized(), b, d)
        case "vehicle_plant":
            return plants.vehicle_plant(state, company, region(), sized(), b, d)
        case "assembly":
            category = _one_of(order.what, "product category", tuple(b.hardware.bom))
            where = d.city(city()).region
            return plants.assembly(state, company, category, where, sized(), b, d)
        case "data_centre":
            kind = _one_of(order.what, "data centre", tuple(b.facility.kinds))
            return plants.data_centre(state, company, kind, region(), sized(), b, d)
        case "depot":
            return plants.depot(state, company, city(), sized(), b, d)
        case "drug_plant":
            plant = _one_of(order.what, "plant", tuple(p.kind for p in pharma_file(d).plants))
            return plants.drug_plant(state, company, plant, b, d)
        case "programme":
            return pharma.programme(
                state,
                company,
                b,
                d,
                indication=order.what,
                modality=cast(Modality, _one_of(order.modality, "modality", tuple(KINDS))),
                ai=order.ai,
                programme_id=order.programme_id,
            )
        case "launch_vehicle":
            return space.launch_vehicle(
                state,
                company,
                order.payload_kg,
                cast(ReuseLevel, _one_of(order.reuse, "reuse", REUSE_LEVELS)),
                region(),
                sized(),
                b,
                d,
            )
        case "constellation":
            plan = PlanConstellation(
                actor,
                "The constellation",
                order.constellation_kind,
                _need(order.product_id, "product"),
                order.shells,
                order.mass_kg,
                order.life_months,
                order.build_per_month,
                order.launches_per_month,
                order.vehicle_product_id,
                order.d2d,
                order.insured,
            )
            return space.constellation(state, plan, b, d)


def scale_preview(
    state: GameState, company: int, order: Order, cash: int, balance: Balance, data: GameData
) -> ScalePreview:
    """What the player reads before the order (72.2)."""
    return preview(
        project(state, company, order, balance, data), state, company, cash, balance, data
    )
