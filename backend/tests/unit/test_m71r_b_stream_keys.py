"""M71r-B (review 12, finding R12-33): the kinds M67r-A's key test left out key their draws by
their data key too (ADR-0013 as amended by M67r-A), never a list position.

As tests/unit/test_m67r_a_stream_keys.py does for cities, goods and the rest: reversing a kind's
list (with an unrelated item inserted first where the model allows) leaves each entity's outcome
unchanged, and a spy factory shows the stream's key part is text_key(the entity's key), never a
small position-sized number. Each test fails if its draw site keys by a list position instead.

And an append-only guard: incumbents.yaml and entrants.yaml are still indexed by position in a
rival's stored `rival_key` ((0, i) and (1, i); ADR-0013's M12a amendment) and in
tst/sim/mna/valuation.py's listed_from, so their names are pinned in order."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

import pytest

from tests.equipment_helpers import fresh as equipment_fresh
from tests.helpers import fresh_game
from tests.regulation_helpers import REGION, owner_state
from tests.unit.test_m67r_a_stream_keys import SEED, UNRELATED, Spy, _first_with_new_key
from tst.loader import LoadedData
from tst.sim.actions import StartRound, apply_action
from tst.sim.calendar import turn_to_ym, ym_to_turn
from tst.sim.data_models import GameData
from tst.sim.equipment import data as ed
from tst.sim.equipment import queue as eq
from tst.sim.equipment.draws import ALLOCATION
from tst.sim.finance import fundraising
from tst.sim.government import draws as gov_draws
from tst.sim.government import tenders as gov_tenders
from tst.sim.ledger import CASH, USD
from tst.sim.meetings import agenda
from tst.sim.meetings.config import MEETING_KINDS
from tst.sim.power import plants
from tst.sim.regulation import cases as reg_cases
from tst.sim.regulation import data as rdata
from tst.sim.regulation import draws as reg_draws
from tst.sim.regulation import strictness as strict
from tst.sim.regulation.measure import View
from tst.sim.research import estimates
from tst.sim.research.models import ResearchLead
from tst.sim.rng import RngFactory, text_key
from tst.sim.robotics import draws as robo_draws
from tst.sim.robotics import robotaxi as rt
from tst.sim.state import GameState, with_company, with_research_lead

SMALL = 2**16  # a key part below this could be a list position; text_key is at least this
EVEN = 0.5  # a test chance the draws decide


def _spying(monkeypatch: pytest.MonkeyPatch, module: Any) -> list[Spy]:
    """Replace `module`'s RngFactory (a draw site that builds its own factory from the save's
    seed) by Spies, returning the Spies it makes."""
    made: list[Spy] = []

    def factory(master_seed: int) -> Spy:
        made.append(Spy(master_seed))
        return made[-1]

    monkeypatch.setattr(module, "RngFactory", factory)
    return made


def _keys(spies: Iterable[Spy], name: str) -> set[tuple[int, ...]]:
    return {k for s in spies for k in s.keys(name)}


# --- governments (57.1: a year's budget growth and tenders) ------------------------------------


def _by_government(state: GameState) -> tuple[dict[tuple[str, int], float], dict[str, list[Any]]]:
    """The year's growth and tenders by government (tender ids follow the list, so dropped)."""
    growth = {(k, y): r for k, y, r in state.government_world.growth if k != UNRELATED}
    tenders: dict[str, list[Any]] = {}
    for t in state.tenders:
        if t.government != UNRELATED:
            tenders.setdefault(t.government, []).append(replace(t, id=0))
    return growth, tenders


def test_government_budgets_and_tenders_ignore_the_government_order(loaded: LoadedData) -> None:
    """A government's year (0, text_key(government), year): reversing government.yaml's list and
    inserting an unrelated government first changes no government's growth or tenders."""
    b, d = loaded.balance, loaded.game_data
    assert d.government is not None
    govs = d.government.governments
    moved = d.model_copy(
        update={
            "government": d.government.model_copy(update={"governments": _first_with_new_key(govs)})
        }
    )
    year = turn_to_ym(b.government.start_turn)[0] + 1
    state = replace(fresh_game(loaded), turn=ym_to_turn(year, 1))
    spy = Spy(SEED)
    first = gov_tenders.draw_year(state, spy, b, d)
    again = gov_tenders.draw_year(state, RngFactory(SEED), b, moved)
    assert _by_government(first) == _by_government(again)
    assert len(_by_government(first)[0]) == len(govs) and first.tenders
    budget = {k for k in spy.keys(gov_draws.STREAM) if k[0] == gov_draws.BUDGET}
    assert budget == {(gov_draws.BUDGET, text_key(g.key), year) for g in govs}
    assert all(k[1] >= SMALL for k in budget), "no position-sized key part is left"


# --- regulators (48.3 strictness paths and investigations) -------------------------------------


def _with_regulators(d: GameData, regulators: tuple[Any, ...]) -> GameData:
    reg = rdata.file(d)
    return d.model_copy(update={"regulation": reg.model_copy(update={"regulators": regulators})})


def test_regulator_strictness_ignores_the_regulator_order(
    loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A regulator's drawn strictness path (3, text_key(regulator), year - 2010): reversing
    regulation.yaml's regulators and inserting an unrelated one first moves no regulator's path."""
    b, d = loaded.balance, loaded.game_data
    regs = rdata.file(d).regulators
    moved = _with_regulators(d, _first_with_new_key(regs))
    spies = _spying(monkeypatch, strict)
    state = fresh_game(loaded)
    last = rdata.year_of(rdata.file(d).history_end_turn)
    for year in (last + 1, last + 4, last + 9):
        s = replace(state, turn=ym_to_turn(year, 6))
        for r in regs:
            assert strict.strictness(s, r, b, d) == strict.strictness(s, r, b, moved), (year, r.key)
    paths = {k[1] for k in _keys(spies, reg_draws.STREAM) if k[0] == strict.PATH}
    assert paths == {text_key(r.key) for r in regs}
    assert all(k >= SMALL for k in paths)


def _dominant_view(state: GameState, users: float = 0.9, month: int = 10**13) -> View:
    """As test_m34_regulation's view: the player holds `users` of Europe's devices, every money
    threshold met."""
    me = state.player.id
    return View(
        home=REGION,
        category_shares={("devices", REGION): {me: users}},
        users={(me, REGION): users},
        region_month={(me, REGION): month},
        world_year={me: month * 12},
    )


def test_investigation_openings_ignore_the_regulator_order(
    loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A regulator's monthly opening draw (0, text_key(regulator), *company): with the regulators
    reversed and an unrelated one first, the same seeds open the same regulators' cases. (Each
    regulator with any chance has it raised to an even one, so the draws decide.)"""
    b, d = loaded.balance, loaded.game_data
    regs = rdata.file(d).regulators
    moved = _with_regulators(d, _first_with_new_key(regs))
    state, _, _ = owner_state(loaded, turn=ym_to_turn(2026, 7))
    v = _dominant_view(state)
    real = reg_cases.chance

    def even(*args: Any, **kwargs: Any) -> float:
        return EVEN if real(*args, **kwargs) > 0 else 0.0

    monkeypatch.setattr(reg_cases, "chance", even)

    def opened(s: GameState) -> set[tuple[Any, ...]]:
        return {
            (c.regulator, c.company_id, c.conduct, c.market, c.opened_turn, c.stage)
            for c in s.reg_cases
            if c.opened_turn == state.turn and c.regulator != UNRELATED
        }

    spies: list[Spy] = []
    counts = []
    for seed in range(1, 25):
        spies.append(Spy(seed))
        first, _ = reg_cases.openings(state, spies[-1], v, b, d)
        again, _ = reg_cases.openings(state, RngFactory(seed), v, b, moved)
        assert opened(first) == opened(again), seed
        counts.append(len(opened(first)))
    assert sum(counts) > 0 and min(counts) < max(counts), "seeds must differ to tell keys apart"
    keys = {k for k in _keys(spies, reg_draws.STREAM) if k[0] == reg_draws.OPEN}
    assert keys and {k[1] for k in keys} <= {text_key(r.key) for r in regs}
    assert all(k[1] >= SMALL for k in keys)


# --- equipment generations (47.2: a quarter's allocation jitter) -------------------------------


def test_tool_allocation_ignores_the_generation_order(loaded: LoadedData) -> None:
    """A quarter's allocation jitter (0, text_key(generation)): reversing equipment.yaml's
    generations and inserting an unrelated one first allocates every order the same tools."""
    b, d = loaded.balance, loaded.game_data
    ef = ed.equipment_file(d)
    moved = d.model_copy(
        update={
            "equipment": ef.model_copy(update={"generations": _first_with_new_key(ef.generations)})
        }
    )
    state, _ = equipment_fresh(loaded, SEED, turn=ed.year_turn(2024))
    state = eq.catch_up(state, b, d)
    assert state.tool_orders, "rivals' book is open to allocate"
    spy = Spy(SEED)
    first, served, _ = eq.quarter(state, spy, b, d)
    again, _, _ = eq.quarter(state, RngFactory(SEED), b, moved)
    assert served, "the quarter delivers tools"
    assert first.tool_orders == again.tool_orders
    assert sorted(map(repr, first.tool_deliveries)) == sorted(map(repr, again.tool_deliveries))
    keys = {k for k in spy.keys("equipment") if k[0] == ALLOCATION}
    assert keys and keys <= {(ALLOCATION, text_key(g.key)) for g in ef.queued()}
    assert all(k[1] >= SMALL for k in keys)


# --- robotaxi operators (53: a rival's December city entry) ------------------------------------


def test_robotaxi_rival_entry_ignores_the_operator_order(loaded: LoadedData) -> None:
    """An operator's December entry draw (3, text_key(operator)): reversing robotics.yaml's
    operators and inserting an unrelated one first brings the same operators to the same cities."""
    b, d = loaded.balance, loaded.game_data
    assert d.robotics is not None
    taxi = d.robotics.robotaxi
    moved_taxi = taxi.model_copy(update={"operators": _first_with_new_key(taxi.operators)})
    moved = d.model_copy(
        update={"robotics": d.robotics.model_copy(update={"robotaxi": moved_taxi})}
    )
    base = fresh_game(loaded)
    spy = Spy(SEED)
    entered = 0
    for year in range(2026, 2036):
        state = replace(base, turn=ym_to_turn(year, 12))
        a = rt.december_rivals(state, spy, b, d).robotics_world.rival_cities
        z = rt.december_rivals(state, RngFactory(SEED), b, moved).robotics_world.rival_cities
        assert set(a) == {c for c in z if c.operator != UNRELATED}, year
        entered += len(a)
    assert entered > 0, "the test needs an entry to tell the keys apart"
    live = {(robo_draws.RIVAL, text_key(op.key)) for op in taxi.operators if op.ended is None}
    keys = {k for k in spy.keys("robotics") if k[0] == robo_draws.RIVAL}
    assert keys == live
    assert all(k[1] >= SMALL for k in keys)


# --- power plant types (46.2: learning rates and the SMR era) ----------------------------------


def test_plant_learning_ignores_the_plant_type_order(loaded: LoadedData) -> None:
    """The game-wide plant draws (3, text_key(type)): reversing power.yaml's plant types changes
    no type's learning rate or the SMR era's year. (An inserted type needs balance learning
    rates of its own, so this kind is only reversed.)"""
    b, d = loaded.balance, loaded.game_data
    assert d.power is not None
    types = d.power.plant_types
    moved = d.model_copy(
        update={"power": d.power.model_copy(update={"plant_types": tuple(reversed(types))})}
    )
    assert [t.key for t in reversed(types)] != [t.key for t in types]
    state = replace(fresh_game(loaded), turn=ym_to_turn(2026, 1))
    spy = Spy(SEED)
    first = plants.draw_world(state, spy, b, d).power_world
    again = plants.draw_world(state, RngFactory(SEED), b, moved).power_world
    assert first.learning and dict(first.learning) == dict(again.learning)
    assert first.smr_year == again.smr_year
    keys = {k for k in spy.keys("power") if k[0] == plants.WORLD_FAMILY}
    assert keys == {(plants.WORLD_FAMILY, text_key(t.key)) for t in types}
    assert all(k[1] >= SMALL for k in keys)


# --- investor firms (14.5: a firm's answer to a round) ----------------------------------------


def _series_a(loaded: LoadedData, seed: int) -> GameState:
    """A funded spinout (seed closed) opening a Series A at $6M ARR (test_formulas_m4c's)."""
    state = fresh_game(loaded, seed=seed, scenario="funded_spinout")
    state = with_company(state, replace(state.player, mrr_history=(50_000_000,) * 7))
    out = apply_action(
        state,
        StartRound(1, "a", 600_000_000),
        RngFactory(seed),
        loaded.balance,
        loaded.game_data,
        {(1, CASH, USD): 150_000_000},
        seq=1,
    )
    return out.new_state


def test_term_sheets_ignore_the_investor_order(loaded: LoadedData) -> None:
    """A firm's answer (round id, text_key(firm)): reversing investors.yaml and inserting an
    unrelated firm first gives every firm the same answer, valuation and amount."""
    b, d = loaded.balance, loaded.game_data
    moved = d.model_copy(update={"investors": _first_with_new_key(d.investors)})

    def sheets(s: GameState) -> dict[str, tuple[int, int]]:
        return {
            t.firm: (t.pre_money_cents, t.amount_cents)
            for t in s.term_sheets
            if t.firm != UNRELATED
        }

    spies: list[Spy] = []
    answered: set[int] = set()
    for seed in range(1, 7):
        state = _series_a(loaded, seed)
        spies.append(Spy(seed))
        first, _ = fundraising.deliver_term_sheets(state, spies[-1], b, d)
        again, _ = fundraising.deliver_term_sheets(state, RngFactory(seed), b, moved)
        assert sheets(first) == sheets(again), seed
        answered.add(len(sheets(first)))
    assert max(answered) > 0, "some firm answers"
    keys = {k for k in _keys(spies, "finance") if len(k) == 2}
    assert keys and {k[1] for k in keys} <= {text_key(firm.key) for firm in d.investors}
    assert all(k[1] >= SMALL for k in keys)


# --- meeting kinds (59: a meeting's agenda and hidden priorities) ------------------------------


def test_meetings_ignore_the_meeting_kind_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """A meeting's draws (text_key(kind), turn): with MEETING_KINDS reversed and an unrelated kind
    first, a board meeting and an earnings call open the same."""
    from tests.unit.test_m48_meetings import CASH_CENTS, LOADED, B, after_report

    state = after_report()
    seed = state.save_meta.master_seed

    def meetings(rng: RngFactory) -> dict[str, Any]:
        return {
            kind: agenda.open_meeting(state, kind, rng, B, LOADED.game_data, CASH_CENTS)
            for kind in ("board", "call")
        }

    spy = Spy(seed)
    original = meetings(spy)
    with monkeypatch.context() as m:
        m.setattr(agenda, "MEETING_KINDS", (UNRELATED, *reversed(MEETING_KINDS)))
        assert meetings(RngFactory(seed)) == original
    keys = spy.keys("meetings")
    assert {(text_key("board"), state.turn), (text_key("call"), state.turn)} <= keys
    assert all(k[0] >= SMALL for k in keys)
    for kind in MEETING_KINDS:
        assert agenda.kind_key(kind) == text_key(kind)


# --- research domains (21.7: another company's revealed lead) ----------------------------------


def test_revealed_leads_ignore_the_domain_order(
    loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lead's reveal offset (observer, company, text_key(domain)): reversing the research
    domains and inserting an unrelated one first shows every domain's lead range the same."""
    b, d = loaded.balance, loaded.game_data
    assert d.tech is not None
    domains = d.tech.domains
    moved = d.model_copy(
        update={"tech": d.tech.model_copy(update={"domains": _first_with_new_key(domains)})}
    )
    state = fresh_game(loaded)
    rival = next(c.id for c in state.companies if not c.is_player)
    for i, dom in enumerate(domains):
        state = with_research_lead(state, ResearchLead(rival, dom.key, 10.0 + i))
    spies = _spying(monkeypatch, estimates)
    me = state.player.id
    for dom in domains:
        shown = estimates.lead_range(state, me, rival, dom.key, b, d)
        assert shown == estimates.lead_range(state, me, rival, dom.key, b, moved), dom.key
    keys = _keys(spies, "lead_reveal")
    assert keys == {(me, rival, text_key(dom.key)) for dom in domains}
    assert all(k[2] >= SMALL for k in keys)


# --- incumbents and entrants are append-only ---------------------------------------------------

INCUMBENTS: tuple[str, ...] = (
    "Salesforce", "Oracle", "Zoho", "Atlassian", "Microsoft", "GitHub", "Facebook", "Zynga",
    "Evernote", "Symantec", "McAfee", "Check Point", "PayPal", "Intuit", "Fiserv", "IBM", "Nuance",
    "SAP", "Kaspersky", "Tencent", "Alibaba", "Baidu", "Infosys", "Amazon Web Services",
    "Microsoft Azure", "Rackspace", "IBM SoftLayer", "NVIDIA", "Intel", "AMD", "Qualcomm", "Apple",
    "Samsung", "Lenovo", "Dell", "HPE", "Supermicro", "Foxconn", "Pegatron", "Tesla", "BYD",
    "Volkswagen Group", "Toyota", "Hyundai-Kia", "General Motors", "Ford", "Stellantis", "Geely",
    "SAIC", "NIO", "Xiaomi", "Rivian", "Medtronic", "Johnson & Johnson MedTech", "Abbott",
    "Stryker", "Boston Scientific", "Siemens Healthineers", "GE HealthCare", "Philips",
    "Intuitive Surgical", "Dexcom", "Edwards Lifesciences", "BD", "FANUC", "ABB Robotics",
    "Yaskawa", "KUKA", "Universal Robots", "Estun", "Tesla Optimus", "Figure AI",
    "Agility Robotics", "Unitree", "UBTech", "Boston Dynamics", "Pfizer",
    "Johnson & Johnson Innovative Medicine", "Roche", "Merck & Co.", "AbbVie", "Novartis",
    "AstraZeneca", "Novo Nordisk", "Eli Lilly", "Bristol Myers Squibb", "Sanofi", "GSK", "Teva",
    "Sandoz", "Viatris", "Sun Pharma", "SpaceX", "United Launch Alliance", "Arianespace",
    "Rocket Lab", "CASC", "ISRO", "Blue Origin", "Eutelsat OneWeb", "Amazon Kuiper", "Viasat",
    "SES", "Planet Labs", "Maxar", "Verizon", "AT&T", "T-Mobile US", "Sprint", "Comcast",
    "Charter Communications", "America Movil", "Vodafone", "Vodafone Idea", "Deutsche Telekom",
    "Orange", "Telefonica", "China Mobile", "China Telecom", "China Unicom", "NTT Docomo",
    "SK Telecom", "Reliance Jio", "Bharti Airtel", "Telkomsel", "MTN Group", "Telstra", "Optus",
    "Ericsson", "Nokia", "Huawei", "ZTE", "Samsung Networks", "JPMorgan Chase", "Bank of America",
    "Wells Fargo", "Citigroup", "Silicon Valley Bank", "HSBC", "BNP Paribas", "ICBC", "HDFC Bank",
    "Itau Unibanco", "Visa", "Mastercard", "American Express", "UnionPay", "First Data",
    "Worldpay", "Adyen", "Ant Group", "Allianz", "AXA", "Generali", "Ping An",
    "Berkshire Hathaway", "MetLife", "Chubb", "Netflix", "Disney", "Warner Bros. Discovery",
    "NBCUniversal", "Paramount", "Sony", "Spotify", "Electronic Arts", "Activision Blizzard",
    "Microsoft Gaming", "Take-Two", "Ubisoft", "Nintendo", "Tencent Media", "NetEase",
    "Meta Platforms", "Twitter", "Snap", "ByteDance", "Roblox", "YouTube", "Amazon Prime Video",
    "Compaq", "Sun Microsystems", "Cisco", "Motorola", "AOL", "Yahoo", "eBay", "Google", "Netscape",
)  # fmt: skip

ENTRANTS: tuple[str, ...] = (
    "Square", "Stripe", "Plaid", "OpenAI", "Anthropic", "Google Cloud", "CoreWeave", "Cerebras",
    "Groq", "Huawei Ascend", "Airbnb", "Groupon", "WhatsApp", "Uber", "Tiny Speck", "Fortinet",
    "LinkedIn", "MySpace", "Skype", "Splunk", "Yelp", "Palo Alto Networks", "Workday", "Box",
    "Etsy", "Reddit", "Shopify", "Mint", "Tumblr", "Dropbox", "Zendesk", "Zuora", "VeriSign",
    "Excite", "Inktomi", "Ask Jeeves", "E-Loan",
)  # fmt: skip


def order_problems(pinned: tuple[str, ...], names: tuple[str, ...]) -> list[str]:
    """Why `names` is not `pinned` followed only by appended names (empty when it is)."""
    problems = []
    for i, want in enumerate(pinned):
        got = names[i] if i < len(names) else None
        if got != want:
            where = f"now at {names.index(want)}" if want in names else "removed"
            problems.append(f"position {i}: {want!r} ({where}), found {got!r}")
    return problems


@pytest.mark.parametrize(
    ("names", "flagged"),
    [
        (("a", "b", "c", "d"), False),  # unchanged
        (("a", "b", "c", "d", "e", "f"), False),  # appended
        (("a", "c", "b", "d"), True),  # reordered
        (("a", "b", "x", "c", "d"), True),  # inserted in the middle
        (("x", "a", "b", "c", "d"), True),  # inserted first
        (("a", "b", "d"), True),  # removed
        (("a", "b", "c"), True),  # the last removed
        (("a", "b", "C", "d"), True),  # renamed
    ],
)
def test_order_problems_catches_planted_changes(names: tuple[str, ...], flagged: bool) -> None:
    assert bool(order_problems(("a", "b", "c", "d"), names)) == flagged


@pytest.mark.parametrize(
    ("kind", "pinned", "names"),
    [
        ("incumbents", INCUMBENTS, lambda d: tuple(c.name for c in d.incumbents)),
        ("entrants", ENTRANTS, lambda d: tuple(e.name for e in d.entrants)),
    ],
)
def test_rival_lists_are_append_only(
    loaded: LoadedData,
    kind: str,
    pinned: tuple[str, ...],
    names: Callable[[GameData], tuple[str, ...]],
) -> None:
    """A stored rival_key (0, i) or (1, i) names the i-th incumbent or entrant (ADR-0013's M12a
    amendment; mna.valuation.listed_from): append new ones, never reorder, insert or remove.
    Pin an appended name here by adding it at the end."""
    assert order_problems(pinned, names(loaded.game_data)) == [], kind
