"""Warnings the player must not miss (M71 sub-task 2, formulas.md 42.7).

Playtest 7 (P2, P14, Pc8, Pc13): Until needed and Holiday ran on for years through an
unstaffed product, a billion dollars of idle network and a bank under its capital minimum,
with nothing flagged. Each alert here is a fact the player can see, keyed so the stop rules
(`tst.sim.modes.continue_until`, `tst.holiday`) can tell when one starts:

- `unstaffed:<product>`: a product with no team (phase 3 found nobody working on it, 11.4);
- `idle_network:<region>`: a network with sites or homes passed and no subscribers last month;
- `idle_facility:<facility>`: a data centre, fab or plant, live, that ran nothing last month;
- `capital_breach:<bank>`: a bank's capital ratio under the regulatory minimum;
- `capital_near:<bank>`: within `holiday.capital_margin` of it (the warning before a breach);
- `no_owner:<person>:<month>` (M76, 70.2): areas left without an owner when that person left;
- `key_exits:<month>` and `headcount_fall:<month>` (M76, 70.3): enough senior people gave notice
  within a quarter, or staff fell 15% within six months, as `succession.health` found;
- `cash_low`: cash under `holiday.cash_months` of this month's projected costs;
- `runway:<months>` (M78, 72.5): warned at that runway beside a profitable bank or subsidiary.

`idle_months` says how long an idle asset has been idle when the state can tell (a network's
monthly history); a facility's idle run is counted by the stop rules month by month. Pure and
read-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from simcore.kernel.money import Cents, times

from tst.sim.automation.models import Vacancy
from tst.sim.data_models import Balance, GameData
from tst.sim.state import GameState

type AlertKind = Literal[
    "unstaffed",
    "idle_network",
    "idle_facility",
    "capital_breach",
    "capital_near",
    "cash_low",
    "no_owner",  # M76 (70.2)
    "key_exits",  # M76 (70.3)
    "headcount_fall",
    "runway",  # M78 (72.5)
]
IDLE_KINDS: frozenset[str] = frozenset({"idle_network", "idle_facility"})
SUBSCRIBER_EPS = 0.5  # tunable-exempt: fewer than half a subscriber is none


@dataclass(frozen=True, slots=True)
class Alert:
    key: str
    kind: AlertKind
    text: str
    link_kind: str  # a What next link kind: "product", "screen", "finance", "automation", "person"
    link_id: int | None = None
    link_key: str | None = None  # a systems key for "screen"
    idle_months: int | None = None  # idle alerts: consecutive idle months, when known


def _region(data: GameData, key: str) -> str:
    try:
        return data.region(key).label
    except KeyError:
        return key


def _unstaffed(state: GameState, cid: int) -> list[Alert]:
    return [
        Alert(
            f"unstaffed:{p.id}",
            "unstaffed",
            f"Nobody is working on {p.name}: give it a team or its quality falls.",
            "product",
            p.id,
        )
        for p in sorted(state.company_products(cid), key=lambda x: x.id)
        if p.rotting and p.status != "retired"
    ]


def _idle_networks(state: GameState, cid: int, data: GameData) -> list[Alert]:
    t = state.telecom
    built = {r.region for r in t.radios if r.company_id == cid} | {
        f.region for f in t.fibres if f.company_id == cid
    }
    history: dict[str, dict[int, tuple[bool, bool]]] = {}
    for m in t.months:
        if m.company_id == cid:
            history.setdefault(m.region, {})[m.turn] = (
                m.sites > 0 or m.homes_passed > 0,
                m.subscribers < SUBSCRIBER_EPS,
            )
    out: list[Alert] = []
    for region in sorted(built):
        months = history.get(region, {})
        last = months.get(state.turn - 1)
        if last is None or not (last[0] and last[1]):
            continue
        idle = 0
        while (row := months.get(state.turn - 1 - idle)) is not None and row[0] and row[1]:
            idle += 1
        out.append(
            Alert(
                f"idle_network:{region}",
                "idle_network",
                f"Your network in {_region(data, region)} has no subscribers: launch or staff a "
                "line there, or its costs run on for nothing.",
                "screen",
                link_key="telecom",
                idle_months=idle,
            )
        )
    return out


def _idle_facilities(state: GameState, cid: int, balance: Balance, data: GameData) -> list[Alert]:
    from tst.sim.facilities import compute

    kinds = balance.facility.kinds
    out: list[Alert] = []
    used: dict[int, float] = {}
    if compute.live_facilities(state, cid, balance):
        alloc = compute.allocate(state, cid, balance, data)
        for fid in alloc.capacity:
            used[fid] = alloc.own.get(fid, 0.0) + alloc.sold.get(fid, 0.0)
    fabs = {f.facility_id: f for f in state.fabs if f.company_id == cid}
    for f in sorted(state.company_facilities(cid), key=lambda x: x.id):
        if f.live_capacity(state.turn - 1) <= 0:
            continue  # not live last month: building, or closed
        label = kinds[f.kind].label if f.kind in kinds else f.kind
        if f.id in used:
            idle, screen = used[f.id] <= compute.EPS, "infrastructure"
        elif f.id in fabs:
            month = fabs[f.id].month
            idle = month is not None and month.turn == state.turn - 1 and month.run <= 0
            screen = "fabs"
        elif f.kind == "assembly_plant":
            idle, screen = f.run_units <= 0 and f.sold_units <= 0, "hardware"
        else:
            continue  # the other kinds' use is not tracked month by month
        if idle:
            out.append(
                Alert(
                    f"idle_facility:{f.id}",
                    "idle_facility",
                    f"Your {label.lower()} in {_region(data, f.region)} ran nothing last month.",
                    "screen",
                    link_key=screen,
                )
            )
    return out


def _banks(state: GameState, cid: int, balance: Balance, data: GameData) -> list[Alert]:
    if data.finserv is None:
        return []
    from tst.sim.finserv import banks

    out: list[Alert] = []
    margin = balance.holiday.capital_margin
    for bank in sorted(state.finserv.banks, key=lambda b: b.id):
        if bank.company_id != cid or bank.status != "chartered":
            continue
        ratio = banks.ratio(bank, data)
        floor = banks.minimum(state.turn, data)
        where = _region(data, bank.region)
        if ratio < floor:
            out.append(
                Alert(
                    f"capital_breach:{bank.id}",
                    "capital_breach",
                    f"Your bank in {where} is under its capital minimum ({ratio:.1%} against "
                    f"{floor:.1%}): add capital or cut lending.",
                    "screen",
                    link_key="finserv",
                )
            )
        elif ratio < floor + margin:
            out.append(
                Alert(
                    f"capital_near:{bank.id}",
                    "capital_near",
                    f"Your bank in {where} is close to its capital minimum ({ratio:.1%} against "
                    f"{floor:.1%}).",
                    "screen",
                    link_key="finserv",
                )
            )
    return out


def _cash(state: GameState, cid: int, cash: Cents, balance: Balance, data: GameData) -> list[Alert]:
    from tst.sim.hiring.phases import monthly_costs

    costs = sum(amount for _, _, amount in monthly_costs(state, cid, balance, data))
    if costs <= 0 or cash >= times(costs, balance.holiday.cash_months):
        return []
    months = balance.holiday.cash_months
    return [
        Alert(
            "cash_low",
            "cash_low",
            f"Cash is under {months} months of costs: raise money, cut costs or sell more.",
            "finance",
        )
    ]


def _no_owner(state: GameState, balance: Balance) -> list[Alert]:
    """M76 (70.2): one a leaver a month, for every area of theirs still without an owner."""
    from tst.sim.automation import succession

    left: dict[tuple[int, int], list[Vacancy]] = {}
    for v in succession.vacancies(state, balance):
        left.setdefault((v.since_turn, v.person_id), []).append(v)
    return [
        Alert(
            f"no_owner:{person}:{turn}",
            "no_owner",
            succession.unowned_text(state, rows, balance),
            "automation",
        )
        for (turn, person), rows in sorted(left.items())
    ]


def _health(state: GameState, balance: Balance) -> list[Alert]:
    """M76 (70.3): each of the engine's own notices, while What next still shows it."""
    from tst.sim.automation import succession

    out: list[Alert] = []
    now = len(state.staff(state.player.id))
    for n in succession.active_notices(state, balance):
        if n.kind == "headcount_fall":
            out.append(
                Alert(
                    f"headcount_fall:{n.turn}",
                    "headcount_fall",
                    f"Headcount has fallen from {n.was} to {now}: hire, or find out why.",
                    "person",
                )
            )
        else:
            months = balance.succession.key_exit_months
            out.append(
                Alert(
                    f"key_exits:{n.turn}",
                    "key_exits",
                    f"{n.ref_id} key people have given notice within {months} months: "
                    "find out why before more follow.",
                    "person",
                )
            )
    return out


def _runway(state: GameState, cid: int) -> list[Alert]:
    """M78 (72.5): the runway warnings given and still standing."""
    return [
        Alert(
            f"runway:{w.months}",
            "runway",
            f"Warned at {w.months} month{'s' if w.months != 1 else ''} of cash beside a profitable "
            "business: bring up a dividend, sell a stake, borrow against it or sell it.",
            "finance",
        )
        for w in state.scale.warned(cid)
    ]


def alerts(state: GameState, cash: Cents, balance: Balance, data: GameData) -> tuple[Alert, ...]:
    """Every current alert of the player's, in a fixed order (capital and cash first)."""
    cid = state.player.id
    return (
        *_banks(state, cid, balance, data),
        *_cash(state, cid, cash, balance, data),
        *_no_owner(state, balance),
        *_health(state, balance),
        *_runway(state, cid),
        *_unstaffed(state, cid),
        *_idle_networks(state, cid, data),
        *_idle_facilities(state, cid, balance, data),
    )


# --- Stop rules: what starts while the player is away (Until needed, Holiday) ----------------


@dataclass(frozen=True, slots=True)
class Watch:
    """What was there when the player pressed: alerts already known (an idle asset only once
    idle `holiday.idle_months`), each idle asset's months idle seen since, and headcount."""

    known: frozenset[str]
    idle_run: tuple[tuple[str, int], ...] = ()
    headcount: int = 0


@dataclass(frozen=True, slots=True)
class Stop:
    key: str  # an alert's key, or "headcount"
    text: str


def _idle_long(alert: Alert, run: int, balance: Balance) -> bool:
    return max(run, alert.idle_months or 0) >= balance.holiday.idle_months


def start_watch(found: tuple[Alert, ...], headcount: int, balance: Balance) -> Watch:
    known = frozenset(a.key for a in found if a.kind not in IDLE_KINDS or _idle_long(a, 0, balance))
    return Watch(known, (), headcount)


def observe(
    watch: Watch, found: tuple[Alert, ...], headcount: int, balance: Balance
) -> tuple[Watch, Stop | None]:
    """After a month away: the watch carried on, and the first new alert to stop for."""
    before = dict(watch.idle_run)
    run = {a.key: before.get(a.key, 0) + 1 for a in found if a.kind in IDLE_KINDS}
    watch = Watch(watch.known, tuple(sorted(run.items())), watch.headcount)
    for a in found:
        if a.key in watch.known:
            continue
        if a.kind in IDLE_KINDS and not _idle_long(a, run[a.key], balance):
            continue
        if a.kind in IDLE_KINDS:
            months = max(run[a.key], a.idle_months or 0)
            return watch, Stop(a.key, f"{a.text[:-1]}; idle {months} months.")
        return watch, Stop(a.key, a.text)
    floor = watch.headcount * (1 - balance.holiday.headcount_fall)
    if watch.headcount > 0 and headcount <= floor:
        return watch, Stop(
            "headcount",
            f"Headcount fell from {watch.headcount} to {headcount} while you were away.",
        )
    return watch, None
