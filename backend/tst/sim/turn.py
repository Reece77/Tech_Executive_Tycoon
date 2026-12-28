"""The monthly turn pipeline (ADR-0006 order, ADR-0012 signature).

Every phase is a pure function `TurnContext -> TurnContext`. Phases not yet implemented are
no-ops so the order never changes. Inside a turn, cash comes from the starting balances plus
entries posted earlier in the same turn, never from the database.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Final, cast

from simcore.kernel.money import Cents
from simcore.turn import Phase as CorePhase
from simcore.turn import PhaseRegistry

from tst.sim.actions import Action
from tst.sim.automation.digest import digest_item, file_with_digest
from tst.sim.automation.events import answer_routine, answered_for_player
from tst.sim.automation.run import automation_month
from tst.sim.automation.succession import month_end as succession_month
from tst.sim.calendar import MONTHS_PER_YEAR, format_turn
from tst.sim.data_models import AccountType, Balance, GameData
from tst.sim.decisions import Decisions
from tst.sim.dynasty import rivals as dynasty_rivals
from tst.sim.dynasty.lifetime import lifetime_month
from tst.sim.dynasty.mode import check_can_play, close_at_final
from tst.sim.equipment.phase import equipment_month
from tst.sim.errors import CriticalEventOpenError, EventsOpenError, GameOverError
from tst.sim.events.describe import month_choices
from tst.sim.events.director import direct
from tst.sim.events.effects import auto_resolve, blocking_events, energy_next_month
from tst.sim.events.models import EventRequest, TextRequest
from tst.sim.events.modifiers import expire as expire_modifiers
from tst.sim.exploration.phase import exploration_month
from tst.sim.fabs.plants import fab_month
from tst.sim.facilities.outages import outages_month
from tst.sim.facilities.phase import production_month
from tst.sim.finance import debt, fundraising, insolvency, macro
from tst.sim.finance.board import average_confidence, board_month, vacate_departed
from tst.sim.finance.captable import founder_bp
from tst.sim.finance.options import settle_leavers, vest
from tst.sim.finance.statements import cash_before_financing, profit_and_loss
from tst.sim.finserv import phase as finserv_phase
from tst.sim.founder import personal
from tst.sim.founder.investing import investing_month
from tst.sim.founder.phase import founder_month, next_budget
from tst.sim.fx import phase as fx_phase
from tst.sim.geo.cities import settle_home_cities
from tst.sim.geopolitics import phase as geopolitics
from tst.sim.government import phase as government_phase
from tst.sim.group.holding import holding_month
from tst.sim.group.ownership import disposals
from tst.sim.group.stakes import settle_gone, stakes_month
from tst.sim.group.subsidiaries import group_month
from tst.sim.group.transfer import transfer_month
from tst.sim.hiring import phases
from tst.sim.ledger import (
    CASH,
    PREFERRED_EQUITY,
    AccountCode,
    CurrencyCode,
    LedgerBalances,
    LedgerEntry,
    account_balance,
    apply_entries,
)
from tst.sim.log import LogItem, inbox_item
from tst.sim.markets_public.public import public_month
from tst.sim.media import phase as media_phase
from tst.sim.medical.month import medical_month
from tst.sim.medical.recurring import recurring_month
from tst.sim.mining import phase as mining
from tst.sim.mna.closing import mna_month
from tst.sim.mna.integration import integration_month
from tst.sim.mna.rivals import rival_deals
from tst.sim.mna.valuation import listed_rivals_month
from tst.sim.modes.rankings import publish as publish_rankings
from tst.sim.modes.scenarios import judge as judge_scenario
from tst.sim.org.authority import run_executives
from tst.sim.org.ceo import run_ceo
from tst.sim.org.delegates import run_delegates
from tst.sim.org.divisions import division_months
from tst.sim.org.relationships import relationships_month
from tst.sim.org.replace import replace_offers
from tst.sim.org.rules import manager_terms, org_view
from tst.sim.org.upkeep import detach_departed
from tst.sim.people.approaches import decide_told, visible_moves
from tst.sim.people.career_phase import careers_month
from tst.sim.people.clauses import bonuses_month, departure_payments
from tst.sim.people.growth import grow_person
from tst.sim.people.mentoring import lapse_pairs, mentee_factor
from tst.sim.pharma import month as pharma_month
from tst.sim.platforms import month as platform_month
from tst.sim.power import phase as power
from tst.sim.press.phase import press_month
from tst.sim.products import phases as products
from tst.sim.products.models import ProductMonth
from tst.sim.refining.phase import refining_month
from tst.sim.regulation.month import regulation_month
from tst.sim.research.eras import arrive_eras
from tst.sim.research.licensing import leaks, royalties
from tst.sim.research.projects import decay_leads, run_projects
from tst.sim.research.rivals import month_start as rival_research_start
from tst.sim.research.rivals import rival_research_month
from tst.sim.rivals.arrivals import incumbent_arrivals
from tst.sim.rivals.ceo_knowledge import ceo_knowledge_month
from tst.sim.rivals.decisions import apply_effects, market_news, remember_shares, rival_month
from tst.sim.rivals.follow import follow_revenue
from tst.sim.rivals.launches import incumbent_exits, incumbent_launches
from tst.sim.rivals.models import RivalMove
from tst.sim.rivals.poaching import answer_approaches, join_rivals
from tst.sim.rivals.startups import (
    found_entrants,
    found_startups,
    launch_ready,
    record_failures,
)
from tst.sim.rivals.stories import STORY, month_stories
from tst.sim.rivals.strategy.phase import strategy_month_start
from tst.sim.rng import RngFactory
from tst.sim.robotics import phase as robotics_phase
from tst.sim.scaleview.runway import runway_month
from tst.sim.score import snapshot_scores
from tst.sim.snapshot import CompanySnapshot, DivisionMonth, TurnSnapshot
from tst.sim.space import phase as space_phase
from tst.sim.state import (
    GameState,
    from_inputs,
    group_companies,
    holding_of,
    player_companies,
    with_companies,
    with_company,
    with_person_state,
    with_proposal,
)
from tst.sim.talent.phase import talent_month
from tst.sim.telecom import phase as telecom_phase
from tst.sim.vehicles import phase as vehicles_phase
from tst.sim.vehicles import sales as vehicles_sales
from tst.sim.wages import dated
from tst.sim.world.phase import world_month


@dataclass(frozen=True, slots=True)
class TurnResult:
    new_state: GameState
    ledger_entries: tuple[LedgerEntry, ...]
    log_items: tuple[LogItem, ...]
    snapshot: TurnSnapshot
    event_requests: tuple[EventRequest, ...]
    # Phase 2's delegate actions as (company id, action), in the order taken (ADR-0015).
    delegate_actions: tuple[tuple[int, Action], ...] = ()
    product_months: tuple[ProductMonth, ...] = ()  # month-end history per product and segment
    rival_moves: tuple[RivalMove, ...] = ()  # phase 2 (and startup events, phase 9), M5
    text_requests: tuple[TextRequest, ...] = ()  # read-only LLM text, phase 12 (M6, 16.8)
    division_months: tuple[DivisionMonth, ...] = ()  # headcount per division, phase 6 (M8)


@dataclass(frozen=True, slots=True)
class TurnContext:
    state: GameState
    decisions: Decisions
    rng: RngFactory
    balance: Balance
    data: GameData
    opening_balances: LedgerBalances
    balances: Mapping[
        tuple[int, AccountCode, CurrencyCode], Cents
    ]  # running: opening + entries so far
    entries: tuple[LedgerEntry, ...] = ()
    log_items: tuple[LogItem, ...] = ()
    snapshot: TurnSnapshot | None = None
    event_requests: tuple[EventRequest, ...] = ()
    payroll: Mapping[int, Cents] = field(default_factory=dict)  # per company, phase 6
    delegate_actions: tuple[tuple[int, Action], ...] = ()  # phase 2
    revenue: Mapping[int, Cents] = field(default_factory=dict)  # MRR per company, phase 5
    flows: Mapping[products.FlowKey, products.Flow] = field(default_factory=dict)  # phase 5
    product_months: tuple[ProductMonth, ...] = ()  # phase 11
    rival_moves: tuple[RivalMove, ...] = ()  # M5: phase 2 decisions and phase 9 startup events
    start: GameState | None = None  # the state the turn began from (M6 milestones)
    text_requests: tuple[TextRequest, ...] = ()
    division_months: tuple[DivisionMonth, ...] = ()  # phase 6 (M8, 18.1)
    # Cash from operating and investing the month already moved before Continue (actions such
    # as a paid event), per company: burn covers the whole month (14.1; M8r).
    prior_flow: Mapping[int, Cents] = field(default_factory=dict)
    # The operating result (P&L by account class) of those same entries: a lender's fee is
    # interest, below operating profit, though it is cash out (14.1, 20.3; M10r finding 1).
    prior_operating: Mapping[int, Cents] = field(default_factory=dict)
    # The player's own Continue (block_major): pitches wait for the founder; otherwise
    # (Holiday, scripts) those under the spend limit go ahead (27.1, M13b).
    at_controls: bool = False
    # M56 (sim-core SC-0005): values one registered step leaves for a later step of its phase
    scratch: Mapping[str, object] = field(default_factory=dict)

    @property
    def turn(self) -> int:
        return self.state.turn

    def put(self, key: str, value: object) -> TurnContext:
        return replace(self, scratch={**self.scratch, key: value})

    def get(self, key: str) -> object:
        return self.scratch[key]

    def post(self, *entries: LedgerEntry) -> TurnContext:
        return replace(
            self,
            entries=self.entries + entries,
            balances=apply_entries(self.balances, entries),
        )

    def log(self, *items: LogItem) -> TurnContext:
        return replace(self, log_items=self.log_items + items)


type Phase = Callable[[TurnContext], TurnContext]

# --- The phase registry (M56, SC-3; sim-core SC-0005) ------------------------------------------
# Each call (or calls that must stay together: their logs are filed in one place) of the twelve
# ADR-0006 phases is a step registered into its sim-core slot, chained after the step before it,
# so the frozen order is today's call order exactly (tests/unit/test_m56_phases.py). Values one
# step leaves for a later one in the same phase go through `TurnContext.scratch`.
REGISTRY: Final = PhaseRegistry()
_LAST_IN_SLOT: dict[str, str] = {}
_SLOT_ORDER: dict[str, tuple[Phase, ...]] = {}
type _P7Logs = tuple[
    tuple[LogItem, ...], tuple[LogItem, ...], tuple[LogItem, ...], tuple[LogItem, ...]
]


def _step(slot: str) -> Callable[[Phase], Phase]:
    """Register a step at the end of `slot` (after the slot's previous step)."""

    def register(fn: Phase) -> Phase:
        previous = _LAST_IN_SLOT.get(slot)
        REGISTRY.register(
            slot, fn.__name__, cast(CorePhase, fn), after=() if previous is None else (previous,)
        )
        _LAST_IN_SLOT[slot] = fn.__name__
        return fn

    return register


def slot_order() -> Mapping[str, tuple[Phase, ...]]:
    """Each slot's steps in the registry's frozen order (built once)."""
    if not _SLOT_ORDER:
        for spec in REGISTRY.freeze():
            _SLOT_ORDER[spec.slot] = (*_SLOT_ORDER.get(spec.slot, ()), cast(Phase, spec.fn))
    return _SLOT_ORDER


def _run_slot(slot: str, ctx: TurnContext) -> TurnContext:
    """Run the slot's steps in their frozen order."""
    for step in slot_order().get(slot, ()):
        ctx = step(ctx)
    return ctx


EXEC_REPORT = "exec_report"  # M10c (24.3): a seat holder's quarterly report
BOARD_MEETING = "board_meeting"  # inbox templates that ask for read-only text (16.8)
RESIGNED = "resigned"


# --- Phases, in ADR-0006 order -------------------------------------------------------------


def blocking_message(events: int, proposals: int) -> str:
    """'Answer 2 events first', 'Answer 1 proposal first', 'Answer 1 event and 1 proposal
    first' (23.1; 24.1)."""
    parts = []
    if events:
        parts.append(f"{events} event{'s' if events != 1 else ''}")
    if proposals:
        parts.append(f"{proposals} proposal{'s' if proposals != 1 else ''}")
    return f"Answer {' and '.join(parts)} first"


def apply_player_decisions(ctx: TurnContext) -> TurnContext:
    """Notices that end this turn close; pending offers resolve (ADR-0014, formulas.md 7, 10).

    Player actions themselves were applied at once between turns; Decisions stays empty in M1.
    The month's unanswered minor and major events resolve to their first choice first (M6).
    The macro indicators for the month come first of all (M10, 20.1).
    """
    return _run_slot("decisions", ctx)


@_step("decisions")
def p1_macro(ctx: TurnContext) -> TurnContext:
    ctx = replace(ctx, state=macro.macro_phase(ctx.state, ctx.rng, ctx.balance, ctx.data))
    return ctx


@_step("decisions")
def p1_rival_research_start(ctx: TurnContext) -> TurnContext:
    ctx = replace(ctx, state=rival_research_start(ctx.state, ctx.balance))  # 21.6 (M12r)
    return ctx


@_step("decisions")
def p1_lapse_proposals(ctx: TurnContext) -> TurnContext:
    # Proposals left unanswered (Holiday, scripts) lapse at the next Continue (24.1, M10c);
    # an area owner's wait automation.proposal_months, then expire as declined (M27a, 40.2).
    lapsed = ctx.state
    for proposal in ctx.state.pending_proposals(ctx.state.player.id):
        if proposal.kind == "auto":
            if int(proposal.param("expires_turn")) > ctx.turn:
                continue
            lapsed = with_proposal(
                lapsed, replace(proposal, status="expired", resolved_turn=ctx.turn)
            )
            continue
        lapsed = with_proposal(lapsed, replace(proposal, status="lapsed", resolved_turn=ctx.turn))
    ctx = replace(ctx, state=lapsed)
    return ctx


@_step("decisions")
def p1_routine_events(ctx: TurnContext) -> TurnContext:
    # M27a (40.5): area owners answer their areas' routine events before the first-choice rule.
    state, routine_entries, routine_logs = answer_routine(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.balances
    )
    ctx = replace(ctx, state=state).post(*routine_entries).log(*routine_logs)
    return ctx


@_step("decisions")
def p1_first_choices(ctx: TurnContext) -> TurnContext:
    state, event_entries, event_logs = auto_resolve(ctx.state, ctx.balance, ctx.data, ctx.balances)
    ctx = replace(ctx, state=state).post(*event_entries).log(*event_logs)
    return ctx


@_step("decisions")
def p1_notices_offers_rounds(ctx: TurnContext) -> TurnContext:
    state, ended = phases.end_notices(ctx.state)
    joining = state
    state = join_rivals(
        state, ctx.balance, ctx.data
    )  # people who took a rival's offer join it (M5, 15.6)
    state, leaked = leaks(joining, state, ctx.balance, ctx.data)  # researchers' know-how (21.5)
    state, answered = answer_approaches(  # M5 (15.6)
        state,
        ctx.rng,
        ctx.balance,
        ctx.data,
        lambda company_id: account_balance(ctx.balances, company_id, CASH),
    )
    # M77 (71.4): release fees met, and pay under a non-compete
    fees, fee_logs = departure_payments(state, ctx.balance, ctx.data)
    state = settle_leavers(state)  # leavers' unvested options return to the pool (14.2)
    state, detached = detach_departed(state, ctx.data)
    state, vacated = vacate_departed(state)  # a departed nominee's seat empties (14.6, M4c)
    state, entries, resolved = phases.resolve_offers(state, ctx.rng, ctx.balance, ctx.data)
    state, closing, closed = fundraising.close_rounds(state, ctx.rng, ctx.balance, ctx.data)
    state = settle_home_cities(state, state.player.id, ctx.balance, ctx.data)  # M9 (19.2)
    ctx = replace(ctx, state=state).post(*fees, *entries, *closing)
    return ctx.log(*ended, *leaked, *answered, *fee_logs, *detached, *vacated, *resolved, *closed)


def rival_decisions(ctx: TurnContext) -> TurnContext:
    """Phase 2: delegates work their hiring plans (ADR-0015); then each rival takes at most
    one action (formulas.md 15.3), and the month's moves become Market news (15.5)."""
    return _run_slot("actors", ctx)


@_step("actors")
def p2_delegates(ctx: TurnContext) -> TurnContext:
    state, entries, logs, taken = run_delegates(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.balances
    )
    ctx = replace(ctx, state=state, delegate_actions=taken).post(*entries).log(*logs)
    return ctx


@_step("actors")
def p2_executives(ctx: TurnContext) -> TurnContext:
    # Executives with authority act after the hiring delegates (M10c, 24.1).
    state, entries, logs, acted = run_executives(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.balances, at_controls=ctx.at_controls
    )
    ctx = replace(ctx, state=state, delegate_actions=ctx.delegate_actions + acted)
    ctx = ctx.post(*entries).log(*logs)
    return ctx


@_step("actors")
def p2_area_owners(ctx: TurnContext) -> TurnContext:
    # Areas given to a person run next, under their owners' limits (M27a, 40.3).
    state, entries, logs, acted = automation_month(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.balances
    )
    ctx = replace(ctx, state=state, delegate_actions=ctx.delegate_actions + acted)
    ctx = ctx.post(*entries).log(*logs)
    return ctx


@_step("actors")
def p2_ceo(ctx: TurnContext) -> TurnContext:
    # The CEO runs what no seat with authority covers (M13, 25.6).
    state, entries, logs, acted = run_ceo(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.balances, at_controls=ctx.at_controls
    )
    ctx = replace(ctx, state=state, delegate_actions=ctx.delegate_actions + acted)
    ctx = ctx.post(*entries).log(*logs)
    return ctx


@_step("actors")
def p2_rivals(ctx: TurnContext) -> TurnContext:
    # M62 (67.3, 67.5): each January the relations decay and rivals review their strategies
    state = strategy_month_start(ctx.state, ctx.rng, ctx.balance, ctx.data)
    state, moves, approached, raised = rival_month(
        state, ctx.rng, ctx.balances, ctx.balance, ctx.data
    )
    # M63 (68.7): each approach is told to the player or not; an untold one has no inbox item
    state, untold = decide_told(state, ctx.rng, ctx.balance)
    if untold:
        approached = tuple(
            x for x in approached if x.template != "rival_approach" or x.link_id not in untold
        )
    ctx = replace(ctx, state=state, rival_moves=ctx.rival_moves + moves).post(*raised)
    return ctx.put("p2_approached", approached)


@_step("actors")
def p2_rival_deals(ctx: TurnContext) -> TurnContext:
    approached = cast(tuple[LogItem, ...], ctx.get("p2_approached"))
    # M14 (28.6): incumbents agree startup purchases; they close in phase 7.
    ctx = replace(ctx, state=rival_deals(ctx.state, ctx.rng, ctx.balances, ctx.balance, ctx.data))
    return ctx.log(*approached)


def research_progress(ctx: TurnContext) -> TurnContext:
    """Product development: quality and features (formulas.md 11.4, ADR-0017); then the R&D
    tree (M11, 21): research projects spend and progress, leads decay, and eras arrive."""
    return _run_slot("progress", ctx)


@_step("progress")
def p3_research(ctx: TurnContext) -> TurnContext:
    state, logs = products.develop(ctx.state, ctx.rng, ctx.balance, ctx.data)
    state = apply_effects(state, ctx.balance, ctx.data)  # rival pushes and drags (M5, 15.2)
    state, research = run_projects(state, ctx.rng, ctx.balance, ctx.data)
    state = rival_research_month(state, ctx.rng, ctx.balance)  # 21.6
    state = decay_leads(state, ctx.data, ctx.balance)
    state, arrived = arrive_eras(state, ctx.data, ctx.balance, ctx.rng)
    return replace(ctx, state=state).post(*research).log(*logs, *arrived)


def production_and_capacity(ctx: TurnContext) -> TurnContext:
    """Phase 4 (M12a, 22): component indexes, contracts, facilities' capex, completion and
    depreciation, and the Cloud hosting product's quality and features."""
    return _run_slot("operations", ctx)


@_step("operations")
def p4_power_start(ctx: TurnContext) -> TurnContext:
    # M32 (46): draws, paths, queues, grid outages and plants, before facilities run
    state, power_entries, power_logs = power.power_start(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*power_entries).log(*power_logs)
    return ctx


@_step("operations")
def p4_production(ctx: TurnContext) -> TurnContext:
    state, entries, logs = production_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*entries).log(*logs)
    return ctx


@_step("operations")
def p4_exploration(ctx: TurnContext) -> TurnContext:
    # M18 (34.2-34.3): exploration stages report, holes are drilled, permits run.
    state, entries, logs = exploration_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*entries).log(*logs)
    return ctx


@_step("operations")
def p4_refining(ctx: TurnContext) -> TurnContext:
    # M20 (36): refineries run, upstream first, and hand their output to the group or market.
    state, entries, logs = refining_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*entries).log(*logs)
    return ctx


@_step("operations")
def p4_mines_built(ctx: TurnContext) -> TurnContext:
    # M19 (35.2, 35.4-35.5): mines' construction, resource nationalism, rivals' bids.
    state, entries, logs = mining.build_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*entries).log(*logs)
    return ctx


@_step("operations")
def p4_vehicle_plants(ctx: TurnContext) -> TurnContext:
    # M38 (49.1-49.2): vehicle plants' yields; cell plants run on the group's refined metals.
    state, car_entries, car_logs = vehicles_phase.production_month(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*car_entries).log(*car_logs)
    return ctx


@_step("operations")
def p4_automated_plants(ctx: TurnContext) -> TurnContext:
    # M39 (53.1): automated plants' saving a unit and yield (after the plants' yields).
    ctx = replace(ctx, state=robotics_phase.production_month(ctx.state, ctx.balance, ctx.data))
    return ctx


@_step("operations")
def p4_equipment(ctx: TurnContext) -> TurnContext:
    # M33 (47): ASML's capacity and queue, deliveries, the lithography programme.
    state, eq_entries, eq_logs = equipment_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*eq_entries).log(*eq_logs)
    return ctx


@_step("operations")
def p4_fabs(ctx: TurnContext) -> TurnContext:
    # M21 (38.2): fabs' capex, completion, conversion and yield; their starts on offer.
    if not ctx.state.fabs:
        return ctx
    state, fab_entries, fab_logs = fab_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    return replace(ctx, state=state).post(*fab_entries).log(*fab_logs)


def sales_revenue_churn(ctx: TurnContext) -> TurnContext:
    """Appeal, churn, customers won, and revenue for every market segment (11.6-11.8)."""
    return _run_slot("revenue", ctx)


@_step("revenue")
def p5_export_controls(ctx: TurnContext) -> TurnContext:
    # M22 (39.3): customers in destinations export controls closed leave first.
    ctx = replace(ctx, state=geopolitics.before_markets(ctx.state, ctx.balance, ctx.data))
    return ctx


@_step("revenue")
def p5_space_opening(ctx: TurnContext) -> TurnContext:
    # M40 (56.3-56.4): space lines whose dated opening is this month sell from it (M43r).
    ctx = replace(ctx, state=space_phase.open_month(ctx.state, ctx.balance, ctx.data))
    return ctx


@_step("revenue")
def p5_telecom_opening(ctx: TurnContext) -> TurnContext:
    # M53 (62.4): telecom lines whose dated opening is this month sell from it
    ctx = replace(ctx, state=telecom_phase.open_month(ctx.state, ctx.balance, ctx.data))
    return ctx


@_step("revenue")
def p5_finserv_opening(ctx: TurnContext) -> TurnContext:
    # M54 (64.1-64.2): this month's finance demand and dated caps before its sales (M57r-A)
    ctx = replace(ctx, state=finserv_phase.open_month(ctx.state, ctx.rng, ctx.balance, ctx.data))
    return ctx


@_step("revenue")
def p5_media_opening(ctx: TurnContext) -> TurnContext:
    # M55 (65.1, 65.7): media lines whose dated opening is this month sell from it; ad prices
    ctx = replace(ctx, state=media_phase.open_month(ctx.state, ctx.balance, ctx.data))
    return ctx


@_step("revenue")
def p5_markets(ctx: TurnContext) -> TurnContext:
    # M54 (64.4): the indexes' month, translation marks and the month's translated prices, after
    # every engine-set price of the month (M57r-A, review 10 item 10)
    state, fx_prices = fx_phase.before_markets(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state)
    # M31 (44): the platforms month, and what demand reads from it (nothing before 2026).
    state, platform_effects = platform_month.before_markets(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    # M38 (49.1, 49.3, 49.5): cars' range, charging, autonomy and platform points, subsidies
    platform_effects = vehicles_sales.with_effects(platform_effects, state, ctx.balance, ctx.data)
    # M39 (53.2): the player's humanoids' capability points
    platform_effects = robotics_phase.with_effects(platform_effects, state, ctx.balance, ctx.data)
    # M40 (56.1-56.3): the player's space lines' gates (designs, coverage, licences, capacity)
    platform_effects = space_phase.with_effects(platform_effects, state, ctx.balance, ctx.data)
    # M53 (62.1-62.4): the player's telecom lines' gates (coverage, spectrum, capacity, homes)
    platform_effects = telecom_phase.with_effects(platform_effects, state, ctx.balance, ctx.data)
    platform_effects = fx_phase.with_effects(platform_effects, fx_prices)  # M54 (64.4)
    # M54 (64.1-64.3): where the player's banks, networks and insurers may win customers
    platform_effects = finserv_phase.with_effects(platform_effects, state, ctx.balance, ctx.data)
    # M55 (65.1-65.5): catalogue engagement, ad tiers, network effects, formats, moderation
    platform_effects = media_phase.with_effects(platform_effects, state, ctx.balance, ctx.data)
    out = products.run_markets(state, ctx.rng, ctx.balance, ctx.data, platform_effects)
    ctx = replace(ctx, state=out.state, revenue=out.revenue, flows=out.flows)
    ctx = ctx.post(*out.entries).log(*out.logs)
    return ctx.put("p5_markets", out)


@_step("revenue")
def p5_platforms(ctx: TurnContext) -> TurnContext:
    out = cast(products.MarketOutcome, ctx.get("p5_markets"))
    # M31 (44.4-44.8): fees, licences, removals, open source, reviews, standards and rivals.
    state, platform_entries, platform_logs = platform_month.after_markets(
        ctx.state, ctx.rng, ctx.balance, ctx.data, out.flows, out.regional_units
    )
    ctx = replace(ctx, state=state).post(*platform_entries).log(*platform_logs)
    return ctx


@_step("revenue")
def p5_vehicles(ctx: TurnContext) -> TurnContext:
    # M38 (49.1-49.5): the cars' month, own cells, software, incidents and charging
    state, car_entries, car_logs = vehicles_phase.after_sales(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*car_entries).log(*car_logs)
    return ctx


@_step("revenue")
def p5_robotics(ctx: TurnContext) -> TurnContext:
    # M39 (53.1-53.3): automated plants, humanoid licences, robotaxi zones
    state, robot_entries, robot_logs = robotics_phase.after_sales(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*robot_entries).log(*robot_logs)
    return ctx


@_step("revenue")
def p5_space(ctx: TurnContext) -> TurnContext:
    # M40 (56.1-56.3): launches, terminals, constellations, failures, licences
    state, space_entries, space_logs = space_phase.after_sales(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.flows
    )
    ctx = replace(ctx, state=state).post(*space_entries).log(*space_logs)
    return ctx


@_step("revenue")
def p5_telecom(ctx: TurnContext) -> TurnContext:
    # M53 (62.1-62.4): auctions, licences, partners, rip-and-replace, bans' deadlines, obligations
    state, tel_entries, tel_logs = telecom_phase.after_sales(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*tel_entries).log(*tel_logs)
    return ctx


@_step("revenue")
def p5_fx(ctx: TurnContext) -> TurnContext:
    out = cast(products.MarketOutcome, ctx.get("p5_markets"))
    # M54 (64.4): foreign money by region, hedging programmes, forwards' fair value and settlements
    state, fx_entries = fx_phase.after_sales(ctx.state, ctx.balance, ctx.data, out.booked_by_region)
    ctx = replace(ctx, state=state).post(*fx_entries)
    return ctx


@_step("revenue")
def p5_finserv(ctx: TurnContext) -> TurnContext:
    # M54 (64.1-64.3): banks, payments and insurers' month; rivals' interest, interchange, claims
    state, fin_entries, fin_logs = finserv_phase.after_sales(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*fin_entries).log(*fin_logs)
    return ctx


@_step("revenue")
def p5_media(ctx: TurnContext) -> TurnContext:
    # M55 (65.1-65.6): titles, ads, payouts, licences, moderation, live service, deals, laws
    state, media_entries, media_logs = media_phase.after_sales(
        ctx.state, ctx.rng, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*media_entries).log(*media_logs)
    return ctx


@_step("revenue")
def p5_government(ctx: TurnContext) -> TurnContext:
    # M44 (57): tenders, awards, protests, government contracts' delivery, clearances
    state, gov_entries, gov_logs = government_phase.month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*gov_entries).log(*gov_logs)
    return ctx


@_step("revenue")
def p5_tariffs(ctx: TurnContext) -> TurnContext:
    ctx = ctx.post(*geopolitics.after_markets(ctx.state, ctx.balance, ctx.data))  # tariffs
    return ctx


@_step("revenue")
def p5_royalties(ctx: TurnContext) -> TurnContext:
    ctx = ctx.post(*royalties(ctx.state, ctx.balance, ctx.data))  # licences (M11, 21.5)
    return ctx


@_step("revenue")
def p5_recurring(ctx: TurnContext) -> TurnContext:
    ctx = ctx.post(*recurring_month(ctx.state, ctx.balance, ctx.data))  # M41 (50.1)
    return ctx


@_step("revenue")
def p5_drugs(ctx: TurnContext) -> TurnContext:
    # M42 (55.4-55.5): drugs' sales, licences and the pharma rivals' businesses; their revenue
    # joins the month's MRR (rankings, valuations and stages read it).
    state, drug_entries, drug_revenue = pharma_month.sales_month(ctx.state, ctx.balance, ctx.data)
    if drug_revenue:
        merged = dict(ctx.revenue)
        for cid, cents in drug_revenue.items():
            merged[cid] = merged.get(cid, 0) + cents
        ctx = replace(ctx, revenue=merged)
    ctx = replace(ctx, state=state).post(*drug_entries)
    return ctx


@_step("revenue")
def p5_mines_operate(ctx: TurnContext) -> TurnContext:
    # M19 (35.3-35.4): mines' output and sales, after the markets (the group's own use)
    state, entries, logs = mining.operate_month(ctx.state, ctx.rng, ctx.balance, ctx.data)
    return replace(ctx, state=state).post(*entries).log(*logs)


def payroll_and_operating_costs(ctx: TurnContext) -> TurnContext:
    """Salaries, benefits, office, base overhead, job-post fees, hosting and marketing
    (formulas.md sections 8 and 11.8)."""
    return _run_slot("costs", ctx)


@_step("costs")
def p6_payroll(ctx: TurnContext) -> TurnContext:
    entries, payroll = phases.payroll(ctx.state, ctx.balance, ctx.data)
    months = division_months(ctx.state)  # headcounts for the division statements (M8)
    # 32.2: the founder payroll just paid has the salary after tax in the personal book now,
    # before a January death (phase 10) settles the estate (M43r, Codex review 9 finding 1).
    state = personal.salary_month(ctx.state, ctx.balance)
    ctx = replace(ctx, state=state, payroll=payroll, division_months=months).post(*entries)
    return ctx


@_step("costs")
def p6_fx_costs(ctx: TurnContext) -> TurnContext:
    ctx = ctx.post(*fx_phase.cost_entries(ctx.state, ctx.balance, ctx.data))  # M54 (64.4)
    return ctx


@_step("costs")
def p6_outages(ctx: TurnContext) -> TurnContext:
    state, outage_logs = outages_month(ctx.state, ctx.rng, ctx.balance, ctx.data)  # M12a (22.5)
    ctx = replace(ctx, state=state).log(*outage_logs)
    return ctx


@_step("costs")
def p6_power_end(ctx: TurnContext) -> TurnContext:
    # M32 (46.2, ADR-0022 3): the power settlement, after every facility posted its energy
    state, power_entries, power_logs = power.power_end(
        ctx.state, ctx.balance, ctx.data, ctx.balances
    )
    return replace(ctx, state=state).post(*power_entries).log(*power_logs)


def financing(ctx: TurnContext) -> TurnContext:
    """Phase 7 (M4): SAFEs are answered, a new round's term sheets arrive, unaccepted rounds
    lapse (14.4, 14.5), options vest for the month just ending (14.2), accepted bridges post,
    and cash below zero is insolvency, possibly a bridge offer, or bankruptcy (14.7)."""
    return _run_slot("financing", ctx)


@_step("financing")
def p7_rounds(ctx: TurnContext) -> TurnContext:
    state, entries, answered = fundraising.answer_safes(ctx.state, ctx.rng, ctx.balance, ctx.data)
    state, sheets = fundraising.deliver_term_sheets(state, ctx.rng, ctx.balance, ctx.data)
    state, lapsed = fundraising.lapse_rounds(state)
    state, bridging, bridges = insolvency.post_bridges(state, ctx.balance)
    state = vest(state, ctx.balance)
    ctx = replace(ctx, state=state).post(*entries, *bridging)
    return ctx.put("p7_logs", (answered, sheets, lapsed, bridges))


@_step("financing")
def p7_debt(ctx: TurnContext) -> TurnContext:
    # M10 (20.3): loans' interest and principal, then covenants, before insolvency.
    state, debt_entries, debt_logs = debt.debt_month(ctx.state, ctx.balances, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*debt_entries).log(*debt_logs)
    return ctx


@_step("financing")
def p7_public(ctx: TurnContext) -> TurnContext:
    # M13 (25.2-25.5): the IPO chain's demand and listing, then listed companies' month.
    if ctx.state.listings or ctx.state.public_companies:
        types = {a.code: a.type for a in ctx.data.accounts}
        players = player_companies(ctx.state)
        op = {c.id: _month_operating(ctx, c.id, types) for c in players}
        cash = {c.id: account_balance(ctx.balances, c.id, CASH) for c in players}
        preferred = {  # credit balances, positive (M15b: they convert at the IPO)
            c.id: -account_balance(ctx.balances, c.id, PREFERRED_EQUITY) for c in players
        }
        revenue = dict(ctx.revenue)
        held = holding_of(ctx.state)
        if held is not None:  # M16 (31.2): the listed holding company trades on the group's
            group = group_companies(ctx.state, held.company_id)
            revenue[held.company_id] = sum(ctx.revenue.get(c.id, 0) for c in group)
            op[held.company_id] = sum(_month_operating(ctx, c.id, types) for c in group)
            cash[held.company_id] = sum(account_balance(ctx.balances, c.id, CASH) for c in group)
        state, public_entries, public_logs = public_month(
            ctx.state, ctx.rng, ctx.balance, ctx.data, revenue, op, cash, preferred
        )
        ctx = replace(ctx, state=state).post(*public_entries).log(*public_logs)
    return ctx


@_step("financing")
def p7_listed_rivals(ctx: TurnContext) -> TurnContext:
    # M14 (28.1): listed rivals' sentiment (their market cap is V_f x S).
    ctx = replace(ctx, state=listed_rivals_month(ctx.state, ctx.rng, ctx.balance, ctx.data))
    return ctx


@_step("financing")
def p7_transfers(ctx: TurnContext) -> TurnContext:
    # M16 (31.6): intra-group supply at transfer prices, and minority complaints.
    if ctx.state.transfer_flows:
        spend: dict[tuple[int, str], int] = {}
        for e in ctx.entries:
            for line in e.lines:
                key = (e.entity_id, line.account)
                spend[key] = spend.get(key, 0) + line.amount
        year = {c.id: sum(c.mrr_history[-MONTHS_PER_YEAR:]) for c in ctx.state.companies}
        state, flow_entries, flow_logs = transfer_month(
            ctx.state, spend, year, ctx.balance, ctx.data
        )
        ctx = replace(ctx, state=state).post(*flow_entries).log(*flow_logs)
    return ctx


@_step("financing")
def p7_holding(ctx: TurnContext) -> TurnContext:
    # M16 (31.2): the group office, and cash between the holding and its operating company.
    state, holding_entries, _ = holding_month(ctx.state, ctx.balances, ctx.balance)
    ctx = replace(ctx, state=state).post(*holding_entries)
    return ctx


@_step("financing")
def p7_mna(ctx: TurnContext) -> TurnContext:
    # M14 (28.2-28.5): diligence, antitrust reviews, closings, then brands and integrations.
    state, deal_entries, deal_logs = mna_month(
        ctx.state, ctx.rng, ctx.balances, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*deal_entries).log(*deal_logs)
    return ctx


@_step("financing")
def p7_integration(ctx: TurnContext) -> TurnContext:
    state, integration_entries, integration_logs = integration_month(
        ctx.state, ctx.rng, ctx.balances, ctx.balance, ctx.data
    )
    ctx = replace(ctx, state=state).post(*integration_entries).log(*integration_logs)
    return ctx


@_step("financing")
def p7_world(ctx: TurnContext) -> TurnContext:
    # M28 (41): the living world from January 2026 (chain companies, groups, bids, cycles).
    state, world_entries, world_logs = world_month(
        ctx.state, ctx.rng, ctx.balance, ctx.data, ctx.balances
    )
    ctx = replace(ctx, state=state).post(*world_entries).log(*world_logs)
    return ctx


@_step("financing")
def p7_stakes(ctx: TurnContext) -> TurnContext:
    s = ctx.state
    if s.stakes or s.public_holdings or s.personal_stakes:
        # M67r-A (review 11 #11): holdings in a company bought this month are paid at the
        # deal's price; holdings in a failed company are written off
        state, settled, settled_logs = settle_gone(s, ctx.balance)
        ctx = replace(ctx, state=state).post(*settled).log(*settled_logs)
    if ctx.state.stakes:  # M16 (31.3): associates' share of the month; December fair value
        types = {a.code: a.type for a in ctx.data.accounts}
        targets = {x.company_id for x in ctx.state.stakes if x.is_open}
        month = {cid: _month_operating(ctx, cid, types) for cid in targets}
        state, stake_entries = stakes_month(ctx.state, ctx.balances, month, ctx.balance, ctx.data)
        ctx = replace(ctx, state=state).post(*stake_entries)
    return ctx


@_step("financing")
def p7_group(ctx: TurnContext) -> TurnContext:
    # M16 (31.4): December reviews of subsidiaries' CEOs; capital requests to the group.
    state, group_logs = group_month(ctx.state, ctx.rng, ctx.balances, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).log(*group_logs)
    return ctx


@_step("financing")
def p7_insolvency(ctx: TurnContext) -> TurnContext:
    # M78 (72.5): first, a parent short of cash beside a profitable bank or subsidiary is warned
    # (inside this step: M56's registered order is frozen)
    state, warned = runway_month(ctx.state, ctx.balances, ctx.balance, ctx.data)
    if warned or state is not ctx.state:
        ctx = replace(ctx, state=state).log(*warned)
    answered, sheets, lapsed, bridges = cast(_P7Logs, ctx.get("p7_logs"))
    state, insolvent = insolvency.insolvency(ctx.state, ctx.balances, ctx.balance, ctx.data)
    state, failed = record_failures(state, insolvent)  # rivals that closed (M5, 15.1)
    # M16 (31.1): a held company that failed leaves its owner's group with a disposal.
    state, disposal_entries, _ = disposals(state, ctx.balances, ctx.data)
    ctx = replace(ctx, rival_moves=ctx.rival_moves + failed).post(*disposal_entries)
    return replace(ctx, state=state).log(*answered, *sheets, *lapsed, *bridges, *insolvent)


def people_updates(ctx: TurnContext) -> TurnContext:
    """Growth and aging for everyone on staff (formulas.md section 3), by person id, with
    each manager's mentoring multiplier (13.5) from the reporting lines at the phase start.

    Then morale, resignations and retirements, monthly tag reveals, and employed_month
    narrowing (formulas.md sections 4, 9, 10). Relationships move first, so morale reads this
    month's W_rel (16.7).
    """
    return _run_slot("people", ctx)


@_step("people")
def p8_people(ctx: TurnContext) -> TurnContext:
    # M63 (68.4): mentor pairs whose people left or moved out of the levels end first
    pre = lapse_pairs(ctx.state, ctx.balance, ctx.data)
    if pre is not ctx.state:
        ctx = replace(ctx, state=pre)
    mentoring: dict[int, float] = {}
    for company in ctx.state.companies:
        view = org_view(ctx.state, company.id)
        for person_id in view.unit_of:
            mentoring[person_id] = manager_terms(ctx.state, view, person_id, ctx.balance).growth
    for pair in ctx.state.careers.mentors:  # M63 (68.4): x M_pair on the mentee's growth
        if pair.mentee_id in mentoring:
            mentoring[pair.mentee_id] *= mentee_factor(ctx.state, pair.mentee_id, ctx.balance)
    people = tuple(
        grow_person(p, ctx.turn, ctx.rng, ctx.data, ctx.balance, mentoring[p.id])
        if p.id in mentoring
        else p
        for p in sorted(ctx.state.people, key=lambda p: p.id)
    )
    state = ctx.state.evolve(people=people)
    state = relationships_month(state, ctx.balance)  # before morale, which reads W_rel (M6)
    # M63 (68.1, 68.3): career records, promotions, launches, raise requests; before morale,
    # which reads W_amb
    state, careers = careers_month(state, ctx.rng, ctx.balance, ctx.data)
    state, departures = phases.morale_and_departures(
        state, ctx.rng, ctx.balance, ctx.data, ctx.opening_balances, ctx.balances
    )
    state, reveals = phases.monthly_tag_reveals(state, ctx.rng, ctx.balance, ctx.data)
    state = phases.employed_month(state, ctx.balance, ctx.data)
    state, bonuses, bonus_logs = bonuses_month(state)  # M77 (71.4): loyalty bonuses
    # M70 (69): scouts, the pool, universities, interns, reputation and training; nothing runs
    # (and nothing is drawn) before the pipeline's first record (69.8)
    state, talent_entries, talent_logs = talent_month(state, ctx.rng, ctx.balance, ctx.data)
    ctx = replace(ctx, state=state).post(*bonuses, *talent_entries)
    return ctx.log(*careers, *departures, *reveals, *bonus_logs, *talent_logs)


def market_and_macro_update(ctx: TurnContext) -> TurnContext:
    """Brand toward its marketing target and addressable demand growth (11.1, 11.5); the
    macro layer joins later."""
    return _run_slot("world", ctx)


@_step("world")
def p9_markets_and_rivals(ctx: TurnContext) -> TurnContext:
    state = products.brand_and_demand(ctx.state, ctx.balance, ctx.data)
    state, car_logs = vehicles_phase.demand_month(state, ctx.rng, ctx.balance, ctx.data)  # M38
    state = robotics_phase.demand_month(state, ctx.rng, ctx.balance, ctx.data)  # M39 (53)
    state, space_logs = space_phase.demand_month(state, ctx.rng, ctx.balance, ctx.data)  # M40 (56)
    state, tel_logs = telecom_phase.demand_month(state, ctx.rng, ctx.balance, ctx.data)  # M53 (62)
    state, fin_logs = finserv_phase.demand_month(state, ctx.rng, ctx.balance, ctx.data)  # M54
    state, media_logs = media_phase.demand_month(state, ctx.rng, ctx.balance, ctx.data)  # M55
    space_logs = [*space_logs, *tel_logs, *fin_logs, *media_logs]
    going_live = products.regions_going_live(state, ctx.data)  # M9 (19.5)
    state, launched = launch_ready(state, ctx.balance, ctx.data)  # rival startups (M5, 15.4)
    state, arriving, arrived = found_entrants(state, ctx.rng, ctx.balance, ctx.data)  # M8 (18.7)
    state, founding, founded = found_startups(state, ctx.rng, ctx.balance, ctx.data)
    # M72 (ruling 7): incumbents founded after the start arrive in their founding month
    state, opening, opened = incumbent_arrivals(state, ctx.rng, ctx.balance, ctx.data)
    state = incumbent_launches(state, ctx.balance, ctx.data)  # M50: a 2008 game's later launches
    state = follow_revenue(state, ctx.balance, ctx.data)  # M72: headcount follows revenue
    state, exits = incumbent_exits(state, ctx.balance, ctx.data)  # M50b: the 2000 world's exits
    # M37 (52.3): each January from 2040, rival leaders hand over and short markets get entrants
    state, successions = dynasty_rivals.leaders_month(state, ctx.rng, ctx.balance, ctx.data)
    state, entering, entered = dynasty_rivals.entrants_month(state, ctx.rng, ctx.balance, ctx.data)
    moves = ctx.rival_moves + launched + arrived + founded + opened + entered + exits
    ctx = replace(ctx, state=state, rival_moves=moves).post(
        *arriving, *founding, *opening, *entering
    )
    return ctx.log(*going_live, *car_logs, *space_logs, *successions)


def stage_checks(ctx: TurnContext) -> TurnContext:
    """Stage 0 -> 1 on the first hire (formulas.md section 7); stages 2 and 3 from ARR (11.11);
    the board's monthly confidence, meetings and removal vote (14.6)."""
    return _run_slot("checks", ctx)


@_step("checks")
def p10_stages(ctx: TurnContext) -> TurnContext:
    state = phases.first_hire_stage(ctx.state)
    state, logs = products.arr_stages(state, ctx.revenue, ctx.balance)
    state, funded = insolvency.funding_stages(state, ctx.balance)  # M4 (14.8)
    logs = (*logs, *funded)
    cash = {c.id: account_balance(ctx.balances, c.id, CASH) for c in state.ledger_companies()}
    state, board = board_month(state, cash, ctx.balance, ctx.data, ctx.rng)  # M4 (14.6)
    # M37 (52.4): each January from 2040, the founder's lifetime
    state, life = lifetime_month(state, ctx.rng, ctx.balances, ctx.balance, ctx.data)
    return replace(ctx, state=state).log(*logs, *board, *life)


def snapshot_and_month_end_report(ctx: TurnContext) -> TurnContext:
    return _run_slot("report", ctx)


@_step("report")
def p11_month_end(ctx: TurnContext) -> TurnContext:
    snaps = []
    items = []
    types = {a.code: a.type for a in ctx.data.accounts}
    for company in ctx.state.ledger_companies():  # incumbents have no books until M5
        closing = account_balance(ctx.balances, company.id, CASH)
        # Burn: net cash used before financing over the month (14.1; M8r finding 7).
        lines = _company_lines(ctx, company.id)
        flow = ctx.prior_flow.get(company.id, 0) + cash_before_financing(lines, types)
        morale = [
            ctx.state.person_state(e.person_id).morale
            for e in ctx.state.staff(company.id)
            if not ctx.state.person(e.person_id).is_founder
        ]
        known = [m for m in morale if m is not None]
        snaps.append(
            CompanySnapshot(
                company_id=company.id,
                cash_cents=closing,
                monthly_burn_cents=max(-flow, 0),
                headcount=len(ctx.state.staff(company.id)),
                payroll_cents=ctx.payroll.get(company.id, 0),
                avg_morale=sum(known) / len(known) if known else None,
                mrr_cents=ctx.revenue.get(company.id, 0),
                arr_cents=products.arr_of(ctx.revenue.get(company.id, 0)),
                founder_bp=founder_bp(ctx.state, company.id),
                board_confidence=average_confidence(ctx.state, company.id),
            )
        )
        items.append(
            LogItem(
                turn=ctx.turn,
                company_id=company.id,
                kind="month_end",
                message=f"{format_turn(ctx.turn)} closed for {company.name}",
            )
        )
    # MRR at each month end feeds investors' growth and the board (M4, 14.3).
    state = remember_shares(ctx.state, ctx.balance)  # rivals' share memory (M5, 15.3)
    keep = 2 * ctx.balance.finance.growth_window_months + 1
    revenue = dict(ctx.revenue)
    held = holding_of(state)
    if held is not None:  # M16 (31.2): the holding company's revenue is its group's
        group = group_companies(state, held.company_id)
        revenue[held.company_id] = sum(ctx.revenue.get(c.id, 0) for c in group)
    state = with_companies(  # M45: one state update for every company's MRR
        state,
        [
            replace(company, mrr_history=(*company.mrr_history, revenue.get(company.id, 0))[-keep:])
            for company in state.ledger_companies()
        ],
    )
    state = _rival_op_history(state, ctx, types)  # M14 (28.1): rivals' V_f margin
    state = _debt_history(state, ctx, types)  # M10 (20.3): covenants read completed months
    state = _holding_history(state, ctx, types)  # M16 (31.2): the listed group's margin
    state = ceo_knowledge_month(state, ctx.rng, ctx.balance, ctx.data)  # M15b addendum 11
    state = judge_scenario(state, ctx.balances, ctx.balance, ctx.data)  # M15b (30.3)
    state, ranked = publish_rankings(state, ctx.balance, ctx.data)  # M15b (30.4)
    items += ranked
    items += month_stories(ctx.start, state, ctx.balance)  # M15b addendum 12
    state = snapshot_scores(state, ctx.balances, ctx.balance, ctx.data)  # M15b (30.1)
    # M10b (23.2): the month's choices in one line; modifiers whose last month this was expire.
    expiring = tuple(m for m in state.modifiers if m.end_turn <= state.turn + 1)
    summary = month_choices(state, expiring, state.player.id, ctx.balance)
    state, _ = expire_modifiers(state)
    if summary:
        items.append(inbox_item(ctx.turn, state.player.id, "choices_month", summary=summary))
    ctx = replace(
        ctx,
        state=state,
        snapshot=TurnSnapshot(turn=ctx.turn, companies=tuple(snaps)),
        product_months=products.month_history(ctx.state, ctx.flows, ctx.data, ctx.balance),
    )
    news = tuple(visible_moves(state, ctx.rival_moves))  # M63 (68.7): untold approaches
    return ctx.log(*items, *market_news(state, news))  # M5 (15.5)


def _rival_op_history(
    state: GameState, ctx: TurnContext, types: Mapping[str, AccountType]
) -> GameState:
    """Rivals' operating result for the month just ended (M14, 28.1): V_f's trailing margin.
    The player's is `_debt_history`'s."""
    keep = ctx.balance.ipo.trailing_months + 1
    return with_companies(  # M45: one state update for every rival
        state,
        [
            replace(
                company,
                op_history=(*company.op_history, _month_operating(ctx, company.id, types))[-keep:],
            )
            for company in state.rivals()
        ],
    )


def _company_lines(ctx: TurnContext, company_id: int) -> list[tuple[int, AccountCode, Cents]]:
    """(turn, account, amount) of the company's lines in the turn's entries, in order, from an
    index kept with the entries (M45: each company's figures scanned every entry)."""
    entries = ctx.entries

    def index() -> dict[int, tuple[tuple[int, AccountCode, Cents], ...]]:
        out: dict[int, list[tuple[int, AccountCode, Cents]]] = {}
        for e in entries:
            mine = out.setdefault(e.entity_id, [])
            mine.extend((e.turn, line.account, line.amount) for line in e.lines)
        return {k: tuple(v) for k, v in out.items()}

    return list(from_inputs(entries, "lines_by_company", index).get(company_id, ()))


def _month_operating(ctx: TurnContext, company_id: int, types: Mapping[str, AccountType]) -> int:
    """The month's operating result so far: the turn's entries plus actions before Continue
    (as `_debt_history`)."""
    lines = _company_lines(ctx, company_id)
    prior = ctx.prior_operating.get(company_id, 0)
    return profit_and_loss(lines, types, ctx.turn, ctx.turn).operating_result + prior


def _holding_history(
    state: GameState, ctx: TurnContext, types: Mapping[str, AccountType]
) -> GameState:
    """The holding company's operating result for the month: its group's (M16, 31.2), for the
    listed group's trailing margin (25.3)."""
    held = holding_of(state)
    if held is None:
        return state
    company = state.company(held.company_id)
    result = sum(_month_operating(ctx, c.id, types) for c in group_companies(state, company.id))
    keep = ctx.balance.ipo.trailing_months + 1
    return with_company(state, replace(company, op_history=(*company.op_history, result)[-keep:]))


def _debt_history(
    state: GameState, ctx: TurnContext, types: Mapping[str, AccountType]
) -> GameState:
    """The player's operating result and burn for the month just ended (M10, 20.3): the
    turn's entries plus what actions posted before Continue. The operating result classifies
    the whole month's ledger by account (14.1: interest sits below it; M10r finding 1); burn
    is cash before financing (M8r finding 7)."""
    company = state.player
    lines = _company_lines(ctx, company.id)
    prior = ctx.prior_operating.get(company.id, 0)
    result = profit_and_loss(lines, types, ctx.turn, ctx.turn).operating_result + prior
    burn = max(-(ctx.prior_flow.get(company.id, 0) + cash_before_financing(lines, types)), 0)
    keep = ctx.balance.debt.bank.profit_months + ctx.balance.debt.bank.covenant_profit_months
    keep = max(keep, ctx.balance.ipo.trailing_months)  # M13 (25.1): four quarters
    company = replace(
        company,
        op_history=(*company.op_history, result)[-keep:],
        burn_history=(*company.burn_history, burn)[-keep:],
    )
    return with_company(state, company)


def event_director_requests(ctx: TurnContext) -> TurnContext:
    """Phase 12: candidates expire, open searches deliver next month's batches, and the
    event director queues next month's events (16.1) and the month's read-only texts (16.8)."""
    return _run_slot("requests", ctx)


@_step("requests")
def p12_candidates(ctx: TurnContext) -> TurnContext:
    state = phases.expire_candidates(ctx.state)
    state, arrivals = phases.candidate_batches(state, ctx.rng, ctx.balance, ctx.data)
    return ctx.put("p12_state", state).put("p12_arrivals", arrivals)


@_step("requests")
def p12_replace_offers(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M14b (29.5): Replace plans' recruiters screen their batch and offer at once.
    state, replace_entries, replace_logs = replace_offers(
        state, ctx.rng, ctx.balance, ctx.data, ctx.balances
    )
    ctx = ctx.post(*replace_entries).log(*replace_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_press(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M14b (29): feuds, promises and credibility; the month's press moments are queued.
    state, press_logs = press_month(state, ctx.rng, ctx.balance, ctx.data, ctx.rival_moves)
    ctx = ctx.log(*press_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_founder(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M24 (32): stress, persona, the foundation's grants, lobbying and scandals.
    state, founder_entries, founder_logs = founder_month(
        state,
        ctx.start or ctx.state,
        ctx.rng,
        ctx.balance,
        ctx.data,
        holiday=ctx.decisions.holiday,
        cash_cents=account_balance(ctx.balances, state.player.id, CASH),
    )
    ctx = ctx.post(*founder_entries).log(*founder_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_investing(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M26 (37): startups' rounds, the founder's stakes, trades, dividends, the market index,
    # the family office and net worth.
    state, investing_entries, investing_logs = investing_month(
        state, ctx.entries, ctx.rng, ctx.balances, ctx.balance, ctx.data
    )
    ctx = ctx.post(*investing_entries).log(*investing_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_geopolitics(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M22 (39): licences, listings, next month's tension and the rules it announces.
    state, geo_logs = geopolitics.month_end(state, ctx.rng, ctx.balance, ctx.data)
    ctx = ctx.log(*geo_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_regulation(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M34 (48): duties, compliance, designations, investigations and structural orders.
    state, reg_entries, reg_logs = regulation_month(
        state, ctx.rng, ctx.balances, ctx.balance, ctx.data, ctx.entries
    )
    ctx = ctx.post(*reg_entries).log(*reg_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_medical(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M41 (50): studies, reviews, coverage and adoption, quality, inspections and recalls.
    state, med_entries, med_logs = medical_month(state, ctx.rng, ctx.balance, ctx.data)
    ctx = ctx.post(*med_entries).log(*med_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_pharma(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    # M42 (55.1-55.5): rules, rivals' approvals, assets, trials, reviews, plants and quality.
    state, rx_entries, rx_logs = pharma_month.events_month(state, ctx.rng, ctx.balance, ctx.data)
    ctx = ctx.post(*rx_entries).log(*rx_logs)
    return ctx.put("p12_state", state)


@_step("requests")
def p12_director(ctx: TurnContext) -> TurnContext:
    state = cast(GameState, ctx.get("p12_state"))
    arrivals = cast(tuple[LogItem, ...], ctx.get("p12_arrivals"))
    player = state.player.id
    state, requests = direct(
        state,
        ctx.start or ctx.state,
        ctx.rng,
        ctx.balance,
        ctx.data,
        account_balance(ctx.balances, player, CASH),
        ctx.revenue.get(player, 0),
        ctx.rival_moves,
    )
    # M76 (70): handovers, vacancies, stalls and the month's staff, after the director has
    # judged the month's exits and before the digest says who runs what
    state, succession_logs = succession_month(state, ctx.rng, ctx.balance, ctx.data)
    ctx = ctx.log(*succession_logs)
    texts = text_requests(ctx.log_items, player, ctx.turn)
    # M27a (40.4): the month's digest, with an LLM-worded opening; older records leave the state.
    digest = digest_item(state, ctx.turn, ctx.balance, ctx.data)
    if digest is not None:
        ctx = ctx.log(digest)
        texts = (*texts, TextRequest("digest", player, ctx.turn))
    if state.area_decisions:
        keep = ctx.turn - DECISION_MEMORY
        state = state.evolve(area_decisions=tuple(d for d in state.area_decisions if d.turn > keep))
    ctx = replace(ctx, state=state, event_requests=requests, text_requests=texts)
    return ctx.log(*arrivals)


def text_requests(logs: tuple[LogItem, ...], player: int, turn: int) -> tuple[TextRequest, ...]:
    """16.8: headlines every month; minutes after a quarterly board meeting; an exit line
    for each resignation; each executive's quarterly report (24.3), all for the player."""
    out = [TextRequest("headlines", player, turn)]
    mine = [i for i in logs if i.company_id == player]
    if any(i.template == BOARD_MEETING for i in mine):
        out.append(TextRequest("minutes", player, turn))
    out += [
        TextRequest("exit_line", player, turn, i.link_id)
        for i in mine
        if i.template == RESIGNED and i.link_id is not None
    ]
    out += [
        TextRequest("exec_report", player, turn, i.link_id)
        for i in mine
        if i.template == EXEC_REPORT and i.link_id is not None
    ]
    out += [  # M15b addendum 12: rival CEO pieces, one per rival a month
        TextRequest("rival_story", player, turn, i.link_id)
        for i in mine
        if i.template == STORY and i.link_id is not None
    ]
    return tuple(out)


DECISION_MEMORY: Final = 13  # tunable-exempt: months of area decisions kept (a year's record)


PHASES: Final[tuple[tuple[str, Phase], ...]] = (
    ("apply_player_decisions", apply_player_decisions),
    ("rival_decisions", rival_decisions),
    ("research_progress", research_progress),
    ("production_and_capacity", production_and_capacity),
    ("sales_revenue_churn", sales_revenue_churn),
    ("payroll_and_operating_costs", payroll_and_operating_costs),
    ("financing", financing),
    ("people_updates", people_updates),
    ("market_and_macro_update", market_and_macro_update),
    ("stage_checks", stage_checks),
    ("snapshot_and_month_end_report", snapshot_and_month_end_report),
    ("event_director_requests", event_director_requests),
)


def advance_turn(
    state: GameState,
    decisions: Decisions,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    ledger_balances: LedgerBalances,
    *,
    prior_flow: Mapping[int, Cents] | None = None,
    prior_operating: Mapping[int, Cents] | None = None,
    block_major: bool = False,
) -> TurnResult:
    """Resolve turn `state.turn` and return the next state plus everything to persist.
    `prior_flow`: cash from operating and investing that this month's actions already moved,
    per company (from the ledger), so the stored burn covers the whole month (14.1; M8r).
    `prior_operating`: the operating result of those entries, classified by account, for the
    debt history (M10r finding 1).
    `block_major`: the player is at the controls, so open major events block Continue too
    (23.1, M10b); otherwise (Holiday, scripts) they take their first choice in phase 1."""
    data = dated(data, balance, state.turn)  # M72: the year's salary bands (tst/sim/wages.py)
    if state.ended:
        raise GameOverError(f"the game is over ({state.save_meta.game_state.replace('_', ' ')})")
    check_can_play(state, balance)  # M37 (52.1): a standard campaign ends in December 2039
    for event in state.open_events(state.player.id):
        if event.severity == "critical" and event.status == "open":
            raise CriticalEventOpenError(
                f"answer the critical event {event.title or event.template_id!r} first", event.id
            )
    routine = answered_for_player(state, balance)  # owners answer these (M27a, 40.5)
    blocking = (
        tuple(e for e in blocking_events(state) if e.id not in routine) if block_major else ()
    )
    proposals = state.pending_proposals(state.player.id) if block_major else ()
    pitches = state.pending_pitches(state.player.id) if block_major else ()  # M13b (27.1)
    if blocking or proposals or pitches:
        raise EventsOpenError(
            blocking_message(len(blocking), len(proposals) + len(pitches)),
            tuple(e.id for e in blocking),
            tuple(p.id for p in proposals),
            tuple(p.id for p in pitches),
        )
    ctx = TurnContext(
        state=state,
        decisions=decisions,
        rng=rng,
        balance=balance,
        data=data,
        opening_balances=ledger_balances,
        balances=dict(ledger_balances),
        start=state,
        prior_flow=prior_flow or {},
        prior_operating=prior_operating or {},
        at_controls=block_major,
    )
    for _name, phase in PHASES:
        ctx = phase(ctx)
    if ctx.snapshot is None:
        raise RuntimeError("snapshot phase did not run")
    # Founder and delegate energy reset for the new month after phase 12 (ADR-0014).
    final = phases.reset_energy(ctx.state, balance, data)
    founder = final.founder_of(final.player.id)
    bonus = energy_next_month(ctx.state, founder.id) if founder else 0
    if founder is not None and bonus:  # events' energy_delta, next month (16.3)
        ps = final.person_state(founder.id)
        final = with_person_state(final, replace(ps, energy=max(0, (ps.energy or 0) + bonus)))
    final = next_budget(final, balance)  # M24 (32.1): the burnout cut; the month's budget
    return TurnResult(
        new_state=close_at_final(replace(final, turn=state.turn + 1), balance),  # M37 (52.1)
        ledger_entries=ctx.entries,
        log_items=file_with_digest(ctx.state, ctx.log_items, ctx.balance),  # M27a (40.4)
        snapshot=ctx.snapshot,
        event_requests=ctx.event_requests,
        delegate_actions=ctx.delegate_actions,
        product_months=ctx.product_months,
        rival_moves=ctx.rival_moves,
        text_requests=ctx.text_requests,
        division_months=ctx.division_months,
    )
