"""The board's year (docs/formulas.md 71.1-71.2, M77): its expectations, their progress, the
decisions it votes on with the reason for every no, and its warnings. Pure.

`expectations_month` runs in phase 10 inside `board_month`; `vote` is what an action asks and
`published_problem` what a screen shows. Only `vote` reads the year's `leniency` (HIDDEN)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final, Literal

import numpy as np
from simcore.kernel.money import exact, times

from tst.sim.calendar import MONTHS_PER_YEAR, turn_to_ym
from tst.sim.data_models import Balance, GameData
from tst.sim.finance.board_config import MILESTONES
from tst.sim.finance.board_models import BoardYear
from tst.sim.finance.captable import last_round, mrr_now_and_then
from tst.sim.finance.formulas import growth_6
from tst.sim.finance.models import BoardSeat
from tst.sim.log import LogItem, inbox_item
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, listed_id, public_of, with_seat

YEAR_KEY: Final = 0  # tunable-exempt: stream key tag: a year's expectations
REQUEST_KEY: Final = 1  # tunable-exempt: stream key tag: a month's request
DECEMBER: Final = 12  # tunable-exempt: calendar
PCT: Final = 100  # tunable-exempt: unit for words

type Status = Literal["met", "close", "open", "behind"]
type Decision = Literal["ipo", "deal", "raise"]

STATUS_WORDS: Final[dict[str, str]] = {
    "met": "met",
    "close": "close",
    "open": "still to come",
    "behind": "behind",
}
DECISION_WORDS: Final[dict[str, str]] = {
    "ipo": "an IPO",
    "deal": "an acquisition this large",
    "raise": "a share offering",
}
JOB: Final = "job"  # the removal vote's line in the warnings (14.6)
LINE_WORDS: Final[dict[str, str]] = {**DECISION_WORDS, JOB: "keeping you as CEO"}


def board_draw(rng: RngFactory, turn: int, company_id: int, tag: int, when: int) -> np.ndarray:
    """The `board_year` stream's one call site (ADR-0013): four uniforms, keyed by the
    company and the year (tag 0) or the month (tag 1)."""
    gen = rng.stream(turn, "board_year", tag, company_id, when)
    return gen.random(4)  # tunable-exempt: how many uniforms the year uses


# --- 71.1: expectations ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Expectation:
    """One expectation as anyone may read it: its target, where it stands and what would help."""

    key: str  # growth, money or milestone
    status: Status
    share: float  # progress, 1 = the target (for ordering)
    label: str  # "growth of at least 32% a year"
    now: str  # "14%"
    fix: str  # "growth back above 32% a year"


def _pct(x: float) -> str:
    return f"{round(x * PCT)}%"


def _graded(share: float, behind: float) -> Status:
    return "met" if share >= 1 else "close" if share >= behind else "behind"


def _growth(y: BoardYear, balance: Balance) -> Expectation | None:
    if y.growth_target is None:
        return None
    now = y.growth_now if y.growth_now is not None else 0.0
    share = now / y.growth_target
    target = _pct(y.growth_target)
    return Expectation(
        "growth",
        _graded(share, balance.board_room.expect.behind),
        share,
        f"growth of at least {target} a year",
        f"{_pct(now)} a year",
        f"growth back above {target} a year",
    )


def _money(y: BoardYear, balance: Balance) -> Expectation:
    behind = balance.board_room.expect.behind
    if y.money_kind == "margin":
        now = y.money_now if y.money_now is not None else 0.0
        # a target of break-even is met at zero or above
        share = now / y.money_target if y.money_target > 0 else (1.0 if now >= 0 else 0.0)
        target = _pct(y.money_target)
        return Expectation(
            "money",
            _graded(share, behind),
            share,
            f"an operating margin of at least {target}",
            _pct(now),
            f"an operating margin back to {target}",
        )
    target = f"{y.money_target:.0f} months"
    if y.money_now is None:
        return Expectation(
            "money", "met", 1.0, f"at least {target} of runway", "no limit: you make money", ""
        )
    share = y.money_now / y.money_target
    return Expectation(
        "money",
        _graded(share, behind),
        share,
        f"at least {target} of runway",
        f"{y.money_now:.0f} months",
        f"{target} of runway, by a lower burn or new money",
    )


MILESTONE_WORDS: Final[dict[str, tuple[str, str]]] = {
    "launch": ("a product launch this year", "launching a product"),
    "region": ("a launch in a new region this year", "launching a product in a new region"),
    "ipo_ready": (
        "a company ready for an IPO this year",
        "the size and the record an IPO needs",
    ),
}


def _milestone(y: BoardYear, turn: int, balance: Balance) -> Expectation:
    label, fix = MILESTONE_WORDS[y.milestone]
    year, month = turn_to_ym(turn)
    if y.milestone_turn is not None:
        return Expectation("milestone", "met", 1.0, label, "done", fix)
    late = year > y.year or month >= balance.board_room.expect.late_month
    return Expectation("milestone", "behind" if late else "open", 0.0, label, "none yet", fix)


def expectations(y: BoardYear, turn: int, balance: Balance) -> tuple[Expectation, ...]:
    """The year's expectations, growth first, with where each stands."""
    growth = _growth(y, balance)
    rest = (_money(y, balance), _milestone(y, turn, balance))
    return rest if growth is None else (growth, *rest)


def expectation_points(state: GameState, company_id: int, balance: Balance) -> float:
    """E (71.1): what the year's expectations add to the confidence target. Runway fallen
    behind takes nothing off here: 14.6's runway term already does."""
    y = state.board_room.latest(company_id)
    if y is None:
        return 0.0
    points = balance.board_room.expect.points
    sign = {"met": 1.0, "close": 0.0, "open": 0.0, "behind": -1.0}
    counted = [
        e
        for e in expectations(y, state.turn, balance)
        if not (e.key == "money" and e.status == "behind" and y.money_kind == "runway")
    ]
    return sum(points[e.key] * sign[e.status] for e in counted)


def furthest_behind(state: GameState, company_id: int, balance: Balance) -> Expectation | None:
    """The expectation that costs most: the least progress of those behind, else of those
    not met; None when every one is met."""
    y = state.board_room.latest(company_id)
    if y is None:
        return None
    unmet = [e for e in expectations(y, state.turn, balance) if e.status != "met"]
    order = ("behind", "close", "open")
    return min(unmet, key=lambda e: (order.index(e.status), e.share), default=None)


def _group(state: GameState, company_id: int) -> set[int]:
    """The companies whose launches count: the board's own and the player's others."""
    if not state.company(company_id).is_player:
        return {company_id}
    return {c.id for c in state.companies if c.is_player}


def _reached(
    state: GameState, y: BoardYear, balance: Balance, data: GameData, first: bool = False
) -> bool:
    """Whether the year's milestone is reached; `first`: a board's first look, when what is
    already live (a scenario's own products) was not done for it."""
    if y.milestone == "ipo_ready":
        from tst.sim.markets_public.ipo import readiness_problem

        if public_of(state, y.company_id) is not None:
            return True
        return readiness_problem(state, y.company_id, balance, data) is None
    group = _group(state, y.company_id)
    # a later look skips the month the year was set in: the look of that month judged it
    since = y.set_turn + (1 if first or state.turn > y.set_turn else 0)
    if y.milestone == "launch":
        return any(
            p.launched_turn is not None and p.launched_turn >= since
            for p in state.products
            if p.company_id in group
        )
    mine = {p.id for p in state.products if p.company_id in group}
    return any(r.product_id in mine and r.launched_turn >= since for r in state.product_regions)


def _margin(state: GameState, company_id: int) -> float:
    """The operating margin of the last 12 months on record (25.1's histories)."""
    company = state.company(company_id)
    n = min(MONTHS_PER_YEAR, len(company.mrr_history), len(company.op_history))
    revenue = sum(company.mrr_history[-n:]) if n else 0
    # money-exact: ratio
    return sum(company.op_history[-n:]) / revenue if revenue > 0 else 0.0


def _g6(state: GameState, company_id: int, balance: Balance) -> float | None:
    now, then = mrr_now_and_then(state, company_id, balance)
    return growth_6(now, then, balance.finance) if then > 0 else None


def _eligible(state: GameState, company_id: int, balance: Balance) -> list[str]:
    from tst.sim.markets_public.ipo import min_arr_cents

    company = state.company(company_id)
    group = _group(state, company_id)
    out = ["launch"]
    if any(p.company_id in group and p.status == "live" for p in state.products):
        out.append("region")
    arr = (company.mrr_history[-1] if company.mrr_history else 0) * MONTHS_PER_YEAR
    floor = times(min_arr_cents(balance), exact(balance.board_room.expect.ipo_ready_share))
    if (
        public_of(state, company_id) is None
        and company.stage >= balance.ipo.min_stage
        and arr >= floor
    ):
        out.append("ipo_ready")
    return [k for k in MILESTONES if k in out]


def _pick(weights: Sequence[tuple[str, float]], u: float) -> str:
    total = sum(w for _, w in weights)
    at = u * total
    for key, w in weights:
        at -= w
        if at < 0:
            return key
    return weights[-1][0]


def set_year(
    state: GameState, company_id: int, runway: int | None, rng: RngFactory, balance: Balance
) -> BoardYear:
    """What the board expects of the calendar year of `state.turn` (71.1)."""
    cfg = balance.board_room.expect
    year, _ = turn_to_ym(state.turn)
    noise, which, lenient, _spare = (
        float(x) for x in board_draw(rng, state.turn, company_id, YEAR_KEY, year)
    )
    g6 = _g6(state, company_id, balance)
    latest = last_round(state, company_id)
    target: float | None = None
    if g6 is not None:
        top = balance.board.expected_growth[latest.series] if latest is not None else g6
        faded = g6 * cfg.growth_fade * (1 + cfg.growth_noise * (2 * noise - 1))
        target = round(max(cfg.growth_floor, min(top, faded)), 2)
    if runway is None:
        kind = "margin"
        money = round(
            min(cfg.margin_cap, max(0.0, _margin(state, company_id) * cfg.margin_fade)), 2
        )
    else:
        kind = "runway"
        money = float(min(max(runway, cfg.runway_months.lo), cfg.runway_months.hi))
    eligible = _eligible(state, company_id, balance)
    return BoardYear(
        company_id=company_id,
        year=year,
        set_turn=state.turn,
        money_kind=kind,
        money_target=money,
        milestone=_pick([(k, cfg.weights[k]) for k in eligible], which),
        leniency=balance.board_room.decide.leniency * lenient,
        growth_target=target,
    )


def _look(
    state: GameState,
    y: BoardYear,
    runway: int | None,
    balance: Balance,
    data: GameData,
    first: bool = False,
) -> BoardYear:
    """The month end's figures against the year (71.1's progress)."""
    if y.milestone_turn is None and _reached(state, y, balance, data, first):
        y = replace(y, milestone_turn=state.turn)
    money = (
        _margin(state, y.company_id)
        if y.money_kind == "margin"
        else (float(runway) if runway is not None else None)
    )
    return replace(y, growth_now=_g6(state, y.company_id, balance), money_now=money)


def _january(state: GameState, y: BoardYear, before: BoardYear | None, balance: Balance) -> LogItem:
    parts = [e.label for e in expectations(y, state.turn, balance)]
    asks = f"{', '.join(parts[:-1])} and {parts[-1]}"
    last = ""
    if before is not None and before.verdict is not None:
        count = len(expectations(before, state.turn, balance))
        last = f"You met {before.verdict} of its {count} expectations last year. "
    return inbox_item(
        state.turn,
        y.company_id,
        "board_year_set",
        link_kind="finance",
        year=y.year,
        last=last,
        asks=asks,
    )


def expectations_month(
    state: GameState,
    company_id: int,
    runway: int | None,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Before the month's confidence: January's new expectations (or a board's first), and
    this month end's progress against the year."""
    room = state.board_room
    year, _ = turn_to_ym(state.turn)
    y = room.year(company_id, year)
    logs: list[LogItem] = []
    if y is None:
        before = room.latest(company_id)
        y = set_year(state, company_id, runway, rng, balance)
        y = _look(state, y, runway, balance, data, first=before is None)
        logs.append(_january(state, y, before, balance))
    else:
        y = _look(state, y, runway, balance, data)
    return state.evolve(board_room=room.with_year(y)), tuple(logs)


def move_board(state: GameState, company_id: int, points: float) -> GameState:
    """Every voting director's confidence moves by `points`, kept in 0-100."""
    if not points:
        return state
    for seat in state.board(company_id):
        if seat.confidence is not None:
            moved: BoardSeat = replace(
                seat, confidence=max(0.0, min(float(PCT), seat.confidence + points))
            )
            state = with_seat(state, moved)
    return state


def verdict_month(state: GameState, company_id: int, balance: Balance) -> GameState:
    """December, after the month's confidence: the year's verdict (71.1)."""
    year, month = turn_to_ym(state.turn)
    y = state.board_room.year(company_id, year)
    if month != DECEMBER or y is None or y.verdict is not None:
        return state
    each = expectations(y, state.turn, balance)
    met = sum(1 for e in each if e.status == "met")
    state = state.evolve(board_room=state.board_room.with_year(replace(y, verdict=met)))
    step = balance.board_room.expect.verdict_points
    return move_board(state, company_id, step if met == len(each) else -step if not met else 0.0)


# --- 71.2: decisions -------------------------------------------------------------------------


def published_line(
    state: GameState, company_id: int, decision: Decision, balance: Balance
) -> float | None:
    """The confidence a decision needs, as published; None where the board has already said
    yes (an acquisition mandate, 71.3)."""
    room = state.board_room
    if decision == "ipo":
        eased = room.granted(company_id, "ipo", state.turn) is not None
        return balance.ipo.board_min_confidence - (balance.board_room.ask.ipo_ease if eased else 0)
    if decision == "deal":
        if room.granted(company_id, "deal", state.turn) is not None:
            return None
        return balance.board_room.decide.deal_line
    return balance.board_room.decide.raise_line


def shown_confidence(value: float) -> str:
    """Rounded down: a board under a line never reads as at it."""
    return f"{int(value)}"


def why_not(state: GameState, company_id: int, balance: Balance) -> tuple[str, str]:
    """(what the board expected and what it sees, what would change its mind): public words."""
    worst = furthest_behind(state, company_id, balance)
    if worst is not None:
        return f"it expects {worst.label}, and it sees {worst.now}", worst.fix
    if state.board_room.latest(company_id) is None:
        return (
            "it has not set out this year's expectations yet",
            "growth and runway in line with your last round",
        )
    return (
        "every expectation of the year is met, but its confidence is still recovering",
        "a few more months like these",
    )


def refusal(
    state: GameState, company_id: int, decision: Decision, line: float, avg: float, balance: Balance
) -> str:
    expected, fix = why_not(state, company_id, balance)
    return (
        f"the board will not approve {DECISION_WORDS[decision]} below {line:.0f} confidence, and "
        f"it is at {shown_confidence(avg)}: {expected}. What would change its mind: {fix}"
    )


def published_problem(
    state: GameState, company_id: int, decision: Decision, balance: Balance
) -> str | None:
    """What a screen says of a decision: the refusal the published line would bring, or None.
    The board may still say yes a little under its line, so the screen warns, never forbids."""
    from tst.sim.finance.board import average_confidence

    avg = average_confidence(state, company_id)
    line = published_line(state, company_id, decision, balance)
    if avg is None or line is None or avg >= line:
        return None
    return refusal(state, company_id, decision, line, avg, balance)


def vote(state: GameState, company_id: int, decision: Decision, balance: Balance) -> str | None:
    """HIDDEN line. The board's answer to a decision put to it: None for a yes, else the
    refusal in public words (71.2). Never a no at or above the published line."""
    problem = published_problem(state, company_id, decision, balance)
    if problem is None:
        return None
    from tst.sim.finance.board import average_confidence

    y = state.board_room.latest(company_id)
    avg = average_confidence(state, company_id)
    line = published_line(state, company_id, decision, balance)
    assert avg is not None and line is not None
    if y is not None and avg >= line - y.leniency:
        return None
    return problem


def board_of(state: GameState, company_id: int) -> int:
    """The company whose board speaks for `company_id`: its own, else the listed entity's."""
    from tst.sim.finance.board import average_confidence

    if average_confidence(state, company_id) is not None or not state.company(company_id).is_player:
        return company_id
    return listed_id(state)


def own_value_cents(state: GameState, company_id: int) -> int:
    """What the company is worth to its board: its market cap, else its last post-money."""
    public = public_of(state, company_id)
    if public is not None:
        from tst.sim.markets_public.public import outstanding_shares

        return public.price_cents * outstanding_shares(state, company_id)
    latest = last_round(state, company_id)
    if latest is None:
        return 0
    return (latest.pre_money_cents or 0) + (latest.amount_cents or 0)


def large_over_cents(state: GameState, company_id: int, balance: Balance) -> int:
    """The price over which the board votes on an acquisition; 0: the company has no value."""
    return times(own_value_cents(state, company_id), exact(balance.board_room.decide.deal_share))


def large_deal(state: GameState, company_id: int, price_cents: int, balance: Balance) -> bool:
    """An acquisition the board votes on: priced over deal_share of the company's value."""
    return price_cents > large_over_cents(state, company_id, balance) > 0


def deal_vote(state: GameState, acquirer_id: int, price_cents: int, balance: Balance) -> str | None:
    """HIDDEN line (`vote`). The board's no to an offer at this price, or None."""
    company_id = board_of(state, acquirer_id)
    if not large_deal(state, company_id, price_cents, balance):
        return None
    return vote(state, company_id, "deal", balance)


# --- 71.2: warnings --------------------------------------------------------------------------


def live_lines(state: GameState, company_id: int, balance: Balance) -> dict[str, float]:
    """The lines that matter to this company now, published, lowest first."""
    company = state.company(company_id)
    listed = public_of(state, company_id) is not None
    lines: dict[str, float | None] = {JOB: balance.board.removal_below}
    lines["deal"] = published_line(state, company_id, "deal", balance)
    if listed:
        lines["raise"] = published_line(state, company_id, "raise", balance)
    elif company.stage >= balance.ipo.min_stage:
        lines["ipo"] = published_line(state, company_id, "ipo", balance)
    found = {k: v for k, v in lines.items() if v is not None}
    return dict(sorted(found.items(), key=lambda kv: (kv[1], kv[0])))


def warnings_month(
    state: GameState, company_id: int, balance: Balance
) -> tuple[GameState, tuple[LogItem, ...]]:
    """After the month's confidence: at most one warning, for the lowest line the board is
    near or under and has not warned of (71.2)."""
    from tst.sim.finance.board import average_confidence

    y = state.board_room.latest(company_id)
    avg = average_confidence(state, company_id)
    if y is None or avg is None:
        return state, ()
    cfg = balance.board_room.decide
    lines = live_lines(state, company_id, balance)
    warned = tuple(k for k in y.warned if k in lines and avg < lines[k] + cfg.clear_margin)
    due = next(
        (k for k, v in lines.items() if k not in warned and avg < v + cfg.warn_margin),
        None,
    )
    logs: tuple[LogItem, ...] = ()
    if due is not None:
        expected, fix = why_not(state, company_id, balance)
        line = lines[due]
        logs = (
            inbox_item(
                state.turn,
                company_id,
                "board_line_near",
                link_kind="finance",
                decision=LINE_WORDS[due],
                line=f"{line:.0f}",
                confidence=shown_confidence(avg),
                state="under" if avg < line else "close to",
                expected=expected,
                fix=fix,
            ),
        )
        # one letter covers every higher line it is also near
        warned = tuple(k for k in lines if k in warned or avg < lines[k] + cfg.warn_margin)
    if warned != y.warned:
        state = state.evolve(board_room=state.board_room.with_year(replace(y, warned=warned)))
    return state, logs
