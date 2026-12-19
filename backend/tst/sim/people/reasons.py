"""Morale reasons (docs/formulas.md 68.8, M63): every morale change of the player's people has a
stated reason. The month's drift is put down to the morale target's term that drives it; one-off
changes (a promise, a raise, a talk) are recorded where they happen. Reasons are words for the
engine's terms, never hidden values."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Final

from tst.sim.data_models import Balance
from tst.sim.people.careers import ReasonEntry, ReasonLog
from tst.sim.state import GameState

YEAR: Final = 12  # tunable-exempt: months in a year
POINT_DIGITS: Final = 2  # tunable-exempt: stored precision of a reason's points

# Reason keys and their words (public). Drift keys are the morale target's terms (9, 13, 16.7,
# 18.4, 19.2, 23.2, 32.4, 68.3); "ambition:<kind>" keys word the ambition moving W_amb.
REASON_WORDS: Final[dict[str, tuple[str, str]]] = {
    # key: (words when it lifts morale, words when it lowers it)
    "pay": ("pay above the market", "pay below the market"),
    "fit": ("work that fits their interests", "work that does not fit their interests"),
    "runway": ("the company's finances", "worry about the company's runway"),
    "workload": ("a manageable workload", "the workload"),
    "manager": ("a good manager", "their manager"),
    "team": ("their teammates", "their teammates"),
    "remote": ("their working arrangement", "their working arrangement"),
    "relationships": ("good relationships at work", "strained relationships at work"),
    "support": ("good admin and support", "poor admin and support"),
    "crowded": ("the office", "a crowded office"),
    "events": ("recent events", "recent events"),
    "founder": ("the founder", "the founder"),
    "memory": ("a promise kept", "a broken promise they remember"),
    "overdue": ("their contract", "a contract left to run out"),
    "mood": ("a good month", "a bad month"),
    # M67r-B (review 11 ruling 3): the ambition term under a neutral key unless the person
    # has stated that wish (68.8, 68.10)
    "wishes": ("what they want from their career", "what they want from their career"),
    "ambition:title": ("a recent promotion", "no promotion for a long time"),
    "ambition:money": ("their pay", "pay that does not match their ambitions"),
    "ambition:impact": ("a launch they worked on", "no launch to their name lately"),
    "ambition:autonomy": ("the freedom they have", "too little say over their work"),
    "ambition:learning": ("what they are learning", "learning too little"),
    "ambition:stability": ("feeling secure", "feeling insecure"),
    "ambition:family_time": ("time for family", "too little time for family"),
    "promise_kept": ("a promise kept", "a promise kept"),
    "promise_broken": ("a promise kept", "a promise broken"),
    "passed_over": ("a peer's promotion", "passed over for promotion"),
    "raise": ("a raise", "a pay cut"),
    "promoted": ("a promotion", "a promotion"),
    "one_to_one": ("a one-to-one", "a one-to-one"),
    "raise_ignored": ("a raise request answered", "a raise request ignored"),
    "contract_walk": ("contract talks", "contract talks that broke down"),
    "contract": ("a new contract", "a new contract"),
    "mentor": ("a mentor", "a mentor"),
    "training": ("a training course", "a training course"),  # M70 (69.7)
}

# The morale target's drift terms (68.8), in the order a tie goes to.
DRIFT_TERMS: Final = (
    "pay",
    "ambitions",
    "memory",
    "overdue",
    "manager",
    "team",
    "relationships",
    "runway",
    "fit",
    "remote",
    "support",
    "crowded",
    "founder",
    "events",
    "workload",
)


def term_values(terms: object) -> dict[str, float]:
    """A MoraleTerms' drift terms by name (`team` is the teammates' total)."""
    out = {name: float(getattr(terms, name, 0.0)) for name in DRIFT_TERMS if name != "team"}
    out["team"] = float(getattr(terms, "team_total", 0.0))
    return out


def words(key: str, points: float) -> str:
    up, down = REASON_WORDS.get(key, (key.replace("_", " "), key.replace("_", " ")))
    return up if points >= 0 else down


def drift_key(terms: Mapping[str, float], ambition_key: str, delta: float) -> str:
    """The term of the change's sign that drives it most; "mood" when none does (noise)."""
    sign = 1 if delta >= 0 else -1
    best, best_v = "mood", 0.0
    for name in DRIFT_TERMS:
        v = sign * terms.get(name, 0.0)
        if v > best_v:
            best, best_v = name, v
    if best == "ambitions":
        return f"ambition:{ambition_key}" if ambition_key else "mood"
    return best


def _trim(entries: Iterable[ReasonEntry], turn: int, balance: Balance) -> tuple[ReasonEntry, ...]:
    keep = balance.careers.reasons.keep_months
    return tuple(e for e in entries if turn - e.turn < keep)


def add_reasons(
    state: GameState, items: Iterable[tuple[int, str, float]], balance: Balance
) -> GameState:
    """Record (person id, key, points) entries this month; small ones are left out."""
    floor = balance.careers.reasons.min_points
    new: dict[int, list[ReasonEntry]] = defaultdict(list)
    for pid, key, points in items:
        if abs(points) >= floor:
            key = public_key(state, pid, key)
            new[pid].append(ReasonEntry(state.turn, key, round(points, POINT_DIGITS)))
    if not new:
        return state
    logs = {log.person_id: log for log in state.careers.reasons}
    for pid, entries in new.items():
        old = logs.get(pid)
        kept = _trim(old.entries if old is not None else (), state.turn, balance)
        logs[pid] = ReasonLog(pid, (*kept, *entries))
    out = tuple(logs[k] for k in sorted(logs))
    return state.evolve(careers=replace(state.careers, reasons=out))


AMBITION_PREFIX: Final = "ambition:"
WISHES: Final = "wishes"


def public_key(state: GameState, person_id: int, key: str) -> str:
    """M67r-B (review 11 ruling 3): an ambition's key only for a wish the person has stated;
    any other ambition is recorded and shown as "wishes", never its true kind."""
    if not key.startswith(AMBITION_PREFIX):
        return key
    record = state.careers.record(person_id)
    stated = record.stated if record is not None else ()
    return key if key.removeprefix(AMBITION_PREFIX) in stated else WISHES


def add_reason(
    state: GameState, person_id: int, key: str, points: float, balance: Balance
) -> GameState:
    """A one-off change's reason, for the player's people only (68.8)."""
    e = state.employment_of(person_id)
    if e is None or not state.company(e.company_id).is_player:
        return state
    return add_reasons(state, [(person_id, key, points)], balance)


def top_reasons(
    log: ReasonLog | None, turn: int, months: int, n: int
) -> tuple[tuple[str, float], ...]:
    """The top `n` reasons over the last `months` months (1: this month), summed by key and
    ranked by size, largest first; a tie goes to the key first seen."""
    if log is None:
        return ()
    sums: dict[str, float] = {}
    for e in log.entries:
        if turn - e.turn < months:
            sums[e.key] = sums.get(e.key, 0.0) + e.points
    ranked = sorted(sums.items(), key=lambda kv: -abs(kv[1]))
    return tuple((k, round(v, POINT_DIGITS)) for k, v in ranked[:n] if v != 0)


def drop_people(state: GameState, keep: set[int]) -> GameState:
    """Records, reasons and mentor pairs only for the player's people still on staff."""
    c = state.careers
    records = tuple(r for r in c.records if r.person_id in keep)
    reasons = tuple(r for r in c.reasons if r.person_id in keep)
    mentors = tuple(p for p in c.mentors if p.mentee_id in keep and p.mentor_id in keep)
    if (len(records), len(reasons), len(mentors)) == (
        len(c.records),
        len(c.reasons),
        len(c.mentors),
    ):
        return state
    return state.evolve(careers=replace(c, records=records, reasons=reasons, mentors=mentors))
