"""The board's year, lines, requests and asks as the player sees them (docs/formulas.md 71.6,
M77). The only API reader of `GameState.board_room`. Never `leniency` or `firmness`: a line is
the published one, a request is its words."""

from __future__ import annotations

from tst.api.schemas.finance import (
    BoardAskOut,
    BoardExpectationOut,
    BoardLineOut,
    BoardMoveOut,
    BoardRequestOut,
    BoardYearOut,
)
from tst.loader import LoadedData
from tst.sim.calendar import format_turn
from tst.sim.finance.board import average_confidence
from tst.sim.finance.board_config import ASK_KINDS
from tst.sim.finance.board_models import BoardRequest
from tst.sim.finance.board_requests import ASK_WORDS, ask_problem, request_words
from tst.sim.finance.board_year import (
    JOB,
    LINE_WORDS,
    Decision,
    expectations,
    large_over_cents,
    live_lines,
    own_value_cents,
    published_line,
    published_problem,
    refusal,
    why_not,
)
from tst.sim.state import GameState

MOVE_WORDS = {
    "explain": "Explain why, for more time",
    "commit": "Commit to part of it",
    "push_back": "Push back, to drop it",
}
SCREEN_WORDS = {"deal": "a large acquisition"}  # the Board screen has no deal in view
PAST = 6  # tunable-exempt: how many settled requests the screen lists


def year_out(state: GameState, company_id: int, data: LoadedData) -> BoardYearOut | None:
    y = state.board_room.latest(company_id)
    if y is None:
        return None
    before = state.board_room.year(company_id, y.year - 1)
    judged = before is not None and before.verdict is not None
    return BoardYearOut(
        year=y.year,
        set_label=format_turn(y.set_turn),
        expectations=[
            BoardExpectationOut(key=e.key, label=e.label, now=e.now, status=e.status, fix=e.fix)
            for e in expectations(y, state.turn, data.balance)
        ],
        met_last_year=before.verdict if before is not None else None,
        count_last_year=len(expectations(before, state.turn, data.balance))
        if before is not None and judged
        else None,
    )


def lines_out(state: GameState, company_id: int, data: LoadedData) -> list[BoardLineOut]:
    b = data.balance
    avg = average_confidence(state, company_id)
    if avg is None:
        return []
    out = []
    for key, line in live_lines(state, company_id, b).items():
        under = avg < line
        near = avg < line + b.board_room.decide.warn_margin
        reason = None
        if under and key == JOB:
            expected, fix = why_not(state, company_id, b)
            reason = (
                f"a director under {line:.0f} for {b.board.removal_months} months votes to "
                f"remove you: {expected}. What would change its mind: {fix}"
            )
        elif under:
            decision: Decision = key  # type: ignore[assignment]
            reason = refusal(state, company_id, decision, line, avg, b)
        out.append(
            BoardLineOut(
                key=key,
                label=SCREEN_WORDS.get(key, LINE_WORDS[key]),
                confidence_needed=line,
                status="under" if under else "near" if near else "clear",
                reason=reason,
            )
        )
    return out


def _request(state: GameState, r: BoardRequest, data: LoadedData) -> BoardRequestOut:
    open_now = r.status == "open"
    lapse = data.balance.board_room.request.lapse
    can = open_now and not r.negotiated
    return BoardRequestOut(
        kind=r.kind,
        words=request_words(r),
        status=r.status,
        made_label=format_turn(r.made_turn),
        answer_by=format_turn(r.made_turn + lapse) if open_now else None,
        due=format_turn(r.deadline_turn)
        if r.status == "accepted" and r.deadline_turn is not None
        else None,
        moves=[BoardMoveOut(key=k, label=v) for k, v in MOVE_WORDS.items()] if can else [],
    )


def request_out(state: GameState, company_id: int, data: LoadedData) -> BoardRequestOut | None:
    r = state.board_room.open_request(company_id)
    return _request(state, r, data) if r is not None else None


def past_out(state: GameState, company_id: int, data: LoadedData) -> list[BoardRequestOut]:
    settled = [r for r in state.board_room.requests_of(company_id) if r.status != "open"]
    return [_request(state, r, data) for r in reversed(settled[-PAST:])]


def asks_out(state: GameState, company_id: int, data: LoadedData) -> list[BoardAskOut]:
    out = []
    for key in ASK_KINDS:
        past = [a for a in state.board_room.asks_of(company_id) if a.kind == key]
        last = past[-1] if past else None
        out.append(
            BoardAskOut(
                key=key,
                label=ASK_WORDS[key],
                problem=ask_problem(state, company_id, key, data.balance),
                granted=last.granted if last else None,
                reason=last.reason if last else None,
                asked_label=format_turn(last.turn) if last else None,
                until_label=format_turn(last.until_turn) if last else None,
            )
        )
    return out


def deal_board(
    state: GameState, company_id: int, data: LoadedData
) -> tuple[int | None, str | None]:
    """(the price over which the board votes, what it would say today), for the deal screens;
    (None, None) where it has no vote: no board, or a mandate."""
    b = data.balance
    if average_confidence(state, company_id) is None or own_value_cents(state, company_id) <= 0:
        return None, None
    if published_line(state, company_id, "deal", b) is None:
        return None, None
    return large_over_cents(state, company_id, b), published_problem(state, company_id, "deal", b)
