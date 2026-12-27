"""What next: the Overview's short list of what to do now (docs/formulas.md 42.3; M29).

Pure and read-only, beside the COO's briefing (`coo.py`, 17.3), which it extends: the most
urgent risk first (a critical event set aside, a covenant in breach, short runway), then
proposals and pitches waiting for the founder, then the briefing's other issues, then
systems that unlocked this month. Uses only what the player can see; no energy. M71: open
offers with their deadlines come right after the risk (`tst.sim.offers`).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from simcore.kernel.money import Cents

from tst.sim.alerts import alerts
from tst.sim.automation.succession import (
    WHY,
    at_risk,
    full_name,
    joined,
    label,
    proposals,
    ready_deputy,
    ready_detail,
    ready_products,
    unowned_text,
    vacancies,
)
from tst.sim.calendar import MONTHS_PER_YEAR as MONTHS
from tst.sim.coo import Issue, briefing
from tst.sim.data_models import Balance, GameData
from tst.sim.finance.debt import covenants
from tst.sim.offers import open_offers
from tst.sim.state import GameState
from tst.sim.unlocks import System

KEPT: frozenset[str] = frozenset({"no_owner", "automation_stalled"})  # M76 (70.2): always shown
MAX_ITEMS = 5  # tunable-exempt: the panel's length, fixed by the spec (42.3)


@dataclass(frozen=True, slots=True)
class Item:
    key: str  # risk_event | risk_covenant | runway | offer | proposal | pitch | <briefing> | unlock
    text: str
    link_kind: str  # a coo LinkKind, or "proposal", "pitch", "guide", "screen" (M65), "deals"
    link_id: int | None = None
    link_key: str | None = None  # a systems key for "guide" and "screen"


def _risk(state: GameState, cash: Cents, balance: Balance) -> Item | None:
    cid = state.player.id
    for event in state.open_events(cid):
        if event.severity == "critical" and event.status == "open":
            return Item(
                "risk_event",
                f"A critical decision is waiting: {event.title or 'untitled'}.",
                "event",
                event.id,
            )
    for loan in state.loans:
        if loan.company_id != cid or loan.status != "active":
            continue
        for c in covenants(state, loan, cash, balance):
            if not c.holds:
                return Item(
                    "risk_covenant",
                    f"A loan covenant is in breach: {c.description.lower()}.",
                    "finance",
                )
    return None


def _from_issue(issue: Issue) -> Item:
    return Item(issue.key, issue.text, issue.link_kind, issue.link_id)


def stalled_items(state: GameState, balance: Balance) -> list[Item]:
    """M76 (70.2): owned areas that do nothing, in one line."""
    stalls = [
        x for x in state.succession.stalls if state.area_owner(x.company_id, x.area) is not None
    ]
    if not stalls:
        return []
    why = "; ".join(
        f"{label(state, x.company_id, x.area, balance)} has {WHY[x.reason]}" for x in stalls
    )
    return [Item("automation_stalled", f"Nothing is happening: {why}.", "automation")]


def risk_items(state: GameState, balance: Balance) -> list[Item]:
    """M76 (70.4): each area owner likely to leave, their areas, and who would take over."""
    out = []
    for r in at_risk(state, balance):
        theirs = [label(state, c, a, balance) for c, a in r.areas]
        covered = [
            o
            for o in state.area_owners
            if o.person_id == r.person_id and ready_deputy(state, o, balance) is not None
        ]
        why = " and ".join(
            w
            for w, holds in (
                ("is unhappy", r.low_morale),
                ("has a rival's offer", r.approached),
            )
            if holds
        )
        after = (
            "their deputy would take over"
            if len(covered) == len(theirs)
            else f"name a deputy for {'it' if len(theirs) == 1 else 'them'}"
        )
        out.append(
            Item(
                "delegate_at_risk",
                f"{full_name(state, r.person_id)}, who runs {joined(theirs)}, {why}: {after}.",
                "person",
                r.person_id,
            )
        )
    return out


def launch_items(state: GameState, balance: Balance, data: GameData) -> list[Item]:
    """M76 (70.4): products with nothing left before their launch but, at most, prices."""
    return [
        Item(
            "launch_ready",
            f"{r.product.name} is ready to launch: {ready_detail(r)}.",
            "product",
            r.product.id,
        )
        for r in ready_products(state, balance, data)
    ]


def deputy_items(state: GameState, balance: Balance) -> list[Item]:
    """M76 (70.1): deputies the owners proposed, waiting for the player's answer."""
    waiting = proposals(state, balance)
    if not waiting:
        return []
    areas = joined(label(state, d.company_id, d.area, balance) for d in waiting)
    text = (
        f"A deputy is proposed for {areas}: agree, or name your own."
        if len(waiting) == 1
        else f"Deputies are proposed for {areas}: agree, or name your own."
    )
    return [Item("deputies_proposed", text, "automation")]


def automation_items(state: GameState, balance: Balance) -> list[Item]:
    """Areas whose owner ran out of time or budget last month, else areas the team could run
    (40.3, 40.8): at most one line each."""
    from tst.sim.automation import owners

    cid = state.player.id
    month = [d for d in state.area_decisions if d.company_id == cid and d.turn == state.turn - 1]
    short = sorted(
        {
            owners.area_def(balance, d.area).label
            for d in month
            if d.kind in ("no_time", "over_budget")
        }
    )
    if short:
        return [
            Item(
                "automation_short",
                f"{', '.join(short)} went short last month: change priorities, limits or owners.",
                "automation",
            )
        ]
    if state.player.stage < balance.exec_seats.stage:
        return []
    open_areas = [
        a
        for a in owners.area_keys(balance)
        if state.area_owner(cid, a) is None
        and state.succession.vacancy(cid, a) is None  # M76: said by "no_owner"
        and owners.eligible_people(state, cid, a, balance)
    ]
    if not open_areas:
        return []
    n = len(open_areas)
    return [
        Item(
            "automation_open",
            f"Your team could run {n} area{'s' if n != 1 else ''} for you: see Automation.",
            "automation",
        )
    ]


# --- M65: one line per v3-v6 system, from what the player can see -----------------------------


def _region(data: GameData, key: str) -> str:
    try:
        return data.region(key).label
    except KeyError:
        return key


def _screen(key: str, text: str, system: str) -> Item:
    return Item(key, text, "screen", link_key=system)


def _regulation(state: GameState, cid: int, data: GameData) -> Item | None:
    from tst.sim.regulation import data as rdata

    for case in sorted(state.reg_cases, key=lambda c: c.id):
        if case.company_id == cid and case.outcome == "open":
            name = rdata.file(data).regulator(case.regulator).name
            return _screen(
                "regulation_case",
                f"{name}'s case about {case.market} is open: see where it stands.",
                "regulation",
            )
    designated = {d.regime for d in state.designations if d.company_id == cid}
    for w in sorted(state.designation_warnings, key=lambda w: (w.turn, w.regime)):
        # a warning is repeated each December while the company stays near the test
        if w.company_id == cid and w.regime not in designated and w.turn > state.turn - MONTHS:
            regime = next(r for r in rdata.file(data).regimes if r.key == w.regime)
            return _screen(
                "regulation_warning",
                f"You were warned you may be designated under {regime.name}: "
                "check how close you are to its test.",
                "regulation",
            )
    return None


def _platforms(state: GameState, cid: int) -> Item | None:
    mine = {p.id for p in state.products if p.company_id == cid}
    if any(x.product_id in mine and x.status == "removed" for x in state.platform_listings):
        return _screen(
            "platform_removed",
            "A product of yours was removed from a store: appeal or change it.",
            "platforms",
        )
    return None


def _fabs(state: GameState, cid: int) -> Item | None:
    for fab in sorted(state.fabs, key=lambda f: f.facility_id):
        if fab.company_id == cid and fab.tools > 0 and fab.tools_turn is None:
            return _screen(
                "fab_tools",
                f"Your {fab.node} fab waits for its EUV tools: see the order queue.",
                "equipment",
            )
    return None


def _power(state: GameState, cid: int, data: GameData) -> Item | None:
    sites = {f.region for f in state.facilities if f.company_id == cid and f.status == "live"}
    covered = {p.region for p in state.ppas if p.company_id == cid and p.status == "active"}
    hit = sorted({o.region for o in state.grid_outages if o.turn == state.turn - 1} & sites)
    for region in hit:
        if region not in covered:
            return _screen(
                "power_outage",
                f"A grid outage hit your sites in {_region(data, region)} last month: "
                "a power contract or a plant of your own protects them.",
                "power",
            )
    return None


def _telecom(state: GameState, cid: int, data: GameData) -> Item | None:
    t = state.telecom
    built = {r.region for r in t.radios if r.company_id == cid}
    for lic in sorted(t.licences, key=lambda x: x.id):
        if lic.company_id == cid and lic.status == "active" and lic.region not in built:
            return _screen(
                "telecom_idle",
                f"You hold spectrum in {_region(data, lic.region)} with no network on it: "
                "build one before its coverage obligation falls due.",
                "telecom",
            )
    return None


def _currency(state: GameState, cid: int, balance: Balance, data: GameData) -> Item | None:
    if data.fx is None:
        return None
    from tst.sim.fx.cfo import foreign_share

    fx = state.fx
    hedged = any(h.company_id == cid and h.status == "open" for h in fx.hedges) or any(
        p.company_id == cid for p in fx.programmes
    )
    share = foreign_share(state, cid)
    if not hedged and share >= balance.fx.unlock_share:
        return _screen(
            "currency_unhedged",
            f"{share:.0%} of your revenue is earned abroad and none of it is hedged.",
            "currency",
        )
    return None


def _banks(state: GameState, cid: int, balance: Balance, data: GameData) -> Item | None:
    if data.finserv is None:
        return None
    from tst.sim.finserv import banks

    for bank in sorted(state.finserv.banks, key=lambda b: b.id):
        if bank.company_id != cid or bank.status != "chartered":
            continue
        if bank.restricted or banks.ratio(bank, data) < banks.requirement(
            bank, state.turn, data, balance
        ):
            return _screen(
                "bank_capital",
                f"Your bank in {_region(data, bank.region)} is below its capital requirement: "
                "add capital or slow its lending.",
                "finserv",
            )
    return None


def _media(state: GameState, cid: int) -> Item | None:
    for title in sorted(state.media.titles, key=lambda t: t.id):
        if (
            title.company_id == cid
            and title.stage == "development"
            and title.lead_person_id is None
        ):
            return _screen(
                "media_lead",
                f"{title.name} has no creative lead: sign one before it goes further.",
                "studio",
            )
    return None


def _family(state: GameState, balance: Balance) -> Item | None:
    family = state.family
    if family is None:
        return None
    if family.succession_open is not None:
        return _screen("family_succession", "A succession choice is waiting for you.", "family")
    if family.partner_since is not None and family.relationship < balance.family.strain_below:
        return _screen(
            "family_strain",
            "Your relationship is under strain: give your family more time.",
            "family",
        )
    return None


def system_items(state: GameState, balance: Balance, data: GameData) -> list[Item]:
    """M65: at most one line for each v3-v6 system the player is in, from its visible state
    (cases and warnings, store removals, fab tools, grid outages, idle spectrum, unhedged
    revenue, bank capital, titles without a lead, family strain)."""
    cid = state.player.id
    found = (
        _regulation(state, cid, data),
        _platforms(state, cid),
        _fabs(state, cid),
        _power(state, cid, data),
        _telecom(state, cid, data),
        _currency(state, cid, balance, data),
        _banks(state, cid, balance, data),
        _media(state, cid),
        _family(state, balance),
    )
    return [i for i in found if i is not None]


def _first(items: list[Item]) -> tuple[Item, ...]:
    """The first MAX_ITEMS, but never without a KEPT item: it takes the last one's place
    (M76: five rivals' offers in a month hid three areas left without an owner)."""
    kept = [n for n, i in enumerate(items) if i.key in KEPT]
    others = [n for n, i in enumerate(items) if i.key not in KEPT][: MAX_ITEMS - len(kept)]
    return tuple(items[n] for n in sorted([*kept, *others]))


def what_next(
    state: GameState,
    cash: Cents,
    balance: Balance,
    data: GameData,
    unlocked_now: Iterable[System] = (),
) -> tuple[Item, ...]:
    """Up to MAX_ITEMS items, most urgent first. `unlocked_now`: systems announced this
    month (the unlock inbox items of the current turn)."""
    cid = state.player.id
    items: list[Item] = []
    risk = _risk(state, cash, balance)
    if risk is not None:
        items.append(risk)
    # M71 (P1): every open offer with its deadline, soonest first, from the month it arrives
    for offer in open_offers(state, balance):
        items.append(
            Item(
                "offer",
                f"{offer.text}: {offer.deadline_text(state.turn)}.",
                offer.link_kind,
                offer.link_id if offer.link_kind == "person" else None,
            )
        )
    # M71 (sub-task 2): capital, cash, unstaffed products and idle assets, while they last
    found = [
        a
        for a in alerts(state, cash, balance, data)
        if a.kind != "idle_network" or (a.idle_months or 0) >= balance.holiday.idle_months
    ]
    vacant = vacancies(state, balance)  # M76 (70.2): one line for them all, at the first's place
    for a in found:
        if a.kind == "no_owner":
            if all(i.key != "no_owner" for i in items):
                items.append(Item(a.kind, unowned_text(state, vacant, balance), a.link_kind))
            continue
        items.append(Item(a.kind, a.text, a.link_kind, a.link_id, a.link_key))
    rotting = {a.link_id for a in found if a.kind == "unstaffed"}
    capital = any(a.kind in ("capital_breach", "capital_near") for a in found)
    items += risk_items(state, balance)  # M76 (70.4)
    items += stalled_items(state, balance)  # M76 (70.2)
    items += launch_items(state, balance, data)  # M76 (70.4)
    for p in state.pending_proposals(cid):
        items.append(Item("proposal", f"A proposal waits for your answer: {p.text}", "org"))
    for pitch in state.pending_pitches(cid):
        items.append(Item("pitch", f"A pitch waits for your answer: {pitch.title}.", "org"))
    unhappy = {r.person_id for r in at_risk(state, balance) if r.low_morale}
    for issue in briefing(state, cash, balance, data):
        if risk is not None and risk.link_kind == "event" and issue.link_id == risk.link_id:
            continue  # the same event, already first
        if issue.key == "rotting" and issue.link_id in rotting:
            continue  # the same product, already an alert
        if issue.key == "morale" and issue.link_id in unhappy:
            continue  # M76: the same person, already an owner at risk
        items.append(_from_issue(issue))
    items += deputy_items(state, balance)  # M76 (70.1)
    items += automation_items(state, balance)  # M27a (40.8; M29 follow-up 4)
    items += [  # M65; a bank's capital once only
        i for i in system_items(state, balance, data) if not (capital and i.key == "bank_capital")
    ]
    for system in unlocked_now:
        items.append(
            Item(
                "unlock",
                f"{system.label} is open now: see what it does.",
                "guide",
                link_key=system.key,
            )
        )
    return _first(items)
