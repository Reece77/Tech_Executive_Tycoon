"""Incumbents founded after a game's start arrive in their founding month (M72, ruling 7).

A new game has only the incumbents.yaml companies founded by its first month
(`initial_market(founded_only=True)`). Each later one is founded at the start of its month
(`IncumbentCompany.founded`), as a rival: its company, its products then on sale (with no
customers before 2010, and with its share of the market, as a 2010 game has it, from 2010),
its personality, key people and workforce pools sized from that revenue (15.1), its opening
cash, and each system's opening capital for it (cars, robots, drugs, launchers, networks,
payments, media), as a new game gives a company that exists at its start. Its company,
product and key-people ids are its data position's, as at a new game (ADR-0013 amendment, M12a),
so they are the same whatever happens before it; its key people draw on `people_gen` keyed by
its company id, as setup_incumbents' do. Told as market news ("founded").

Only a company in the save's world arrives: not a 2000 world's own company (`history_only`) in
a game begun from 2008, nor a 1995 world's own (`world_before`) in a later one.
"""

from __future__ import annotations

from tst.sim.calendar import START_2008, start_turn_of
from tst.sim.data_models import Balance, GameData, IncumbentCompany
from tst.sim.hiring.models import INCUMBENT_PRODUCT_BLOCK, INCUMBENT_PRODUCT_IDS_FROM
from tst.sim.ledger import LedgerEntry
from tst.sim.modes.models import world_start_turn
from tst.sim.products.setup import incumbent_product, launch_turn
from tst.sim.rivals.models import INCUMBENT_KEY, RivalMove
from tst.sim.rivals.setup import setup_incumbent
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState


def in_world(inc: IncumbentCompany, world_start: int) -> bool:
    """The company belongs to a world begun at `world_start` (initial_market's filters)."""
    if inc.history_only and world_start >= start_turn_of(START_2008):
        return False
    return inc.world_before is None or world_start < start_turn_of(inc.world_before)


def incumbent_arrivals(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[RivalMove, ...]]:
    """Month end: found each incumbent whose founding month is next month."""
    joining = state.turn + 1
    world = world_start_turn(state.mode)
    due = [
        (index, inc)
        for index, inc in enumerate(data.incumbents)
        if inc.founded_turn == joining and joining > world and in_world(inc, world)
    ]
    if not due:
        return state, (), ()
    from tst.sim.rivals.startups import record_move  # startups imports this module's peers

    entries: list[LedgerEntry] = []
    moves: list[RivalMove] = []
    for index, inc in due:
        present = {c.rival_key for c in state.companies} | {c.name for c in state.companies}
        if (INCUMBENT_KEY, index) in present or inc.name in present:
            continue
        state, company = _found(state, index, inc, joining, balance, data)
        state, cash = setup_incumbent(state, company, inc, rng, balance, data)
        if cash is not None:
            entries.append(cash)
        entries += _system_capital(state, company.id, balance, data)
        state, move = record_move(state, state.company(company.id), "founded", "was founded")
        moves.append(move)
    return state, tuple(entries), tuple(moves)


def _found(
    state: GameState,
    index: int,
    inc: IncumbentCompany,
    joining: int,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, CompanyState]:
    """The company and its products on sale in its founding month."""
    company = CompanyState(
        id=max(c.id for c in state.companies) + 1,
        name=inc.name,
        is_player=False,
        stage=inc.stage,
        founded_turn=inc.founded_turn,
        rival_key=(INCUMBENT_KEY, index),
    )
    region = data.city(state.player.hq_city or balance.geo.default_hq_city).region
    demand = {(m.category, m.segment): m.addressable for m in state.markets}
    regional_demand = {
        (m.category, m.segment, m.region): m.addressable for m in state.regional_markets
    }
    have = {p.id for p in state.products}
    products, segments = list(state.products), list(state.product_segments)
    launches, abroad = list(state.product_regions), list(state.regional_segments)
    for k, spec in enumerate(inc.products):
        product_id = INCUMBENT_PRODUCT_IDS_FROM + index * INCUMBENT_PRODUCT_BLOCK + k
        joins = launch_turn(spec)
        if product_id in have or (joins is not None and joins > joining):
            continue  # a later launch joins in its month (launches.incumbent_launches)
        built = incumbent_product(
            data,
            spec,
            company.id,
            product_id,
            joining,
            region,
            bool(data.region_markets),
            demand,
            regional_demand,
            empty=joining < 0,
        )
        products.append(built.product)
        segments += built.segments
        launches += built.regions
        abroad += built.abroad
    state = state.evolve(
        companies=(*state.companies, company),
        products=tuple(sorted(products, key=lambda p: p.id)),
        product_segments=tuple(sorted(segments, key=lambda s: (s.product_id, s.segment))),
        product_regions=tuple(sorted(launches, key=lambda r: (r.product_id, r.region))),
        regional_segments=tuple(sorted(abroad, key=lambda s: (s.product_id, s.region, s.segment))),
    )
    return state, company


def _system_capital(
    state: GameState, company_id: int, balance: Balance, data: GameData
) -> list[LedgerEntry]:
    """Each system's opening capital for the new company, as its new game gives a company that
    exists at the start (the systems' own rules; their other new-game work is not repeated)."""
    from tst.sim.finserv.phase import new_game as finserv_new_game
    from tst.sim.media.phase import new_game as media_new_game
    from tst.sim.pharma.rivals import opening_cash as pharma_opening_cash
    from tst.sim.robotics.phase import new_game as robotics_new_game
    from tst.sim.space.phase import new_game as space_new_game
    from tst.sim.telecom.phase import new_game as telecom_new_game
    from tst.sim.vehicles.phase import new_game as vehicles_new_game

    found: list[LedgerEntry] = []
    for new_game in (
        vehicles_new_game,
        robotics_new_game,
        space_new_game,
        telecom_new_game,
        finserv_new_game,
        media_new_game,
    ):
        _, entries = new_game(state, balance, data)
        found += [e for e in entries if e.entity_id == company_id]
    found += [e for e in pharma_opening_cash(state, balance, data) if e.entity_id == company_id]
    return found
