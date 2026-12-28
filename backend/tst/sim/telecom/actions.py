"""The player's telecom actions (ADR-0014; docs/formulas.md 62.1-62.4). They take effect at once
and spend the actor's energy (`telecom.energy`). A line itself (mobile, fixed broadband, wholesale
or network equipment) is made with `create_product` and launched as any product; it sells only
where its company's networks and spectrum reach (tst.sim.telecom.services).

- **BuildTowers** (`build`): new macro sites in a region with radios of a generation from a vendor
  (or the group's own network-equipment line): capex = sites x (the site's civil works + the
  radios' price, tst.sim.telecom.equipment). Refused for a generation not yet commercial anywhere
  (6G before its seeded month) or a vendor a ban refuses there.
- **AddRadios** (`build`): a generation's radios on sites the company already has (at most its
  sites not yet carrying it): capex = sites x the radios' price.
- **BuildFibre** (`build`): thousands of homes passed in a region at the year's cost a home.
- **BuildCable** (`build`): a subsea cable of a capacity between two or three regions, `km` long:
  capex = km x the year's cost a km x (Tbps / `cable.ref_tbps`) ** `cable.tbps_exponent`.
- **BidSpectrum** (`bid`): register (or change, or with 0 blocks withdraw) a bid in an announced
  auction: blocks wanted and a limit a block. Refused in an area that assigns spectrum
  administratively.
- **ReplaceRadios** (`replace`): rip-and-replace: another vendor's radios on a record's sites, at
  the radios' price x `ban.swap_mult` (removing the old kit and re-integrating a live site); when
  they go live they count as replaced against its bans.
- **SetTelecomLine** (`setting`): a line's zero-rating and satellite partner.
- **StartMvno** and **EndMvno** (72.3, M78): sell a mobile line on a network owner's capacity in a
  region: a set-up cost, then a platform fee and a wholesale rate a customer (tst.sim.telecom.mvno).
- **LeaseCitySpectrum** (72.4, M78): a city's spectrum on a band from its licence holder, for a
  network in one city.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Final, Literal

from simcore.kernel import dmath
from simcore.kernel.money import exact

from tst.sim.actions.hiring import Outcome, acting_company, spend_energy
from tst.sim.calendar import format_turn
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import InsufficientCashError, TelecomRuleError
from tst.sim.facilities import goods, lifecycle
from tst.sim.facilities.compute import home_region_of
from tst.sim.facilities.models import Facility
from tst.sim.ledger import CASH, SPECTRUM, LedgerBalances, LedgerEntry, account_balance
from tst.sim.ledger import GENERAL_ADMIN as GENERAL
from tst.sim.log import LogItem, inbox_item
from tst.sim.scaleview.models import Mvno
from tst.sim.state import GameState, with_facility
from tst.sim.telecom import equipment as eq
from tst.sim.telecom import mvno
from tst.sim.telecom.config import BANDS, CITY_AREA, OWN_SUPPLIER, Band
from tst.sim.telecom.data import MILLION, MONTHS, THOUSAND, end_year_at, file, is_service
from tst.sim.telecom.models import (
    FibreNetwork,
    LineSetting,
    RadioNetwork,
    SpectrumLicence,
    SubseaCable,
)

MAX_CABLE_REGIONS: Final = 3  # tunable-exempt: a cable lands in two or three regions


@dataclass(frozen=True, slots=True)
class BuildTowers:
    actor_id: int
    region: str
    sites: int
    generation: str
    vendor: str
    city: str | None = None
    kind: Literal["build_towers"] = "build_towers"


@dataclass(frozen=True, slots=True)
class AddRadios:
    actor_id: int
    region: str
    sites: int
    generation: str
    vendor: str
    kind: Literal["add_radios"] = "add_radios"


@dataclass(frozen=True, slots=True)
class BuildFibre:
    actor_id: int
    region: str
    homes: int  # thousands of homes passed
    city: str | None = None
    kind: Literal["build_fibre"] = "build_fibre"


@dataclass(frozen=True, slots=True)
class BuildCable:
    actor_id: int
    name: str
    regions: tuple[str, ...]
    km: float
    tbps: int
    kind: Literal["build_cable"] = "build_cable"


@dataclass(frozen=True, slots=True)
class BidSpectrum:
    actor_id: int
    auction_id: int
    blocks: int
    limit_cents: int  # a block
    kind: Literal["bid_spectrum"] = "bid_spectrum"


@dataclass(frozen=True, slots=True)
class ReplaceRadios:
    actor_id: int
    facility_id: int
    vendor: str
    sites: int
    kind: Literal["replace_radios"] = "replace_radios"


@dataclass(frozen=True, slots=True)
class SetTelecomLine:
    actor_id: int
    product_id: int
    zero_rating: bool = False
    satellite_partner: bool = False
    kind: Literal["set_telecom_line"] = "set_telecom_line"


@dataclass(frozen=True, slots=True)
class StartMvno:
    actor_id: int
    region: str
    host_id: int
    kind: Literal["start_mvno"] = "start_mvno"


@dataclass(frozen=True, slots=True)
class EndMvno:
    actor_id: int
    region: str
    kind: Literal["end_mvno"] = "end_mvno"


@dataclass(frozen=True, slots=True)
class LeaseCitySpectrum:
    actor_id: int
    city: str
    band: Band
    kind: Literal["lease_city_spectrum"] = "lease_city_spectrum"


type TelecomAction = (
    BuildTowers
    | AddRadios
    | BuildFibre
    | BuildCable
    | BidSpectrum
    | ReplaceRadios
    | SetTelecomLine
    | StartMvno
    | EndMvno
    | LeaseCitySpectrum
)
ACTION_TYPES: Final[dict[str, type]] = {
    "build_towers": BuildTowers,
    "add_radios": AddRadios,
    "build_fibre": BuildFibre,
    "build_cable": BuildCable,
    "bid_spectrum": BidSpectrum,
    "replace_radios": ReplaceRadios,
    "set_telecom_line": SetTelecomLine,
    "start_mvno": StartMvno,
    "end_mvno": EndMvno,
    "lease_city_spectrum": LeaseCitySpectrum,
}


# --- Checks and orders ---------------------------------------------------------------------------


def generation_open(state: GameState, generation: str, data: GameData) -> bool:
    f = file(data)
    g = next((x for x in f.generations if x.key == generation), None)
    if g is None:
        return False
    first = g.first_turn if g.first_turn is not None else state.telecom.world.g6_turn
    return first is not None and state.turn >= first


def _check_vendor(
    state: GameState, company: int, region: str, vendor: str, balance: Balance, data: GameData
) -> None:
    if vendor == OWN_SUPPLIER:
        if eq.own_line(state, company, balance) is None:
            raise TelecomRuleError("own radios need one of your live network-equipment lines")
        return
    if file(data).vendor(vendor) is None:
        raise TelecomRuleError(f"unknown vendor {vendor!r}")
    ban = eq.refusing_ban(state, region, vendor, balance, data)
    if ban is not None:
        raise TelecomRuleError(f"{ban}: no new radios from this vendor in that region")


def _order(
    state: GameState,
    company: int,
    kind: str,
    region: str,
    capacity: int,
    capex: Fraction | int,
    city: str | None,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> tuple[GameState, Facility, int, int]:
    if region not in data.region_keys:
        raise TelecomRuleError(f"unknown region {region!r}")
    k = balance.facility.kinds[kind]
    sizes = k.sizes or balance.facility.sizes
    if capacity not in sizes:
        raise TelecomRuleError(
            f"{k.label.lower()} come in {', '.join(f'{s:,}' for s in sizes)} {k.unit}"
        )
    if city is not None and (not data.has_city(city) or data.city(city).region != region):
        raise TelecomRuleError(f"{city!r} is not a city in that region")
    q = lifecycle.quote(state, company, kind, region, capacity, balance, data, None)
    total = max(1, round(Fraction(capex)))  # rational throughout the quote (M57r-A)
    monthly = max(1, round(exact(total) / exact(k.build_months)))
    if account_balance(balances, company, CASH) < monthly:
        raise InsufficientCashError(f"the first capex payment needs {monthly} cents")
    state, facility = lifecycle.order_build(
        state, company, replace(q, capex_cents=total, monthly_capex_cents=monthly)
    )
    if city is not None:
        facility = replace(facility, city=city)
        state = with_facility(state, facility)
    return state, facility, total, k.build_months


def _log(
    state: GameState,
    company: int,
    facility: Facility,
    units: str,
    what: str,
    capex: int,
    months: int,
    balance: Balance,
    data: GameData,
) -> LogItem:
    return inbox_item(
        state.turn,
        company,
        "telecom_ordered",
        facility=lifecycle.facility_name(facility, balance, data),
        units=units,
        region=data.region(facility.region).label,
        what=what,
        capex_cents=capex,
        months=months,
        ready=format_turn(facility.ready_turn),
    )


def build_towers(
    state: GameState,
    action: BuildTowers,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    company = acting_company(state, action.actor_id)
    if not generation_open(state, action.generation, data):
        raise TelecomRuleError("that generation is not commercial yet")
    _check_vendor(state, company, action.region, action.vendor, balance, data)
    state = spend_energy(
        state, action.actor_id, "build_towers", balance, cost=balance.telecom.energy["build"]
    )
    radio = eq.radio_exact(state, company, action.generation, action.vendor, balance, data)
    capex = action.sites * (eq.civil_exact(state, data) + radio)
    state, f, total, months = _order(
        state,
        company,
        balance.telecom.tower_kind,
        action.region,
        action.sites,
        capex,
        action.city,
        balance,
        data,
        balances,
    )
    rec = RadioNetwork(f.id, company, action.region, action.generation, action.vendor)
    state = state.evolve(telecom=replace(state.telecom, radios=(*state.telecom.radios, rec)))
    g = file(data).generation(action.generation).label
    return Outcome(
        state,
        (),
        (
            _log(
                state,
                company,
                f,
                f"{action.sites:,} sites",
                f"{g} radios",
                total,
                months,
                balance,
                data,
            ),
        ),
    )


def _sites_and_radios(
    state: GameState, company: int, region: str, generation: str
) -> tuple[int, int]:
    """(sites the company has or is building, of them with the generation's radios ordered)."""
    sites = radios = 0
    for r in state.telecom.radios:
        if r.company_id != company or r.region != region:
            continue
        f = state.facility(r.facility_id)
        n = f.capacity if f is not None and f.status != "closed" else 0
        if not r.overlay:
            sites += n
        if r.generation == generation and r.replaces_facility_id is None:
            radios += n
    return sites, radios


def add_radios(
    state: GameState, action: AddRadios, balance: Balance, data: GameData, balances: LedgerBalances
) -> Outcome:
    company = acting_company(state, action.actor_id)
    if not generation_open(state, action.generation, data):
        raise TelecomRuleError("that generation is not commercial yet")
    _check_vendor(state, company, action.region, action.vendor, balance, data)
    sites, radios = _sites_and_radios(state, company, action.region, action.generation)
    if radios + action.sites > sites:
        raise TelecomRuleError(
            f"you have {max(0, sites - radios):,} sites without that generation's radios there"
        )
    state = spend_energy(
        state, action.actor_id, "add_radios", balance, cost=balance.telecom.energy["build"]
    )
    capex = action.sites * eq.radio_exact(
        state, company, action.generation, action.vendor, balance, data
    )
    state, f, total, months = _order(
        state,
        company,
        balance.telecom.radio_kind,
        action.region,
        action.sites,
        capex,
        None,
        balance,
        data,
        balances,
    )
    rec = RadioNetwork(f.id, company, action.region, action.generation, action.vendor, overlay=True)
    state = state.evolve(telecom=replace(state.telecom, radios=(*state.telecom.radios, rec)))
    g = file(data).generation(action.generation).label
    return Outcome(
        state,
        (),
        (
            _log(
                state,
                company,
                f,
                f"{action.sites:,} sites",
                f"{g} radios",
                total,
                months,
                balance,
                data,
            ),
        ),
    )


def build_fibre(
    state: GameState, action: BuildFibre, balance: Balance, data: GameData, balances: LedgerBalances
) -> Outcome:
    company = acting_company(state, action.actor_id)
    state = spend_energy(
        state, action.actor_id, "build_fibre", balance, cost=balance.telecom.energy["build"]
    )
    index = goods.current(state, "equipment", data).index
    home = file(data).fibre_home_at(end_year_at(state.turn))
    capex = action.homes * THOUSAND * exact(home) * exact(index)
    state, f, total, months = _order(
        state,
        company,
        balance.telecom.fibre_kind,
        action.region,
        action.homes,
        capex,
        action.city,
        balance,
        data,
        balances,
    )
    rec = FibreNetwork(f.id, company, action.region)
    state = state.evolve(telecom=replace(state.telecom, fibres=(*state.telecom.fibres, rec)))
    return Outcome(
        state,
        (),
        (
            _log(
                state,
                company,
                f,
                f"{action.homes:,} thousand homes passed",
                "fibre",
                total,
                months,
                balance,
                data,
            ),
        ),
    )


def build_cable(
    state: GameState, action: BuildCable, balance: Balance, data: GameData, balances: LedgerBalances
) -> Outcome:
    company = acting_company(state, action.actor_id)
    regions = tuple(dict.fromkeys(action.regions))
    if not 2 <= len(regions) <= MAX_CABLE_REGIONS:  # tunable-exempt: two or three landings
        raise TelecomRuleError("a cable lands in two or three regions")
    if bad := [r for r in regions if r not in data.region_keys]:
        raise TelecomRuleError(f"unknown regions {bad}")
    cb = balance.telecom.cable
    if not cb.km.lo <= action.km <= cb.km.hi:
        raise TelecomRuleError(f"a cable is {cb.km.lo:,.0f}-{cb.km.hi:,.0f} km")
    if not action.name.strip():
        raise TelecomRuleError("name the cable")
    state = spend_energy(
        state, action.actor_id, "build_cable", balance, cost=balance.telecom.energy["build"]
    )
    index = goods.current(state, "equipment", data).index
    per_km = file(data).cable_km_at(end_year_at(state.turn))
    capex = (
        exact(action.km)
        * exact(per_km)
        * exact(index)
        * exact(float(dmath.pow(action.tbps / cb.ref_tbps, cb.tbps_exponent)))
    )
    state, f, total, months = _order(
        state,
        company,
        balance.telecom.cable_kind,
        regions[0],
        action.tbps,
        capex,
        None,
        balance,
        data,
        balances,
    )
    rec = SubseaCable(f.id, company, action.name.strip(), regions, float(action.km))
    state = state.evolve(telecom=replace(state.telecom, cables=(*state.telecom.cables, rec)))
    return Outcome(
        state,
        (),
        (
            _log(
                state,
                company,
                f,
                f"{action.tbps:,} Tbps",
                f"{action.km:,.0f} km to {', '.join(data.region(r).label for r in regions[1:])}",
                total,
                months,
                balance,
                data,
            ),
        ),
    )


def bid_spectrum(
    state: GameState,
    action: BidSpectrum,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    company = acting_company(state, action.actor_id)
    a = state.telecom.auction(action.auction_id)
    if a is None or a.status != "announced" or state.turn >= a.turn:
        raise TelecomRuleError("bid in an announced auction before its month")
    area = file(data).region(a.region).area(a.area)
    if area is None or area.method != "auction":
        raise TelecomRuleError("that area assigns spectrum administratively")
    if a.bid_company_id is not None and a.bid_company_id != company:
        raise TelecomRuleError("another of your companies has registered in this auction")
    if action.blocks < 0 or action.blocks > a.blocks:
        raise TelecomRuleError(f"bid for 0-{a.blocks} blocks")
    if action.blocks > 0 and action.limit_cents < a.reserve_cents:
        raise TelecomRuleError("the limit must be at least the reserve")
    state = spend_energy(
        state, action.actor_id, "bid_spectrum", balance, cost=balance.telecom.energy["bid"]
    )
    if action.blocks == 0:
        b = replace(a, bid_company_id=None, bid_blocks=0, bid_limit_cents=0)
    else:
        b = replace(
            a, bid_company_id=company, bid_blocks=action.blocks, bid_limit_cents=action.limit_cents
        )
    auctions = tuple(b if x.id == a.id else x for x in state.telecom.auctions)
    return Outcome(state.evolve(telecom=replace(state.telecom, auctions=auctions)))


def replace_radios(
    state: GameState,
    action: ReplaceRadios,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    company = acting_company(state, action.actor_id)
    old = state.telecom.radio(action.facility_id)
    if old is None or old.company_id != company:
        raise TelecomRuleError("choose one of your radio networks")
    if action.vendor == old.vendor:
        raise TelecomRuleError("replace with another vendor's radios")
    _check_vendor(state, company, old.region, action.vendor, balance, data)
    f = state.facility(old.facility_id)
    pending = sum(
        ((x := state.facility(r.facility_id)) is not None and x.capacity) or 0
        for r in state.telecom.radios
        if r.replaces_facility_id == old.facility_id
    )
    left = (f.capacity if f is not None else 0) - old.replaced - pending
    if action.sites > left:
        raise TelecomRuleError(f"{max(0, left):,} of its sites are left to replace")
    state = spend_energy(
        state, action.actor_id, "replace_radios", balance, cost=balance.telecom.energy["replace"]
    )
    radio = eq.radio_exact(state, company, old.generation, action.vendor, balance, data)
    capex = action.sites * radio * exact(balance.telecom.ban.swap_mult)  # removal, integration
    state, nf, total, months = _order(
        state,
        company,
        balance.telecom.radio_kind,
        old.region,
        action.sites,
        capex,
        None,
        balance,
        data,
        balances,
    )
    rec = RadioNetwork(
        nf.id,
        company,
        old.region,
        old.generation,
        action.vendor,
        overlay=True,
        replaces_facility_id=old.facility_id,
    )
    state = state.evolve(telecom=replace(state.telecom, radios=(*state.telecom.radios, rec)))
    return Outcome(
        state,
        (),
        (
            _log(
                state,
                company,
                nf,
                f"{action.sites:,} sites",
                "replacement radios",
                total,
                months,
                balance,
                data,
            ),
        ),
    )


def set_line(state: GameState, action: SetTelecomLine, balance: Balance, data: GameData) -> Outcome:
    company = acting_company(state, action.actor_id)
    p = state.product(action.product_id)
    if p is None or p.company_id != company or not is_service(p, balance):
        raise TelecomRuleError("choose one of your mobile, broadband or wholesale lines")
    if action.zero_rating and p.category != balance.telecom.mobile:
        raise TelecomRuleError("only a mobile line can zero-rate")
    if action.satellite_partner and p.category != balance.telecom.mobile:
        raise TelecomRuleError("only a mobile line takes a satellite partner")
    state = spend_energy(
        state, action.actor_id, "set_telecom_line", balance, cost=balance.telecom.energy["setting"]
    )
    rest = tuple(s for s in state.telecom.settings if s.product_id != p.id)
    new = LineSetting(p.id, action.zero_rating, action.satellite_partner)
    settings = tuple(sorted((*rest, new), key=lambda s: s.product_id))
    return Outcome(state.evolve(telecom=replace(state.telecom, settings=settings)))


def start_mvno(
    state: GameState, action: StartMvno, balance: Balance, data: GameData, balances: LedgerBalances
) -> Outcome:
    company = acting_company(state, action.actor_id)
    if action.region not in data.region_keys:
        raise TelecomRuleError(f"unknown region {action.region!r}")
    if not any(
        p.category == balance.telecom.mobile and p.status != "retired"
        for p in state.company_products(company)
    ):
        raise TelecomRuleError("an MVNO needs a mobile line of yours to sell: create one first")
    if state.scale.mvno(company, action.region) is not None:
        raise TelecomRuleError("you already sell on another operator's network there")
    home = home_region_of(state, balance, data)
    if action.host_id not in {c for c, _ in mvno.hosts(state, action.region, home, balance, data)}:
        raise TelecomRuleError("choose an operator that sells mobile in that region")
    mb = balance.scaleview.mvno
    if account_balance(balances, company, CASH) < mb.setup_cents:
        raise InsufficientCashError(f"an MVNO's set-up needs {mb.setup_cents} cents")
    state = spend_energy(state, action.actor_id, "start_mvno", balance, cost=mb.energy)
    agreement = Mvno(company, action.region, action.host_id, state.turn)
    mvnos = tuple(sorted((*state.scale.mvnos, agreement), key=lambda m: (m.company_id, m.region)))
    state = state.evolve(scale=replace(state.scale, mvnos=mvnos))
    host = state.company(action.host_id).name
    entries = (
        (
            LedgerEntry.transfer(
                turn=state.turn,
                entity_id=company,
                memo=f"MVNO set-up with {host}",
                debit=GENERAL,
                credit=CASH,
                amount=mb.setup_cents,
            ),
        )
        if mb.setup_cents > 0
        else ()
    )
    rate = file(data).wholesale_share_at(action.region, end_year_at(state.turn))
    log = inbox_item(
        state.turn,
        company,
        "mvno_started",
        host=host,
        region=data.region(action.region).label,
        rate=f"{rate:.0%}",
        setup_cents=mb.setup_cents,
        monthly_cents=mb.monthly_cents,
    )
    return Outcome(state, entries, (log,))


def end_mvno(state: GameState, action: EndMvno, balance: Balance, data: GameData) -> Outcome:
    company = acting_company(state, action.actor_id)
    gone = state.scale.mvno(company, action.region)
    if gone is None:
        raise TelecomRuleError("you have no MVNO agreement there")
    state = spend_energy(
        state, action.actor_id, "end_mvno", balance, cost=balance.scaleview.mvno.energy
    )
    mvnos = tuple(m for m in state.scale.mvnos if m != gone)
    return Outcome(state.evolve(scale=replace(state.scale, mvnos=mvnos)))


def city_lease_cents(
    state: GameState, city: str, band: Band, balance: Balance, data: GameData
) -> int:
    """A city's spectrum lease (72.4): a seeded auction's reserve a MHz a person x `city.mhz` x the
    city's people at the game's scale x `city.price_mult`."""
    f = file(data)
    town = f.city(city)
    if town is None:
        raise TelecomRuleError(f"no spectrum is leased in {city!r}")
    cb = balance.scaleview.city
    subscriptions = f.region(data.city(city).region).mobile_at(end_year_at(state.turn))
    return max(
        1,
        round(
            exact(balance.telecom.auction.seeded_reserve_cents_mhz_pop[band])
            * exact(cb.mhz)
            * exact(subscriptions)
            * MILLION
            * exact(town.share)
            * exact(balance.telecom.scale)
            * exact(cb.price_mult)
        ),
    )


def lease_problem(
    state: GameState, company: int, city: str, band: str, balance: Balance, data: GameData
) -> str | None:
    """Why a city's spectrum can't be leased on a band, or None."""
    f = file(data)
    town = f.city(city)
    if town is None or not data.has_city(city):
        return "no spectrum is leased in that city"
    region = data.city(city).region
    area = f.region(region).area(town.area)
    if area is None or area.method != "auction":
        return "that area assigns spectrum administratively"
    held = {x.area for x in state.telecom.licences_of(company, region) if x.band == band}
    if town.area in held:
        return f"your {area.label} licence already covers the city on that band"
    if CITY_AREA + city in held:
        return "you already lease that band in the city"
    return None


def lease_city_spectrum(
    state: GameState,
    action: LeaseCitySpectrum,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    company = acting_company(state, action.actor_id)
    if action.band not in BANDS:
        raise TelecomRuleError(f"unknown band {action.band!r}")
    problem = lease_problem(state, company, action.city, action.band, balance, data)
    if problem is not None:
        raise TelecomRuleError(problem)
    price = city_lease_cents(state, action.city, action.band, balance, data)
    if account_balance(balances, company, CASH) < price:
        raise InsufficientCashError(f"that lease needs {price} cents")
    state = spend_energy(
        state,
        action.actor_id,
        "lease_city_spectrum",
        balance,
        cost=balance.telecom.energy["bid"],
    )
    cb = balance.scaleview.city
    city = data.city(action.city)
    lic = SpectrumLicence(
        id=state.telecom.next_licence_id(),
        company_id=company,
        region=city.region,
        area=CITY_AREA + action.city,
        band=action.band,
        mhz=cb.mhz,
        auction_id=0,
        paid_cents=price,
        turn=state.turn,
        expires_turn=state.turn + cb.term_years * MONTHS,
    )
    t = state.telecom
    state = state.evolve(telecom=replace(t, licences=(*t.licences, lic)))
    entry = LedgerEntry.transfer(
        turn=state.turn,
        entity_id=company,
        memo=f"Spectrum lease: {city.label}",
        debit=SPECTRUM,
        credit=CASH,
        amount=price,
    )
    log = inbox_item(
        state.turn,
        company,
        "city_spectrum_leased",
        city=city.label,
        band=action.band,
        mhz=f"{cb.mhz:g}",
        price_cents=price,
        years=str(cb.term_years),
    )
    return Outcome(state, (entry,), (log,))


def apply_telecom(
    state: GameState,
    action: TelecomAction,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> Outcome:
    if data.telecom is None:
        raise TelecomRuleError("this game has no telecom markets")
    match action:
        case BuildTowers():
            return build_towers(state, action, balance, data, balances)
        case AddRadios():
            return add_radios(state, action, balance, data, balances)
        case BuildFibre():
            return build_fibre(state, action, balance, data, balances)
        case BuildCable():
            return build_cable(state, action, balance, data, balances)
        case BidSpectrum():
            return bid_spectrum(state, action, balance, data, balances)
        case ReplaceRadios():
            return replace_radios(state, action, balance, data, balances)
        case SetTelecomLine():
            return set_line(state, action, balance, data)
        case StartMvno():
            return start_mvno(state, action, balance, data, balances)
        case EndMvno():
            return end_mvno(state, action, balance, data)
        case LeaseCitySpectrum():
            return lease_city_spectrum(state, action, balance, data, balances)
