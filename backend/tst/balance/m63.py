"""docs/formulas.md 68.9's targets (M63), printed with their values. Target 6 (no strategy
breaks: V1-V5's bands hold) is the v2-v6 balance suites (tests/balance/test_v*_balance.py),
run on this branch by the nightly workflow.

One run per seed: the steady script's company from January 2010 for MONTHS months.

- T1 people leave for reasons: among the player's people who resign or accept a rival's offer,
  at least 70% have a negative morale reason among their year's top three when they go.
- T2 promises matter: at month PROMISE_AT, every key person (68.5) of the company; their
  12-month leaving rate, 1 - (1 - p)^12 from this month's resignation chance p, with a broken
  promise remembered (its morale and loyalty cost, the memory's morale term and its leave
  multiplier) against the same person without: at least 2x on the median person.
- T3 mentoring works: at month MENTOR_AT, the junior or mid with the most room to grow is paired
  with a good mentor (a senior of their skill family with mentoring MENTOR_SKILL and a good
  relationship, GOOD_REL), against the same game unpaired (same draws): the mentee's current
  ability gained in 12 months at least 1.2x the unpaired gain (summed over seeds).
- T4 chemistry is bounded: every unit's output factor, every month, within 1 +/- 0.10.
- T5 talks are fair: at months FAIR_AT, each person's renewal talk played by M47's sensible
  script (reading only what is shown): the agreed salary within 10% of their market value V on
  the median talk.
"""

from __future__ import annotations

import copy
import os
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from typing import Final

from tst.balance import sensible as v7
from tst.balance.game import PLAYER, Game, start_game
from tst.balance.m30 import loaded
from tst.balance.m47 import sensible
from tst.balance.report import SCENARIO
from tst.balance.strategies_v2 import STRATEGIES
from tst.sim.data_models import GameData
from tst.sim.people.models import Person
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

SEEDS: tuple[int, ...] = tuple(range(1, 11))
MONTHS: Final = 72
STRATEGY: Final = "steady"
T1_SHARE: Final = 0.70
T2_RATIO: Final = 2.0
T3_GAIN: Final = 1.20
T4_BOUND: Final = 0.10
T5_WITHIN: Final = 0.10
PROMISE_AT: Final = 36
MENTOR_AT: Final = 24
MENTOR_MONTHS: Final = 12
MENTOR_SKILL: Final = 16.0  # a good mentor's mentoring skill
GOOD_REL: Final = 40.0  # a good relationship (16.7's "good" band)
FAIR_AT: Final = (24, 48)
YEAR: Final = 12
LEFT: Final = ("resigned", "poached")
EPS: Final = 1e-9  # tunable-exempt: float tolerance


@dataclass(frozen=True, slots=True)
class Run:
    seed: int
    leavers: int
    explained: int
    leave_ratios: tuple[float, ...]
    mentee_gain: float | None
    unpaired_gain: float | None
    chem_lo: float
    chem_hi: float
    fair: tuple[float, ...]  # agreed / V - 1 per talk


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


# --- T1 ---------------------------------------------------------------------------------------


def _left_now(state: GameState, seen: set[int]) -> list[int]:
    """People who handed in their notice (resigned or took a rival's offer) since last asked."""
    out = [
        e.person_id
        for e in state.staff(PLAYER)
        if e.status == "notice" and e.end_reason in LEFT and e.person_id not in seen
    ]
    seen.update(out)
    return out


def _explained(state: GameState, pid: int) -> bool:
    from tst.sim.people.reasons import top_reasons

    top = top_reasons(state.careers.reason_log(pid), state.turn, YEAR, 3)
    return any(points < 0 for _, points in top)


# --- T2 ---------------------------------------------------------------------------------------


def _twelve(p_bp: float, cap_bp: float) -> float:
    p = min(p_bp, cap_bp) / 10_000
    return 1 - (1 - p) ** YEAR


def _leave_ratios(game: Game) -> list[float]:
    """Each key person's 12-month leaving rate with a broken promise remembered / without."""
    from tst.sim.hiring.formulas import resignation_bp
    from tst.sim.people.promises import is_key

    state, b, d = game.state, game.loaded.balance, game.loaded.game_data
    founder = game.founder_id
    out = []
    for e in state.staff(PLAYER):
        pid = e.person_id
        if e.status != "active" or pid == founder or not is_key(state, pid, b, d):
            continue
        ps = state.person_state(pid)
        if ps.morale is None:
            continue
        loyalty = state.person(pid).personality["loyalty"]
        base = resignation_bp(ps.morale, loyalty, False, b.resign)
        if base <= 0:
            continue
        pb = b.promises
        cost = pb.kept_morale * pb.broken_mult
        # the morale the memory's term moves toward within the year, and the one-off cost
        morale = max(0.0, ps.morale - cost - pb.memory_morale * (1 - (1 - b.morale.rate) ** YEAR))
        after_loyalty = max(1.0, loyalty - pb.kept_loyalty * pb.broken_mult)
        bp = resignation_bp(morale, after_loyalty, False, b.resign) * pb.leave_mult
        out.append(_twelve(bp, b.resign.cap_bp) / _twelve(base, b.resign.cap_bp))
    return out


# --- T3 ---------------------------------------------------------------------------------------


def _pair(game: Game) -> tuple[int, int] | None:
    """(mentee, mentor): the junior or mid with the most room to grow, and a senior or above
    of their skill family (the founder excluded)."""
    from tst.sim.people.mentoring import check_pair
    from tst.sim.people.models import current_ability

    state, b, d = game.state, game.loaded.balance, game.loaded.game_data
    staff = [
        e for e in state.staff(PLAYER) if e.status == "active" and e.person_id != game.founder_id
    ]
    mentees = sorted(
        (e for e in staff if e.level in b.mentoring.mentee_levels),
        key=lambda e: (
            -(
                state.person(e.person_id).potential_ability
                - current_ability(state.person(e.person_id), d)
            ),
            e.person_id,
        ),
    )
    for m in mentees:
        for s in staff:
            if (
                s.level in b.mentoring.mentor_levels
                and check_pair(state, PLAYER, m.person_id, s.person_id, b, d) is None
            ):
                return m.person_id, s.person_id
    return None


def _room(person: Person, d: GameData) -> float:
    from tst.sim.people.models import current_ability

    return person.potential_ability - current_ability(person, d)


def _good_mentor(state: GameState, mentee: int, mentor: int) -> GameState:
    """A good mentor: mentoring MENTOR_SKILL and a good relationship with the mentee."""
    from tst.sim.people.careers import MentorPair
    from tst.sim.people.relationships import Relationship, pair_key
    from tst.sim.state import with_relationship

    person = state.person(mentor)
    taught = replace(person, skills=person.skills.updated({"mentoring": MENTOR_SKILL}))
    people = tuple(p if p.id != mentor else taught for p in state.people)
    a, b = pair_key(mentee, mentor)
    rel = Relationship(a=a, b=b, value=GOOD_REL, start=GOOD_REL, since_turn=state.turn)
    state = with_relationship(state.evolve(people=people), rel)
    pairs = (*state.careers.mentors, MentorPair(mentee, mentor, PLAYER, state.turn))
    careers = replace(state.careers, mentors=tuple(sorted(pairs, key=lambda p: p.mentee_id)))
    return state.evolve(careers=careers)


def _ca(game: Game, pid: int) -> float | None:
    from tst.sim.people.models import current_ability

    e = game.state.employment_of(pid)
    if e is None or e.company_id != PLAYER:
        return None
    return current_ability(game.state.person(pid), game.loaded.game_data)


def _mentoring(game: Game) -> tuple[float | None, float | None]:
    # M67: the sensible step's own pairs are undone first, as on a game that never had them
    game = _fork(game)
    game.state = game.state.evolve(careers=replace(game.state.careers, mentors=()))
    pair = _pair(game)
    if pair is None:
        return None, None
    mentee, mentor = pair
    start = _ca(game, mentee)
    paired, unpaired = _fork(game), _fork(game)
    paired.state = _good_mentor(game.state, mentee, mentor)
    # the unpaired arm gets the same skill and relationship, without the pair
    unpaired.state = _strip_pair(_good_mentor(game.state, mentee, mentor), mentee)
    for arm in (paired, unpaired):  # M67: the sensible step pairs no one in either arm
        arm.notes[v7.NO_MENTORING] = 1
    for _ in range(MENTOR_MONTHS):
        _step(paired)
        _step(unpaired)
    a, b = _ca(paired, mentee), _ca(unpaired, mentee)
    if start is None or a is None or b is None:
        return None, None
    return a - start, b - start


def _strip_pair(state: GameState, mentee: int) -> GameState:
    mentors = tuple(p for p in state.careers.mentors if p.mentee_id != mentee)
    return state.evolve(careers=replace(state.careers, mentors=mentors))


# --- T4 ---------------------------------------------------------------------------------------


def _chemistry(state: GameState) -> tuple[float, float]:
    from tst.sim.people.mentoring import chemistry_factors

    b = loaded().balance
    values = list(chemistry_factors(state, PLAYER, b).values()) or [1.0]
    return min(values), max(values)


# --- T5 ---------------------------------------------------------------------------------------


def _fair(game: Game) -> list[float]:
    """Each person's renewal talk, played by the sensible script: agreed / V - 1."""
    from tst.sim.errors import NegotiationRuleError
    from tst.sim.negotiation import deals, engine
    from tst.sim.people import contracts as pc
    from tst.sim.people.ambitions import put_record

    state, b, d = game.state, game.loaded.balance, game.loaded.game_data
    rng = RngFactory(state.save_meta.master_seed)
    skills, persona = deals.negotiator(state, b)
    skill = engine.skill_factor(skills, b.negotiation)
    out = []
    for e in state.staff(PLAYER):
        record = state.careers.record(e.person_id)
        if e.status != "active" or record is None:
            continue
        due = put_record(state, replace(record, contract_until=state.turn))
        params = {"occasion": "renewal", "person_id": e.person_id}
        try:
            deal = deals.deal_for(due, "contract", params, rng, {}, b, d)
        except NegotiationRuleError:
            continue
        v = pc.market_value(due, e.person_id, "renewal", False, b, d)
        neg = engine.open_negotiation(deal.ref, rng, state.turn, skill, persona, 0, b)
        neg = sensible(neg, b.negotiation)
        if neg.status == "walked" or neg.final is None or not v:
            continue
        out.append(neg.final[0] / v - 1)
    return out


# --- The run ----------------------------------------------------------------------------------


def run_seed(seed: int) -> Run:
    game = start_game(loaded(), seed, SCENARIO)
    leavers = explained = 0
    ratios: list[float] = []
    fair: list[float] = []
    gains: tuple[float | None, float | None] = (None, None)
    lo, hi = 1.0, 1.0
    seen: set[int] = set()
    for _ in range(MONTHS):
        turn = game.state.turn
        if turn == MENTOR_AT:
            gains = _mentoring(game)
        if turn == PROMISE_AT:
            ratios = _leave_ratios(game)
        if turn in FAIR_AT:
            fair += _fair(game)
        _step(game)
        if game.state.ended:
            break
        for pid in _left_now(game.state, seen):
            leavers += 1
            explained += _explained(game.state, pid)
        a, b = _chemistry(game.state)
        lo, hi = min(lo, a), max(hi, b)
    return Run(seed, leavers, explained, tuple(ratios), gains[0], gains[1], lo, hi, tuple(fair))


@dataclass(frozen=True, slots=True)
class Results:
    runs: tuple[Run, ...]


def run(seeds: Sequence[int] = SEEDS, jobs: int = os.cpu_count() or 1) -> Results:
    if jobs <= 1:
        return Results(tuple(run_seed(s) for s in seeds))
    with ProcessPoolExecutor(max_workers=min(jobs, len(seeds))) as pool:
        return Results(tuple(pool.map(run_seed, seeds)))


def t1(r: Results) -> tuple[float, int]:
    leavers = sum(x.leavers for x in r.runs)
    return (sum(x.explained for x in r.runs) / leavers if leavers else 0.0), leavers


def t2(r: Results) -> tuple[float | None, int]:
    ratios = [v for x in r.runs for v in x.leave_ratios]
    return (statistics.median(ratios) if ratios else None), len(ratios)


def t3(r: Results) -> tuple[float | None, int]:
    pairs = [
        (x.mentee_gain, x.unpaired_gain)
        for x in r.runs
        if x.mentee_gain is not None and x.unpaired_gain is not None
    ]
    paired = sum(a for a, _ in pairs)
    unpaired = sum(b for _, b in pairs)
    if not pairs or unpaired <= 0:
        return None, len(pairs)
    return paired / unpaired, len(pairs)


def t4(r: Results) -> tuple[float, float]:
    return min(x.chem_lo for x in r.runs), max(x.chem_hi for x in r.runs)


def t5(r: Results) -> tuple[float | None, int]:
    gaps = [abs(v) for x in r.runs for v in x.fair]
    return (statistics.median(gaps) if gaps else None), len(gaps)


def met(r: Results) -> dict[str, bool]:
    s1, n1 = t1(r)
    s2, _ = t2(r)
    s3, _ = t3(r)
    lo, hi = t4(r)
    s5, _ = t5(r)
    return {
        "t1": n1 > 0 and s1 >= T1_SHARE,
        "t2": s2 is not None and s2 >= T2_RATIO,
        "t3": s3 is not None and s3 >= T3_GAIN,
        "t4": lo >= 1 - T4_BOUND - EPS and hi <= 1 + T4_BOUND + EPS,
        "t5": s5 is not None and s5 <= T5_WITHIN,
    }


def _ok(flag: bool) -> str:
    return "met" if flag else "MISSED"


def report(r: Results) -> str:
    ok = met(r)
    s1, n1 = t1(r)
    s2, n2 = t2(r)
    s3, n3 = t3(r)
    lo, hi = t4(r)
    s5, n5 = t5(r)
    seeds = [x.seed for x in r.runs]
    fmt = lambda v: "n/a" if v is None else f"{v:.2f}"  # noqa: E731
    return "\n".join(
        [
            f"M63 targets (formulas.md 68.9), seeds {seeds[0]}-{seeds[-1]}, {STRATEGY}, "
            f"{MONTHS} months",
            f"1. People leave for reasons: {s1:.0%} of {n1} leavers had a negative reason in "
            f"their year's top three (at least {T1_SHARE:.0%}): {_ok(ok['t1'])}",
            f"2. Promises matter: a broken promise x{fmt(s2)} a key person's 12-month leaving "
            f"rate, median of {n2} (at least x{T2_RATIO:g}): {_ok(ok['t2'])}",
            f"3. Mentoring works: a good pair's mentee gained x{fmt(s3)} the unpaired CA in "
            f"{MENTOR_MONTHS} months, {n3} pairs (at least x{T3_GAIN:g}): {_ok(ok['t3'])}",
            f"4. Chemistry is bounded: unit output x{lo:.3f} to x{hi:.3f} "
            f"(within 1 +/- {T4_BOUND:g}): {_ok(ok['t4'])}",
            f"5. Talks are fair: median |agreed / V - 1| {fmt(s5)} over {n5} renewal talks "
            f"(at most {T5_WITHIN:g}): {_ok(ok['t5'])}",
            "6. No strategy breaks: V1-V5's bands, tests/balance/test_v*_balance.py (nightly)",
        ]
    )


if __name__ == "__main__":
    print(report(run()))
