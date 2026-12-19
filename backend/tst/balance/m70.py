"""docs/formulas.md 69.10's targets (M70), printed with their values. Target 5 (no strategy
breaks: V1-V5's bands and every earlier guard hold) is the v2-v6 suites and the nightly guards,
run on this branch by the nightly workflow; target 6 (turn time to 2100) is `make check-timing`.

Every run plays the steady script's company from January 2010 (seeds 1-10) and forks it, as
M63's targets do; a fork plays the month without the script (no hiring, raising or launching of
its own), so the arms differ only by the pipeline.

- T1 scouting pays: at SCOUT_AT, a scout planted with judgement GOOD is assigned to the
  founder's region for the technical family, and a sensible player runs them for WATCH months:
  every find shortlisted, the scout watching up to its capacity, the newest unreported finds
  first, a watched person dropped after ROTATE months unless among the PICKS best reports. Its
  PICKS hires are the best report midpoints. The job-post arm, from the same fork, posts a job for
  each of those hires' roles for WATCH months, interviews every candidate, and hires, for each
  scout hire, the best displayed potential among its candidates of the same role and level (the
  same salary band). The scout's hires' median true potential is at least 1 + T1_LIFT the
  job posts' (summed over seeds).
- T2 bias bites: the same, with judgement WEAK: each month from the second, the scout's top
  recommendation (best report midpoint) has a true potential below the median of the pool's;
  at least T2_WRONG of those months over seeds.
- T3 the academy grows stars: from ACADEMY_FROM, a careers partnership with the top-prestige
  university in the founder's region; each May the summer's interns (the best displayed
  potentials, up to the cap); each summer a place offered to every intern in their last month
  and to the GRAD_OFFERS best displayed graduates. At ACADEMY_TO (January 2025), at least
  T3_GRADS of the player's TOP people by true current ability are own graduates, on at least
  T3_SEEDS seeds. An academy develops its own: every own graduate on staff is kept on
  ACADEMY_COURSE courses in their role's family, one after another (69.7).
- T4 training is a real alternative: at TRAIN_AT, a department of DEPT (the non-founder staff
  first by id, topped up with planted mid software engineers when there are fewer), a yearly
  BUDGET_CENTS spent on courses by the 69.7 delegate's rule (the role's family; advanced from
  mid level, foundation below; the widest displayed gap first) against
  the same game untrained, for TRAIN_MONTHS: the department's summed true CA gained over the
  untrained fork is at least T4_SHARE of the CA a senior hire adds in place of its weakest
  member (a senior of that role, mean of SENIORS generated), and the courses cost less than the
  senior's salary premium for the year.
"""

from __future__ import annotations

import copy
import os
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from typing import Final

from tst.balance.game import PLAYER, Game, start_game
from tst.balance.m30 import loaded
from tst.balance.strategies_v2 import STRATEGIES
from tst.sim.actions.hiring import Interview, OpenSearch
from tst.sim.calendar import turn_to_ym, ym_to_turn
from tst.sim.hiring.formulas import market_mid_cents
from tst.sim.hiring.models import PersonState
from tst.sim.people.generator import generate_person
from tst.sim.people.models import PA_KEY, Employment, current_ability
from tst.sim.people.reveal import new_reveal_state, revealed_range
from tst.sim.rng import RngFactory
from tst.sim.state import (
    GameState,
    with_employment,
    with_person,
    with_person_state,
    with_reveal,
)
from tst.sim.talent import scouts as sc
from tst.sim.talent import training as tr
from tst.sim.talent.actions import (
    AssignScout,
    BookCourse,
    OfferPlace,
    Shortlist,
    SignPartnership,
    StopWatching,
    TakeIntern,
    Watch,
)

SEEDS: tuple[int, ...] = tuple(range(1, 11))
STRATEGY: Final = "steady"
SCOUT_AT: Final = 24  # January 2012
WATCH: Final = 6  # months the scout works
ROTATE: Final = 2  # months watched before a weak report is dropped
PICKS: Final = 3  # hires a run
GOOD: Final = 16.0  # a good scout's judgement (69.10: 15 or more)
WEAK: Final = 5.0  # a weak scout's judgement
FAMILY: Final = "technical"
T1_LIFT: Final = 0.15
T2_WRONG: Final = 0.30
ACADEMY_FROM: Final = ym_to_turn(2012, 1)
ACADEMY_TO: Final = ym_to_turn(2025, 1)
GRAD_OFFERS: Final = 4  # graduates offered a place a year
ACADEMY_COURSE: Final = "advanced"  # the course an academy books its own graduates, back to back
TOP: Final = 10
T3_GRADS: Final = 2
T3_SEEDS: Final = 6
TRAIN_AT: Final = 36  # January 2013
TRAIN_MONTHS: Final = 12
DEPT: Final = 10
BUDGET_CENTS: Final = 6_000_000  # $60,000 a year for the department: $6,000 a head
SENIORS: Final = 5
TOP_UP_ROLE: Final = "software_engineer"  # a department short of DEPT is topped up with these
TOP_UP_KEY: Final = 100  # planted top-ups' keys (after the seniors')
T4_SHARE: Final = 0.5
MORALE: Final = 65.0
PLANT_STREAM: Final = 7000  # misc stream keys of planted people (this script's own)
MAY: Final = 5
AUGUST: Final = 8
YEAR: Final = 12


@dataclass(frozen=True, slots=True)
class Run:
    seed: int
    scout_pa: tuple[float, ...]  # T1: the good scout's hires' true potential
    post_pa: tuple[float, ...]  # T1: the job posts' matched hires'
    wrong: tuple[bool, ...]  # T2: each month's weak top recommendation below the pool median
    grads_in_top: int | None  # T3
    grads: int  # T3: own graduates employed at ACADEMY_TO
    train_gain: float | None  # T4: CA over the untrained fork, summed over the department
    hire_gain: float | None  # T4: CA a senior adds in place of the weakest member
    train_cost: int  # T4: course fees, cents
    hire_cost: int  # T4: the senior's salary premium for the year, cents


def _step(game: Game) -> None:
    STRATEGIES[STRATEGY](game)
    game.turn()


def _fork(game: Game) -> Game:
    out = copy.copy(game)
    out.balances = dict(game.balances)
    out.snapshots = list(game.snapshots)
    out.month_lines = list(game.month_lines)
    out.group_lines = list(game.group_lines)
    out.refused = copy.copy(game.refused)
    out.notes = dict(game.notes)
    out.pnl = dict(game.pnl)
    out.group_pnl = dict(game.group_pnl)
    out.founder_value = dict(game.founder_value)
    out.traction_above_floor = dict(game.traction_above_floor)
    return out


def _region(game: Game) -> str:
    return game.state.person(game.founder_id).region


def _plant(game: Game, role: str, level: str, key: int, skills: dict[str, float]) -> int:
    """A person of `role` and `level` on the player's staff (their knowledge record too), paid
    the role and level's market rate or their own expectation, whichever is more."""
    state, data = game.state, game.loaded
    rng = RngFactory(state.save_meta.master_seed)
    pid, ids = state.next_ids.take("person")
    eid, ids = ids.take("employment")
    state = state.evolve(next_ids=ids)
    person = generate_person(
        rng.stream(0, "misc", PLANT_STREAM + key),
        data.game_data,
        data.balance,
        state.turn,
        data.game_data.role(role),
        level,
        _region(game),
        person_id=pid,
    )
    if skills:
        person = replace(person, skills=person.skills.updated(skills))
    state = with_person(state, person)
    # paid what they expect, as a sensible employer pays: an underpaid planted scout is a
    # rival's easy poach, and the arm would measure the poach rather than the scouting
    salary = max(_salary(game, role, level), person.salary_expectation_cents)
    state = with_employment(
        state,
        Employment(
            id=eid,
            person_id=pid,
            company_id=PLAYER,
            role=role,
            level=level,
            salary_cents=salary,
            equity_bp=0,
            start_turn=state.turn,
            end_turn=None,
            status="active",
        ),
    )
    state = with_person_state(state, PersonState(person_id=pid, morale=MORALE))
    reveal = new_reveal_state(
        observer_company_id=PLAYER,
        person=person,
        turn=state.turn,
        rng=rng,
        data=data.game_data,
        balance=data.balance,
    )
    game.state = with_reveal(state, reveal)
    return pid


def _salary(game: Game, role: str, level: str) -> int:
    d = game.loaded.game_data
    mult = d.region(_region(game)).salary_multiplier_bp
    return market_mid_cents(d.role(role).salary_band_mid_cents[level], mult)


def _mid(lo_hi: tuple[int, int]) -> float:
    return (lo_hi[0] + lo_hi[1]) / 2


def _shown_pa(state: GameState, pid: int) -> float | None:
    reveal = state.reveal(PLAYER, pid)
    if reveal is None:
        return None
    return _mid(revealed_range(state.person(pid), reveal, PA_KEY))


# --- T1 and T2: scouting ------------------------------------------------------------------------


def _reports(state: GameState, scout: int) -> dict[int, float]:
    """Each person the scout has reported on and the report's potential midpoint (shown)."""
    out = {}
    for r in state.talent.reports:
        mine = r.scout_id == scout and r.company_id == PLAYER and r.months > 0
        if mine and state.talent.entry(PLAYER, r.person_id) is not None:
            out[r.person_id] = _mid(sc.report_range(state.person(r.person_id), r, PA_KEY))
    return out


def _manage(game: Game, scout: int) -> None:
    """A sensible scout player's month: shortlist every find; keep the scout watching to its
    capacity, the newest unreported finds first; drop a watched person after ROTATE months
    unless among the PICKS best reports."""
    founder = game.founder_id
    t = game.state.talent
    for e in t.pool:
        if e.company_id == PLAYER and not e.shortlisted:
            game.act(Shortlist(founder, e.person_id))
    reports = _reports(game.state, scout)
    best = set(sorted(reports, key=lambda p: (-reports[p], p))[:PICKS])
    for e in game.state.talent.pool:
        if e.watcher_id != scout:
            continue
        r = next((x for x in game.state.talent.reports if x.person_id == e.person_id), None)
        if r is not None and r.months >= ROTATE and e.person_id not in best:
            game.act(StopWatching(founder, e.person_id))
    watched = sum(1 for e in game.state.talent.pool if e.watcher_id == scout)
    room = game.loaded.balance.talent.scout.capacity - watched
    fresh = sorted(
        (
            e
            for e in game.state.talent.pool
            if e.company_id == PLAYER and e.watcher_id is None and e.person_id not in reports
        ),
        key=lambda e: (-e.found_turn, e.person_id),
    )
    for e in fresh[: max(0, room)]:
        game.act(Watch(founder, scout, e.person_id))


def _scouting(game: Game, judgement: float) -> tuple[list[int], list[bool]]:
    """The scout's WATCH months: its PICKS hires, and each month's top recommendation wrong."""
    scout = _plant(game, sc.SCOUT_ROLE, "senior", 0, {sc.JUDGEMENT: judgement})
    game.act(AssignScout(game.founder_id, scout, _region(game), FAMILY))
    wrong: list[bool] = []
    for month in range(WATCH):
        _manage(game, scout)
        game.turn()
        reports = _reports(game.state, scout)
        if month >= 1 and reports:
            top = max(reports, key=lambda p: (reports[p], -p))
            pool = [
                game.state.person(e.person_id).potential_ability
                for e in game.state.talent.pool
                if e.company_id == PLAYER
            ]
            wrong.append(game.state.person(top).potential_ability < statistics.median(pool))
    reports = _reports(game.state, scout)
    picks = sorted(reports, key=lambda p: (-reports[p], p))[:PICKS]
    return picks, wrong


def _level(state: GameState, pid: int) -> str:
    e = state.employment_of(pid)
    return (e.level if e is not None else state.person(pid).level) or "mid"


def _job_posts(game: Game, wanted: list[tuple[str, str]]) -> list[int]:
    """WATCH months of job posts for the wanted (role, level) hires, every batch interviewed as
    it arrives (while the founder has the energy); then, for each wanted hire, the best displayed
    potential of that role and level among the candidates still on the shelf (a candidate who has
    left can't be hired)."""
    founder = game.founder_id
    roles = sorted({r for r, _ in wanted})
    for role in roles:
        game.act(OpenSearch(founder, role, "job_post"))
    searches = {s.id for s in game.state.searches if s.company_id == PLAYER and s.role in roles}

    def shelf() -> list[int]:
        return [
            c.person_id
            for c in game.state.candidates
            if c.company_id == PLAYER and c.search_id in searches and c.status == "open"
        ]

    for _ in range(WATCH):
        game.turn()
        for pid in shelf():
            c = game.state.candidate(pid)
            if c is not None and c.interviewed_turn is None:
                game.act(Interview(founder, pid))
    seen: dict[int, tuple[str, str, float]] = {}
    for pid in shelf():
        shown = _shown_pa(game.state, pid)
        person = game.state.person(pid)
        if shown is not None and person.role is not None:
            seen[pid] = (person.role, person.level or "mid", shown)
    picks: list[int] = []
    for role, level in wanted:
        options = [
            p for p, (r, lv, _) in seen.items() if r == role and lv == level and p not in picks
        ]
        if options:
            picks.append(max(options, key=lambda p: (seen[p][2], -p)))
    return picks


def _t1_t2(game: Game) -> tuple[list[float], list[float], list[bool]]:
    good = _fork(game)
    picks, _ = _scouting(good, GOOD)
    wanted = [(good.state.person(p).role or "", _level(good.state, p)) for p in picks]
    posts = _fork(game)
    hired = _job_posts(posts, [w for w in wanted if w[0]])
    matched = {(posts.state.person(p).role, posts.state.person(p).level) for p in hired}
    scout_pa = [
        good.state.person(p).potential_ability
        for p, w in zip(picks, wanted, strict=True)
        if w in matched
    ]
    post_pa = [posts.state.person(p).potential_ability for p in hired]
    _, wrong = _scouting(_fork(game), WEAK)
    return scout_pa, post_pa, wrong


# --- T3: the academy ------------------------------------------------------------------------


def _top_university(game: Game) -> str:
    unis = game.loaded.game_data.universities
    assert unis is not None
    region = _region(game)
    here = [u for u in unis.universities if u.region == region] or list(unis.universities)
    return max(here, key=lambda u: (u.prestige, -u.id)).key


def _academy_month(game: Game) -> None:
    """The academy player's month: interns in May, places in the summer."""
    founder = game.founder_id
    state = game.state
    month = turn_to_ym(state.turn)[1]
    pool = [e for e in state.talent.pool if e.company_id == PLAYER]
    if month == MAY:
        students = [e.person_id for e in pool if e.source == "student"]
        for pid in sorted(students, key=lambda p: (-(_shown_pa(state, p) or 0.0), p)):
            game.act(TakeIntern(founder, pid))
    if MAY <= month <= AUGUST:
        offered = {p.person_id for p in game.state.talent.places}
        graduates = [
            e.person_id for e in pool if e.source == "graduate" and e.person_id not in offered
        ]
        best = sorted(graduates, key=lambda p: (-(_shown_pa(state, p) or 0.0), p))
        taken = sum(
            1
            for p in game.state.talent.places
            if not p.intern and turn_to_ym(p.offered_turn)[0] == turn_to_ym(state.turn)[0]
        )
        for pid in best[: max(0, GRAD_OFFERS - taken)]:
            game.act(OfferPlace(founder, pid))
    if month == AUGUST:
        for i in game.state.talent.interns:
            if i.company_id == PLAYER and i.end_turn == state.turn:
                game.act(OfferPlace(founder, i.person_id))
    _develop(game)


def _develop(game: Game) -> None:
    """An academy develops its own: each own graduate on staff and off a course is booked an
    ACADEMY_COURSE course in their role's family (69.7)."""
    state, d = game.state, game.loaded.game_data
    for g in state.talent.graduates:
        e = state.employment_of(g.person_id)
        if g.company_id != PLAYER or e is None or e.company_id != PLAYER or e.status != "active":
            continue
        if state.talent.course(g.person_id) is None:
            family = sc.role_family(d.role(e.role), d)
            game.act(BookCourse(game.founder_id, g.person_id, family, ACADEMY_COURSE))


def _academy(seed: int) -> tuple[int | None, int]:
    game = start_game(loaded(), seed)
    while game.state.turn < ACADEMY_TO and not game.state.ended:
        if game.state.turn == ACADEMY_FROM:
            game.act(SignPartnership(game.founder_id, _top_university(game), "careers"))
        if game.state.turn >= ACADEMY_FROM:
            _academy_month(game)
        _step(game)
    if game.state.ended:
        return None, 0
    d = game.loaded.game_data
    staff = [e.person_id for e in game.state.staff(PLAYER) if e.status == "active"]
    top = sorted(staff, key=lambda p: (-current_ability(game.state.person(p), d), p))[:TOP]
    own = {g.person_id for g in game.state.talent.graduates if g.company_id == PLAYER}
    return sum(1 for p in top if p in own), len(own & set(staff))


# --- T4: training --------------------------------------------------------------------------


def _ca(game: Game, pid: int) -> float:
    return current_ability(game.state.person(pid), game.loaded.game_data)


def _gap(state: GameState, pid: int, game: Game) -> float:
    """The displayed potential-to-ability gap (69.7's delegate: displayed midpoints only)."""
    shown = _shown_pa(state, pid) or 0.0
    return shown - _ca(game, pid)


def _train(game: Game, dept: list[int]) -> int:
    """TRAIN_MONTHS of the delegate's rule over the department within BUDGET_CENTS a year."""
    b = game.loaded.balance
    spent = 0
    for _ in range(TRAIN_MONTHS):
        state = game.state
        for pid in sorted(dept, key=lambda p: (-_gap(state, p, game), p)):
            e = state.employment_of(pid)
            if e is None or e.status != "active" or state.talent.course(pid) is not None:
                continue
            level = "foundation" if e.level == "junior" else "advanced"
            cost = tr.course_cost(state, PLAYER, level, b)
            if spent + cost > BUDGET_CENTS:
                continue
            family = sc.role_family(game.loaded.game_data.role(e.role), game.loaded.game_data)
            if game.act(BookCourse(game.founder_id, pid, family, level)):
                spent += cost
                state = game.state
        game.turn()
    return spent


def _t4(game: Game) -> tuple[float | None, float | None, int, int]:
    founder = game.founder_id
    dept = sorted(
        e.person_id
        for e in game.state.staff(PLAYER)
        if e.status == "active" and e.person_id != founder
    )[:DEPT]
    game = _fork(game)  # the department topped up to DEPT with planted mid engineers
    for i in range(DEPT - len(dept)):
        dept.append(_plant(game, TOP_UP_ROLE, "mid", TOP_UP_KEY + i, {}))
    trained, control = _fork(game), _fork(game)
    cost = _train(trained, dept)
    for _ in range(TRAIN_MONTHS):
        control.turn()
    gain = 0.0
    for pid in dept:
        if trained.state.employment_of(pid) is None or control.state.employment_of(pid) is None:
            continue
        gain += _ca(trained, pid) - _ca(control, pid)
    weakest = min(dept, key=lambda p: (_ca(game, p), p))
    e = game.state.employment_of(weakest)
    assert e is not None
    seniors = []
    for i in range(SENIORS):
        probe = _fork(game)
        pid = _plant(probe, e.role, "senior", 1 + i, {})
        seniors.append(_ca(probe, pid))
    senior_salary = _salary(game, e.role, "senior")
    hire_cost = max(0, senior_salary - e.salary_cents) * YEAR  # a year's salary premium
    return gain, statistics.mean(seniors) - _ca(game, weakest), cost, hire_cost


# --- A run ---------------------------------------------------------------------------------


def run_seed(seed: int) -> Run:
    game = start_game(loaded(), seed)
    scout_pa: list[float] = []
    post_pa: list[float] = []
    wrong: list[bool] = []
    t4: tuple[float | None, float | None, int, int] = (None, None, 0, 0)
    while game.state.turn <= TRAIN_AT and not game.state.ended:
        if game.state.turn == SCOUT_AT:
            scout_pa, post_pa, wrong = _t1_t2(game)
        if game.state.turn == TRAIN_AT:
            t4 = _t4(game)
        _step(game)
    grads_in_top, grads = _academy(seed)
    return Run(
        seed,
        tuple(scout_pa),
        tuple(post_pa),
        tuple(wrong),
        grads_in_top,
        grads,
        t4[0],
        t4[1],
        t4[2],
        t4[3],
    )


@dataclass(frozen=True, slots=True)
class Results:
    runs: tuple[Run, ...]


def run(seeds: Sequence[int] = SEEDS, jobs: int = os.cpu_count() or 1) -> Results:
    if jobs <= 1:
        return Results(tuple(run_seed(s) for s in seeds))
    with ProcessPoolExecutor(max_workers=min(jobs, len(seeds))) as pool:
        return Results(tuple(pool.map(run_seed, seeds)))


def t1(r: Results) -> tuple[float | None, int]:
    scout = [v for x in r.runs for v in x.scout_pa]
    posts = [v for x in r.runs for v in x.post_pa]
    if not scout or not posts:
        return None, 0
    return statistics.median(scout) / statistics.median(posts) - 1, len(scout)


def t2(r: Results) -> tuple[float | None, int]:
    months = [w for x in r.runs for w in x.wrong]
    return (sum(months) / len(months) if months else None), len(months)


def t3(r: Results) -> tuple[int, int]:
    return sum(1 for x in r.runs if (x.grads_in_top or 0) >= T3_GRADS), len(r.runs)


def t4(r: Results) -> tuple[float | None, int, int, int]:
    runs = [x for x in r.runs if x.train_gain is not None and x.hire_gain]
    if not runs:
        return None, 0, 0, 0
    share = sum(x.train_gain or 0.0 for x in runs) / sum(x.hire_gain or 0.0 for x in runs)
    return share, sum(x.train_cost for x in runs), sum(x.hire_cost for x in runs), len(runs)


def met(r: Results) -> dict[str, bool]:
    s1, _ = t1(r)
    s2, _ = t2(r)
    n3, _ = t3(r)
    s4, cost, hire, _ = t4(r)
    return {
        "t1": s1 is not None and s1 >= T1_LIFT,
        "t2": s2 is not None and s2 >= T2_WRONG,
        "t3": n3 >= T3_SEEDS,
        "t4": s4 is not None and s4 >= T4_SHARE and cost < hire,
    }


def _ok(flag: bool) -> str:
    return "met" if flag else "MISSED"


def report(r: Results) -> str:
    ok = met(r)
    s1, n1 = t1(r)
    s2, n2 = t2(r)
    n3, seeds3 = t3(r)
    s4, cost, hire, n4 = t4(r)
    seeds = [x.seed for x in r.runs]
    pct = lambda v: "n/a" if v is None else f"{v:+.0%}"  # noqa: E731
    share = "n/a" if s4 is None else f"{s4:.2f}"
    tops = ", ".join(f"{x.grads_in_top}/{x.grads}" for x in r.runs)
    return "\n".join(
        [
            f"M70 targets (formulas.md 69.10), seeds {seeds[0]}-{seeds[-1]}, {STRATEGY}",
            f"1. Scouting pays: a judgement-{GOOD:g} scout's {n1} hires' median true potential "
            f"{pct(s1)} against job posts' at the same role and level (at least "
            f"{T1_LIFT:+.0%}): {_ok(ok['t1'])}",
            f"2. Bias bites: a judgement-{WEAK:g} scout's top recommendation below the pool's "
            f"median {'n/a' if s2 is None else f'{s2:.0%}'} of {n2} months (at least "
            f"{T2_WRONG:.0%}): {_ok(ok['t2'])}",
            f"3. The academy grows stars: {T3_GRADS}+ own graduates in the top {TOP} in 2025 on "
            f"{n3} of {seeds3} seeds (at least {T3_SEEDS}); in the top / employed by seed: "
            f"{tops}: {_ok(ok['t3'])}",
            f"4. Training is a real alternative: courses closed {share} of a senior hire's CA "
            f"gain for a department of {DEPT} ({n4} seeds; at least {T4_SHARE:g}), at "
            f"${cost / 100:,.0f} against ${hire / 100:,.0f} a year's senior premium: "
            f"{_ok(ok['t4'])}",
            "5. No strategy breaks: V1-V5's bands and earlier guards, the nightly workflow",
            "6. Turn time to 2100: make check-timing",
        ]
    )


if __name__ == "__main__":
    print(report(run()))
