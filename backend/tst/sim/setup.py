"""Game creation: the initial state and the turn-0 starting cash entry (formulas.md 8a)."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from simcore.kernel.money import Cents, pct_of

from tst.sim.calendar import TURN_ZERO, start_turn_of
from tst.sim.data_models import Balance, GameData, Scenario
from tst.sim.errors import (
    InvalidCompanyNameError,
    InvalidMissionError,
    ScenarioUnavailableError,
    UnknownCityError,
    UnknownDifficultyError,
    UnknownScenarioError,
)
from tst.sim.exploration.geology import with_geology
from tst.sim.family.setup import FamilySpec, start_family
from tst.sim.finance.setup import initial_cap_table
from tst.sim.hiring.models import NextIds, PersonState
from tst.sim.ledger import CASH, LedgerEntry
from tst.sim.modes.models import GameMode
from tst.sim.people.founder import FounderSpec, build_founder
from tst.sim.people.models import FOUNDER_ROLE, Employment, Person
from tst.sim.people.reveal import new_reveal_state
from tst.sim.products.setup import initial_market
from tst.sim.rivals.setup import setup_incumbents
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState, SaveMeta

PLAYER_COMPANY_ID: Final = 1
FOUNDER_PERSON_ID: Final = 1
FOUNDER_EMPLOYMENT_ID: Final = 1
FOUNDER_LEVEL: Final = "exec"
MISSION_SIZE: Final = 2  # interests in a company mission (formulas.md section 7)
DEFAULT_FOUNDER: Final = FounderSpec(background="engineer")  # CLI and API default
START_TURN: Final = 0
START_STAGE: Final = 0  # solo founder (spec section 3)
FIRST_PRODUCT_ID: Final = 1  # incumbents' products take the first ids (ADR-0017)
MAX_COMPANY_NAME: Final = 80  # tunable-exempt: column width of company.name


def company_mission(
    mission: tuple[str, ...] | None, founder: Person, data: GameData
) -> tuple[str, ...]:
    """Two mission interests (formulas.md section 7).

    Omitted: the founder's first two interests, ordered as in interests.yaml. Given: exactly
    two distinct, valid interest keys.
    """
    if mission is None:
        order = {key: i for i, key in enumerate(data.interest_keys)}
        return tuple(sorted(founder.interests, key=lambda k: order[k])[:MISSION_SIZE])
    if len(mission) != MISSION_SIZE or len(set(mission)) != MISSION_SIZE:
        raise InvalidMissionError(f"mission must be exactly {MISSION_SIZE} different interests")
    unknown = sorted(set(mission) - set(data.interest_keys))
    if unknown:
        raise InvalidMissionError(f"unknown mission interests {unknown}")
    return tuple(mission)


def starting_cash_cents(balance: Balance, scenario_id: str, difficulty: str) -> Cents:
    scenario = balance.scenario.get(scenario_id)
    if scenario is None:
        raise UnknownScenarioError(f"unknown scenario {scenario_id!r}")
    level = balance.difficulty.get(difficulty)
    if level is None:
        raise UnknownDifficultyError(f"unknown difficulty {difficulty!r}")
    return pct_of(scenario.starting_cash_cents, level.starting_cash_mult_bp)


def new_game(
    *,
    save_name: str,
    master_seed: int,
    scenario: Scenario,
    difficulty: str,
    company_name: str,
    founder: FounderSpec,
    balance: Balance,
    data: GameData,
    mission: tuple[str, ...] | None = None,
    hq_city: str | None = None,
    family: FamilySpec | None = None,
    start_year: int = TURN_ZERO[0],
) -> tuple[GameState, tuple[LedgerEntry, ...]]:
    """Return the turn-0 state and the opening ledger entries. The caller persists both.

    The state holds the player company, its founder (formulas.md section 5), the founder's
    employment (role founder, level exec, salary 0, equity 0), the company's exact
    knowledge of its founder, and the 2010 market with its incumbents (11.1, 11.9).

    `start_year` (ADR-0024, M50): a campaign begun before 2010 starts at a negative turn
    (January 2008 is -24) with that month's market, and records its start in `state.mode`;
    a 2010 game has no mode, exactly as before.
    """
    start_turn = start_turn_of(start_year)
    if not scenario.selectable:
        raise ScenarioUnavailableError(
            f"scenario {scenario.id!r} unlocks in {scenario.available_in}"
        )
    name = company_name.strip()
    if not name or len(name) > MAX_COMPANY_NAME:
        raise InvalidCompanyNameError(f"company name must be 1..{MAX_COMPANY_NAME} characters")

    cash = starting_cash_cents(balance, scenario.id, difficulty)
    hq = hq_city or balance.geo.default_hq_city  # M9 (19.1)
    if not data.has_city(hq):
        raise UnknownCityError(f"unknown city {hq!r}")
    rng = RngFactory(master_seed)
    person = build_founder(founder, rng, data, balance, start_turn, person_id=FOUNDER_PERSON_ID)
    person = replace(person, city=hq)  # the founder lives in the HQ city (M9)
    employment = Employment(
        id=FOUNDER_EMPLOYMENT_ID,
        person_id=person.id,
        company_id=PLAYER_COMPANY_ID,
        role=FOUNDER_ROLE,
        level=FOUNDER_LEVEL,
        salary_cents=0,
        equity_bp=0,
        start_turn=start_turn,
        end_turn=None,
        status="active",
    )
    reveal = new_reveal_state(
        observer_company_id=PLAYER_COMPANY_ID,
        person=person,
        turn=start_turn,
        rng=rng,
        data=data,
        balance=balance,
        knows_exactly=True,
    )
    market = initial_market(
        data,
        turn=start_turn,
        first_company_id=PLAYER_COMPANY_ID + 1,
        first_product_id=FIRST_PRODUCT_ID,
        home=data.city(hq).region,
        incumbent_blocks=True,  # ADR-0013 amendment (M12a)
        founded_only=True,  # M72 (ruling 7): the rest are founded in their months
    )
    state = GameState(
        save_meta=SaveMeta(
            name=save_name,
            master_seed=master_seed,
            scenario_id=scenario.id,
            difficulty=difficulty,
        ),
        turn=start_turn,
        companies=(
            CompanyState(
                id=PLAYER_COMPANY_ID,
                name=name,
                is_player=True,
                stage=START_STAGE,
                founded_turn=start_turn,
                stage_history=((START_STAGE, start_turn),),
                mission=company_mission(mission, person, data),
                hq_city=hq,
            ),
            *market.companies,
        ),
        people=(person,),
        employments=(employment,),
        reveals=(reveal,),
        person_states=(PersonState(person_id=person.id, energy=balance.founder.energy_per_month),),
        products=market.products,
        product_segments=market.product_segments,
        markets=market.markets,
        regional_markets=market.regional_markets,
        product_regions=market.product_regions,
        regional_segments=market.regional_segments,
        mode=None if start_turn == START_TURN else GameMode(kind="campaign", start_turn=start_turn),
        next_ids=NextIds(
            person=FOUNDER_PERSON_ID + 1,
            search=1,
            offer=1,
            employment=FOUNDER_EMPLOYMENT_ID + 1,
            product=market.next_product_id,
        ),
    )
    state = initial_cap_table(state, PLAYER_COMPANY_ID, person.id, scenario, rng, balance, data)
    state, rival_cash = setup_incumbents(state, rng, balance, data)  # M5 (formulas.md 15.1)
    state = with_geology(state, rng, balance, data)  # M18 (34.1): blocks and hidden deposits
    from tst.sim.vehicles.phase import new_game as vehicles_new_game

    state, car_cash = vehicles_new_game(state, balance, data)  # M38 (49.1): history to 2025
    rival_cash = (*rival_cash, *car_cash)
    from tst.sim.robotics.phase import new_game as robotics_new_game

    state, robot_cash = robotics_new_game(state, balance, data)  # M39 (53.1): history to 2025
    rival_cash = (*rival_cash, *robot_cash)
    from tst.sim.pharma.rivals import opening_cash as pharma_opening_cash

    rival_cash = (*rival_cash, *pharma_opening_cash(state, balance, data))  # M42 (55.5)
    from tst.sim.space.phase import new_game as space_new_game

    state, space_cash = space_new_game(state, balance, data)  # M40 (56): history to 2025
    rival_cash = (*rival_cash, *space_cash)
    from tst.sim.telecom.phase import new_game as telecom_new_game

    state, telecom_cash = telecom_new_game(state, balance, data)  # M53 (62): history to 2025
    rival_cash = (*rival_cash, *telecom_cash)
    from tst.sim.finserv.phase import new_game as finserv_new_game

    state, finserv_cash = finserv_new_game(state, balance, data)  # M54 (64): history to 2025
    rival_cash = (*rival_cash, *finserv_cash)
    from tst.sim.media.phase import new_game as media_new_game

    state, media_cash = media_new_game(state, balance, data)  # M55 (65): history to 2025
    rival_cash = (*rival_cash, *media_cash)
    if family is not None and family.setting != "none":  # M36 (45.1): Family none adds nothing
        state = start_family(state, family, rng, balance, data)
    entries: tuple[LedgerEntry, ...] = rival_cash
    if cash:
        entries = (
            LedgerEntry.transfer(
                turn=start_turn,
                entity_id=PLAYER_COMPANY_ID,
                memo="Starting cash",
                debit=CASH,
                credit=scenario.starting_equity_account,
                amount=cash,
            ),
            *rival_cash,
        )
    return state, entries
