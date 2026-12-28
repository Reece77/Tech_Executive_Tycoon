"""docs/formulas.md 70.6's targets (M76), printed with their values: `python -m tst.balance.m76`.

Playtest 8's long run: from each seed's steady game at its first month of stage 3 (M8's fork),
the six seats and five area leads of M27's team are hired, every area is automated, and the
player goes on Holiday (Critical only, stopping for approvals: the dialog's playtest settings)
for 15 years in all. They touch the game only when a holiday stops, and then do the least a
player would: answer what blocks, approve proposals, renew contracts due, give every area
without an owner to whoever fits, and go back on Holiday. The stop rules are the game's own
(`tst.holiday`). Two arms: `alone` never agrees to a deputy; `deputies` agrees to those the
owners have proposed at the start and at each stop.

- T1 nothing dies silently: an area that had an owner when the month began and has none when it
  ends (the script never takes one back) is named by What next's `no_owner` item and by the
  month's inbox, both arms.
- T2 stops matter: the share of stops, both arms, that are a health rule or a decision. Routine
  is a critical "X is leaving" about someone who runs no area, holds no seat and presides over
  nothing: the lone resignation that stopped playtest 8. `strict` leaves approvals out of the
  count, as they are the easiest stops to earn.
- T3 succession works: the longest any area went without an owner, in month ends, when the
  leaver had an agreed deputy who was still there at the month's end (`deputies` arm). A deputy
  poached in the same month as the owner (once in the ten campaigns) has nobody to step up:
  those are counted apart, and target 1 holds them to Needs you.
- T4 turn time is `make check-timing`.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Final

from tst.balance.game import PLAYER, Game
from tst.balance.m8 import steady_at_stage_3
from tst.balance.m27 import GOOD, _answer, _automate, _hire
from tst.balance.sensible import contract_talks
from tst.holiday import ALERT_FIRST, StopReason, _alerts, _reason, _vitals_of
from tst.sim.actions import ChooseEvent
from tst.sim.alerts import Watch, observe, start_watch
from tst.sim.automation.actions import AcceptDeputies
from tst.sim.automation.owners import owner_kind
from tst.sim.automation.succession import label
from tst.sim.calendar import format_turn
from tst.sim.decisions import Decisions
from tst.sim.events.effects import blocking_events
from tst.sim.state import GameState
from tst.sim.whatnext import what_next

SEEDS: Final = tuple(range(1, 11))
MONTHS: Final = 180
ARMS: Final = ("alone", "deputies")
STOP_AT: Final = "critical"
T2_SHARE: Final = 0.8
T3_MONTHS: Final = 1
KEY_EXIT: Final = "key_exit"
FOLLOW_UP: Final = "follow_up"  # a crisis the engine caused (an outage, a hearing): name it
ROUTINE: Final = "routine resignation"


class HolidayGame(Game):
    """Nobody plays the sensible step while the player is away."""

    __slots__ = ()

    def sensible(self) -> None:
        return


@dataclass(frozen=True, slots=True)
class Run:
    seed: int
    arm: str
    months: int
    stops: tuple[tuple[str, int], ...]  # what the holiday stopped for -> times
    lost: int  # area-months: an owner at the start of the month, none at the end
    silent: tuple[str, ...]  # of those, the ones nobody was told about
    stepped_up: int  # areas a deputy took over
    both_gone: int  # areas whose owner and agreed deputy left in the same month
    longest: int  # month ends in a row an area with an agreed deputy had no owner
    longest_any: int  # the same for any area
    staff: tuple[int, int, int]  # at the start, the lowest, at the end
    ended: str | None  # the month the game ended early


def _owned(state: GameState) -> frozenset[tuple[int, str]]:
    return frozenset((o.company_id, o.area) for o in state.area_owners)


def _ordinary(state: GameState, person_id: int) -> bool:
    """They run no area, hold no seat and preside over nothing."""
    runs = {o.person_id for o in state.area_owners}
    seats = {s.person_id for s in state.exec_seats}
    presidents = {u.leader_id for u in state.active_units(PLAYER) if u.kind == "division"}
    return person_id not in runs | seats | presidents


def _what_for(before: GameState, game: Game, reason: StopReason, alert: str | None) -> str:
    """Why the holiday stopped, in the report's words."""
    if reason == "warning":
        return (alert or "").split(":")[0]
    if reason != "event":
        return reason
    assert game.last_result is not None
    asked = {
        r.event_id
        for r in game.last_result.event_requests
        if r.company_id == PLAYER and r.severity == STOP_AT
    }
    kinds = [
        f"event: {e.template_id if e.trigger == FOLLOW_UP else e.trigger}"
        if e.trigger != KEY_EXIT
        else ROUTINE
        if all(_ordinary(before, p) for p in e.person_ids)
        else "a delegate or executive leaving"
        for e in game.state.events
        if e.id in asked
    ]
    return min(kinds, default="event")


def _tend(game: Game, deputies: bool) -> None:
    """What the player does at a stop."""
    for event in blocking_events(game.state):
        game.act(ChooseEvent(game.founder_id, event.id, event.choices[0].key))
    _answer(game)
    contract_talks(game, renewals_only=True)
    _automate(game)
    if deputies:
        game.act(AcceptDeputies(game.founder_id))


def _told(game: Game, key: tuple[int, str]) -> bool:
    b, data = game.loaded.balance, game.loaded.game_data
    name = label(game.state, *key, b)
    items = [i for i in what_next(game.state, game.cash, b, data) if i.key == "no_owner"]
    mail = [i for i in game.last_logs if i.template == "area_returned"]
    return any(name in i.text for i in items) and any(
        name in str(v) for i in mail for _, v in i.params
    )


def _arm(base: Game, seed: int, arm: str) -> Run:
    game = HolidayGame(base.loaded, base.state, dict(base.balances), seq=base.seq)
    game.decisions = Decisions(holiday=True)
    deputies = arm == "deputies"
    _hire(game, GOOD)
    _automate(game, setup=True)
    loaded, limit = game.loaded, game.loaded.balance.holiday.stop_runway_months
    longest_holiday = loaded.balance.holiday.max_months  # the dialog's limit: then off again
    stops: Counter[str] = Counter()
    silent: list[str] = []
    empty: dict[tuple[int, str], int] = {}  # vacant areas: month ends so far
    covered: set[tuple[int, str]] = set()  # vacant areas whose leaver had an agreed deputy
    lost = stepped_up = both_gone = longest = longest_any = 0
    staff = [len(game.state.staff(PLAYER))]
    watch: Watch | None = None
    warned, away, months = False, 0, 0
    while months < MONTHS and not game.state.ended:
        if watch is None:
            _tend(game, deputies)
            v = _vitals_of(game.state, game.cash, 0, loaded)
            watch = start_watch(_alerts(game.state, v, loaded), v.headcount, loaded.balance)
            warned, away = v.runway_months is not None and v.runway_months < limit, 0
        before = game.state
        game.turn()
        months, away = months + 1, away + 1
        staff.append(len(game.state.staff(PLAYER)))
        if game.state.ended:
            stops["game_over"] += 1
            break
        named = {
            (d.company_id, d.area): d.person_id
            for d in before.succession.deputies
            if d.status == "named"
        }
        now = _owned(game.state)
        for key in sorted(_owned(before) - now):
            lost += 1
            if key in named and owner_kind(game.state, *key, named[key], loaded.balance):
                covered.add(key)
            both_gone += key in named and key not in covered
            if not _told(game, key):
                silent.append(f"{key[1]} in {format_turn(before.turn)}")
        empty = {k: n for k, n in empty.items() if k not in now}
        covered &= set(empty) | (_owned(before) - now)
        for key in {(x.company_id, x.area) for x in game.state.succession.vacancies} - now:
            empty[key] = empty.get(key, 0) + 1
            longest_any = max(longest_any, empty[key])
            if key in covered:
                longest = max(longest, empty[key])
        stepped_up += sum(1 for i in game.last_logs if i.template == "deputy_stepped_up")
        v = _vitals_of(game.state, game.cash, 0, loaded)
        found = _alerts(game.state, v, loaded)
        watch, alert = observe(watch, found, v.headcount, loaded.balance)
        assert game.last_result is not None
        reason = _reason(
            game.last_result,
            v,
            STOP_AT,
            limit,
            warned,
            away,
            longest_holiday,
            False,
            loaded.balance,
        )
        if alert is not None and reason in ALERT_FIRST:
            reason = "warning"
        warned = warned or (v.runway_months is not None and v.runway_months < limit)
        if reason is None:
            continue
        if reason != "months":  # the months chosen have passed: not a stop
            stops[_what_for(before, game, reason, alert.key if alert else None)] += 1
        watch = None
    return Run(
        seed=seed,
        arm=arm,
        months=months,
        stops=tuple(sorted(stops.items())),
        lost=lost,
        silent=tuple(silent),
        stepped_up=stepped_up,
        both_gone=both_gone,
        longest=longest,
        longest_any=longest_any,
        staff=(staff[0], min(staff), staff[-1]),
        ended=format_turn(game.state.turn) if game.state.ended else None,
    )


def play(seed: int) -> list[Run]:
    base = steady_at_stage_3(seed)
    return [] if base is None else [_arm(base, seed, arm) for arm in ARMS]


def run(seeds: Sequence[int] = SEEDS, jobs: int = os.cpu_count() or 1) -> list[Run]:
    with ProcessPoolExecutor(max_workers=min(jobs, len(seeds))) as pool:
        return [r for runs in pool.map(play, seeds) for r in runs]


def stops(runs: Sequence[Run]) -> Counter[str]:
    out: Counter[str] = Counter()
    for r in runs:
        out.update(dict(r.stops))
    return out


def t2(runs: Sequence[Run], *, strict: bool = False) -> float | None:
    counts = stops(runs)
    if strict:
        del counts["approval"]
    total = sum(counts.values())
    return 1 - counts[ROUTINE] / total if total else None


def met(runs: Sequence[Run]) -> dict[str, bool]:
    share, strict = t2(runs), t2(runs, strict=True)
    return {
        "t1": sum(r.lost for r in runs) > 0 and not any(r.silent for r in runs),
        "t2": share is not None and strict is not None and min(share, strict) >= T2_SHARE,
        "t3": sum(r.stepped_up for r in runs) > 0
        and all(r.longest <= T3_MONTHS for r in runs if r.arm == "deputies"),
    }


def report(runs: Sequence[Run]) -> str:
    ok = {k: "met" if v else "MISSED" for k, v in met(runs).items()}
    lines = []
    for r in runs:
        what = ", ".join(f"{k} {n}" for k, n in r.stops) or "none"
        early = f" (ended {r.ended})" if r.ended else ""
        lines.append(
            f"seed {r.seed:>2} {r.arm:<8} {r.months} months{early}"
            f", staff {r.staff[0]} -> {r.staff[2]} (low {r.staff[1]}), areas left {r.lost}, "
            f"deputies stepped up {r.stepped_up}, longest without an owner {r.longest_any}; "
            f"stops: {what}"
        )
        lines += [f"    never told: {x}" for x in r.silent]
    share, strict = t2(runs), t2(runs, strict=True)
    pct = lambda v: "n/a" if v is None else f"{v:.0%}"  # noqa: E731
    lost, silent = sum(r.lost for r in runs), sum(len(r.silent) for r in runs)
    named = [r for r in runs if r.arm == "deputies"]
    lines += [
        "all stops: " + ", ".join(f"{k} {n}" for k, n in stops(runs).most_common()),
        f"70.6 target 1, nothing dies silently: {lost - silent} of {lost} areas left without an "
        f"owner were in Needs you the same month: {ok['t1']}",
        f"70.6 target 2, stops matter: {pct(share)} of {sum(stops(runs).values())} stops were a "
        f"health rule or a decision, {pct(strict)} leaving approvals out (at least "
        f"{T2_SHARE:.0%}): {ok['t2']}",
        f"70.6 target 3, succession works: {sum(r.stepped_up for r in named)} areas went to a "
        f"deputy; the longest one with an agreed deputy had no owner "
        f"{max((r.longest for r in named), default=0)} months (at most {T3_MONTHS}); owner and "
        f"deputy left together {sum(r.both_gone for r in named)} times: {ok['t3']}",
        "70.6 target 4, turn time under 1,000 ms: make check-timing",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(run()))
