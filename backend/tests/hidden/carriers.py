"""Carriers planted in the hidden-value harness's save (M71r-A, review 12 ruling 2): one instance
of every dataclass with a marked field that the late game would not hold on its own, and every
entity a save GET route needs for its path parameter. Each is built as its feature's tests
build it (named per carrier), so the month the base plays runs it as the game would.

Only the hidden fields' carriers and the routes' entities are planted; nothing here asserts a
feature's behaviour (each feature's own tests do)."""

from __future__ import annotations

from dataclasses import dataclass, replace

from tests.helpers import with_product
from tst.loader import LoadedData
from tst.sim.commodities.models import CommodityDeal
from tst.sim.equipment.models import Programme as LithoProgramme
from tst.sim.exploration.models import Project
from tst.sim.facilities.models import Facility
from tst.sim.family.transfers import give_shares
from tst.sim.finance.board import _add_seat
from tst.sim.finance.board_models import BoardAsk, BoardRequest, BoardState, BoardYear
from tst.sim.finance.captable import fd_shares
from tst.sim.finance.models import FundingRound, TermSheet
from tst.sim.markets_public.ipo import PUBLIC_HOLDERS, quarter_start
from tst.sim.markets_public.models import Analyst, Guidance, Listing, PublicCompany
from tst.sim.medical import data as md
from tst.sim.medical.models import Coverage, Design, Submission
from tst.sim.mining.models import Mine
from tst.sim.mna import formulas as mf
from tst.sim.mna import valuation
from tst.sim.mna.models import Deal, TargetFile
from tst.sim.pharma import data as pd
from tst.sim.pharma.models import Asset, Hta, Review
from tst.sim.pharma.models import Programme as PharmaProgramme
from tst.sim.power.models import Plant
from tst.sim.regulation.models import Case, Order
from tst.sim.rivals.strategy.archetypes import archetype_key
from tst.sim.rivals.strategy.models import RivalStrategy
from tst.sim.rng import RngFactory
from tst.sim.robotics.models import Zone
from tst.sim.state import GameState

REGION = "north_america"
TICKER = "COO"
LISTED_SHARE_PRICE = 4_200  # cents: the player's quoted price
# The deal in review closes far beyond the base month, so the save keeps it open (63.4).
REVIEW_MONTHS = 9


@dataclass(frozen=True, slots=True)
class Carried:
    """The planted entities' ids, for the routes' path parameters and the arms' selection."""

    product: int
    car: int
    service: int
    device: int
    plant: int
    mine: int
    contract: int
    sheet: int
    target: int  # the company in the player's deal under review
    filed: int  # the pharma programme in review
    private: int = 0  # a private company that has countered a bid (its file's counter)


def _take(state: GameState, kind: str) -> tuple[GameState, int]:
    n, ids = state.next_ids.take(kind)  # type: ignore[arg-type]
    return state.evolve(next_ids=ids), n


def _next(rows: tuple[object, ...]) -> int:
    """The next id of a table numbered by max(id) + 1."""
    return max((r.id for r in rows), default=0) + 1  # type: ignore[attr-defined]


def _product(
    state: GameState, category: str, name: str, root: bool = False
) -> tuple[GameState, int]:
    """A live player product (`tests.helpers.with_product`)."""
    pid = state.next_ids.product
    return with_product(state, category=category, name=name, prices={}, root=root), pid


def plant_carriers(
    state: GameState, loaded: LoadedData, rng: RngFactory, late: int
) -> tuple[GameState, Carried]:
    b, d = loaded.balance, loaded.game_data
    player = state.player.id

    # Products: the routes' {product_id} and {car_id}; a robotaxi service; a medical device.
    product = state.next_ids.product
    state = with_product(state, name="Pipeline")
    state, car = _product(state, b.vehicles.category, "Roadster")
    state, service = _product(state, b.robotics.mobility, "Ride")
    state, device = _product(state, "surgical_robotics", "Device")

    # The board (14.6): an investor and an independent director with votes (board meetings).
    for kind, firm in (("investor", "union_square"), ("independent", None)):
        state = _add_seat(state, player, kind, rng, b, d, round_id=None, firm=firm)  # type: ignore[arg-type]

    # Listed (25.2; tst/balance/m36.py `_listed`): the founder's shares and an equal float.
    outstanding = fd_shares(state, player)
    state = give_shares(state, player, outstanding, group=PUBLIC_HOLDERS)
    total = fd_shares(state, player)
    price = LISTED_SHARE_PRICE
    public = PublicCompany(
        player,
        late - 12,
        TICKER,
        False,
        price,
        price,
        0.12,
        round(price * total * 1.1),
        analysts=(Analyst(0, price + 600, "buy"), Analyst(1, price - 300, "hold")),
    )
    # The quarter ending this month, guided: its report opens January's earnings call (25.4).
    quarter = quarter_start(late)
    guided = Guidance(player, quarter, 60_000_000, 1_500, 58_000_000, 1_400, True)
    listing = Listing(
        company_id=player,
        bank="morgan_stanley",
        hired_turn=late - 18,
        status="listed",
        demand=1.3,
        shares_before=outstanding,
        new_shares=outstanding,
        price_cents=price,
        listed_turn=late - 12,
        ticker=TICKER,
    )
    state = state.evolve(
        public_companies=(*state.public_companies, public),
        listings=(*state.listings, listing),
        guidance=(*state.guidance, guided),
    )

    # M&A (63.4): diligence on Dell, and a bid for a smaller rival under review.
    dell = next(c.id for c in state.companies if c.name == "Dell")
    target = min(
        (c for c in state.rivals() if c.is_startup), key=lambda c: c.id, default=None
    ) or next(c for c in state.rivals() if c.id != dell)
    files = (
        TargetFile(
            player,
            dell,
            # looked at, no diligence: the problems drawn at the first look stay hidden until
            # diligence finishes (28.2; two months, so none is planted)
            problems=("customer_concentration",),
            board_bar=1.35,
            counter_cents=None,
        ),
    )
    # A private company's counter to an earlier bid (28.3): the talk opens from the counter as
    # it was said; the exact one is hidden.
    private = next(
        c.id
        for c in sorted(state.rivals(), key=lambda c: c.id)
        if c.id not in (dell, target.id) and not valuation.is_listed(state, c.id, d)
    )
    exact = 412_345_678_901
    files = (
        *files,
        TargetFile(
            player,
            private,
            problems=("tech_debt",),
            counter_cents=mf.shown_counter(exact),
            counter_exact=exact,
            rounds=1,
        ),
    )
    state, deal_id = _take(state, "deal")
    deal = Deal(
        deal_id,
        player,
        target.id,
        10**9,
        1.0,
        late - 2,
        status="review",
        close_turn=None,
        review_end_turn=late + REVIEW_MONTHS,
        blocked_draw=0.41,
        market="b2b_saas",
    )
    state = state.evolve(target_files=(*state.target_files, *files), deals=(*state.deals, deal))

    # Dell's strategy record as of last January's review (67.3): the records are stored only
    # at a review or a founding, and the base month is December (M71r-A).
    company = state.company(dell)
    key = archetype_key(state, company, d)
    assert key is not None
    st = state.rival_strategy
    record = RivalStrategy(
        dell, key, since_turn=late - 35, bad_years=1, reviewed_turn=late - 11, share=0.21
    )
    state = state.evolve(
        rival_strategy=replace(
            st,
            strategies=tuple(sorted((*st.strategies, record), key=lambda r: r.company_id)),
        )
    )

    # A term sheet on an open round (14.2).
    state, round_id = _take(state, "round")
    state, sheet = _take(state, "term_sheet")
    state = state.evolve(
        rounds=(
            *state.rounds,
            FundingRound(round_id, player, "a", "open", 2_000_000_000, late - 1, late + 3),
        ),
        term_sheets=(
            *state.term_sheets,
            TermSheet(
                sheet, round_id, "union_square", 8_000_000_000, 2_000_000_000, "offered",
                late - 1, late + 2,
            ),
        ),
    )  # fmt: skip

    # A commodity contract (M17; `contracts/{contract}/{contract_id}/quote`).
    contract = _next(state.commodity_deals)
    state = state.evolve(
        commodity_deals=(
            *state.commodity_deals,
            CommodityDeal(contract, player, "contract", "copper", late - 6, late + 18, 600.0,
                          9_000.0, 7_000.0, 11_000.0),
        )
    )  # fmt: skip

    # Exploration and a mine (34; tests/unit/test_m43r_conglomerate_capital.py).
    blocks = sorted(
        (g for g in state.geo_blocks if g.region == REGION and g.true_commodity is not None),
        key=lambda g: g.index,
    )
    permit, mined = blocks[0], blocks[1]
    pid = _next(state.projects)
    mine_pid = pid + 1
    projects = (
        Project(pid, player, REGION, permit.index, late - 30, late + 30, stage="permitting",
                commodity=permit.true_commodity, stage_start=late - 4, permit_start=late - 4,
                hidden_due_turn=late + 14),
        Project(mine_pid, player, REGION, mined.index, late - 60, late + 60, status="permitted",
                commodity=mined.true_commodity, permit_turn=late - 20),
    )  # fmt: skip
    state, fid = _take(state, "facility")
    quote = 900_000_000
    mine = Mine(
        id=fid, company_id=player, project_id=mine_pid, region=REGION, block=mined.index,
        commodity=mined.true_commodity or "copper", subtype="open_pit", level="definitive",
        capacity_t=50_000.0, design_grade=0.011, design_recovery=0.88, ordered_turn=late - 6,
        ready_turn=late + 18, estimate_cents=quote, hidden_overrun=0.18, hidden_ore_mt=310.0,
        hidden_grade=0.0093, hidden_recovery=0.84, capex_paid_cents=quote // 4,
    )  # fmt: skip
    facilities = [
        Facility(fid, player, "mine", REGION, 50_000.0, True, late - 6, late + 18, late + 18,
                 quote, 1.0, capex_paid_cents=quote // 4),
    ]  # fmt: skip

    # A power plant (46; its facility id is the route's {facility_id}).
    state, plant_id = _take(state, "facility")
    assert d.power is not None
    plant_type = d.power.plant_types[0].key
    facilities.append(
        Facility(plant_id, player, "plant", REGION, 100.0, True, late - 6, late + 18, late + 18,
                 400_000_000, 1.0)
    )  # fmt: skip
    state = state.evolve(
        projects=(*state.projects, *projects),
        mines=(*state.mines, mine),
        facilities=(*state.facilities, *facilities),
        plants=(*state.plants, Plant(plant_id, player, plant_type, 100.0, 400_000_000, late + 18,
                                     400_000_000 // 24)),
    )  # fmt: skip

    # A lithography programme (M33; tests/unit/test_m33_programme.py).
    state = state.evolve(
        programmes=(
            *state.programmes,
            LithoProgramme(player, "litho_1", 1, late - 6, 1.1, 14.0, 0.22, 0.47),
        )
    )

    # Pharma (55): a programme in trials, one filed (a review with an advisory committee, a
    # pending appraisal), and an asset offered for licence.
    reg = pd.regulators(d)[0]
    rev = pd.review_def(d, reg.key)
    trial = PharmaProgramme(
        id=1, company_id=player, name="PX-1", indication="thrombosis", area="cardiovascular",
        modality="small_molecule", stage="phase2", start_turn=late - 6, due_turn=late + 12,
        efficacy=0.61, safety=0.72,
    )  # fmt: skip
    filed = replace(
        trial, id=2, name="PX-2", stage="submission", status="ready", efficacy=0.66, safety=0.7,
        obs_n=3, obs_eff=0.6, obs_safety=0.7, filed_turn=late - 4,
    )  # fmt: skip
    review = Review(1, filed.id, reg.key, rev.application, late - 4, late + 8, adcom=True,
                    adcom_turn=late + 4)  # fmt: skip
    hta = Hta(filed.id, reg.region, late - 2, late + 7)
    asset = Asset(
        1,
        "BT-2601",
        "thrombosis",
        "cardiovascular",
        "biologic",
        "phase1",
        0.58,
        0.69,
        1,
        0.55,
        50_000_000,
        400_000_000,
        0.06,
        late - 1,
        late + 11,
    )
    state = state.evolve(
        pharma_programmes=(*state.pharma_programmes, trial, filed),
        pharma_reviews=(*state.pharma_reviews, review),
        pharma_hta=(*state.pharma_hta, hta),
        pharma_assets=(*state.pharma_assets, asset),
    )

    # A robotaxi zone applied for (51; tests/unit/test_m39_robotics.py).
    zone = Zone(1, service, player, "phoenix", "small", "applied", late - 2, decision_turn=late + 5)
    state = state.evolve(zones=(*state.zones, zone))

    # A medical device under review and a coverage request (50; tests/medical_helpers.py).
    sub = md.subcategory(d, "surgical_robotics")
    assert sub is not None
    use = sub.uses[0]
    route = md.route_for(state, use, md.FDA, late, d)
    state = state.evolve(
        med_designs=(*state.med_designs, Design(device, use.key)),
        med_submissions=(
            *state.med_submissions,
            # its more-information month (half way to the hidden due month) is after the
            # month the harness plays, whichever way the arm moves it
            Submission(1, player, device, md.FDA, route.key, late - 1, late + 30, True),
        ),
        med_coverage=(*state.med_coverage, Coverage(device, REGION, late - 2, due_turn=late + 6)),
    )

    # A competition case and a structural order under appeal (48; test_m34_regulation.py).
    case = Case(
        id=1, regulator="eu_commission", company_id=player, conduct="dominance",
        market="b2b_saas", opened_turn=late - 8, stage="objections", stage_turn=late - 2,
        due_turn=late + 6,
    )  # fmt: skip
    order = Order(
        id=1, company_id=player, regulator="us_doj_ftc", case_id=1, unit_kind="products",
        unit_id=product, product_ids=(product,), unit_label="Pipeline",
        ordered_turn=late - 6, deadline_turn=late + 12, status="appealing",
        appeal_until=late + 7, asked_turn=late - 5,
    )  # fmt: skip
    state = state.evolve(reg_cases=(*state.reg_cases, case), reg_orders=(*state.reg_orders, order))

    # M77 (71): the listed company's board year (its leniency), a request it has open (its
    # firmness), one settled, and an answer it gave.
    this_year = 2010 + late // 12
    state = state.evolve(
        board_room=BoardState(
            years=(BoardYear(player, this_year, late - 11, "margin", 0.2, "launch", 1.37, 0.4),),
            requests=(
                BoardRequest(
                    player, late - 14, "cut_burn", 0.71, 0.2, 10**8, 6, "refused", "", late - 13
                ),
                BoardRequest(player, late, "independent", 0.83, months=3),
            ),
            asks=(BoardAsk(player, late - 5, "deal", False, late + 1, "confidence is 41"),),
        )
    )

    return state, Carried(
        product=product,
        car=car,
        service=service,
        device=device,
        plant=plant_id,
        mine=fid,
        contract=contract,
        sheet=sheet,
        target=target.id,
        filed=filed.id,
        private=private,
    )
