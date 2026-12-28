"""What the board asks of the CEO, and the CEO of the board (docs/formulas.md 71.3, M77). Pure.

A request's `firmness` and the year's `leniency` are HIDDEN: an answer says what was decided
and why, never how near it was."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Final, Literal

from simcore.kernel.money import format_money, times

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import FinanceRuleError
from tst.sim.finance.board_config import ASK_KINDS, REQUEST_KINDS, REQUEST_MOVES
from tst.sim.finance.board_models import BoardAsk, BoardRequest
from tst.sim.finance.board_year import (
    PCT,
    REQUEST_KEY,
    board_draw,
    board_of,
    expectation_points,
    furthest_behind,
    move_board,
)
from tst.sim.log import LogItem, inbox_item
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

if TYPE_CHECKING:
    from tst.sim.actions.hiring import Outcome

CFO: Final = "cfo"  # tunable-exempt: 18.3's seat
REMEMBERED: Final = ("refused", "lapsed", "missed")
ASK_WORDS: Final[dict[str, str]] = {
    "budget": "a year's budget",
    "deal": "a mandate for a large acquisition",
    "ipo": "an IPO window",
}


# --- Words ------------------------------------------------------------------------------------


def request_words(r: BoardRequest) -> str:
    """What the board asks, in one line."""
    if r.kind == "cut_burn":
        return (
            f"cut the monthly burn by {round(r.share * PCT)}% within {r.months} months, to "
            f"{format_money(burn_target(r))}"
        )
    if r.kind == "hire_cfo":
        return f"fill the CFO's seat within {r.months} months"
    if r.kind == "independent":
        return "give a seat to an independent director"
    return f"launch in no new region for {r.months} months"


def burn_target(r: BoardRequest) -> int:
    return r.baseline_cents - times(r.baseline_cents, r.share)


# --- The month (phase 10) --------------------------------------------------------------------


def _group(state: GameState, company_id: int) -> set[int]:
    if not state.company(company_id).is_player:
        return {company_id}
    return {c.id for c in state.companies if c.is_player}


def _region_since(state: GameState, company_id: int, turn: int) -> bool:
    """A product of the group launched in a new region after `turn`."""
    group = _group(state, company_id)
    mine = {p.id for p in state.products if p.company_id in group}
    return any(r.product_id in mine and r.launched_turn > turn for r in state.product_regions)


def eligible_requests(
    state: GameState, company_id: int, runway: int | None, balance: Balance
) -> tuple[str, ...]:
    """The kinds the board could ask for now, in REQUEST_KINDS order (71.3)."""
    from tst.sim.org.executives import seats_in_play

    cfg = balance.board_room.request
    seats = state.board(company_id)
    group = _group(state, company_id)
    live = any(p.company_id in group and p.status == "live" for p in state.products)
    ok = {
        "cut_burn": runway is not None and runway < cfg.cut_runway,
        "hire_cfo": seats_in_play(state, company_id, balance)
        and state.seat_holder(company_id, CFO) is None,
        "independent": len(seats) < balance.board.max_seats
        and sum(1 for s in seats if s.kind == "independent") < cfg.independents,
        "delay_region": live
        and (runway is not None or _region_since(state, company_id, state.turn - MONTHS_PER_YEAR)),
    }
    return tuple(k for k in REQUEST_KINDS if ok[k])


def _new_request(
    state: GameState,
    company_id: int,
    runway: int | None,
    avg: float,
    burn: Callable[[], int],
    rng: RngFactory,
    balance: Balance,
) -> BoardRequest | None:
    cfg = balance.board_room.request
    kinds = eligible_requests(state, company_id, runway, balance)
    if not kinds:
        return None
    whether, which, size, firm = (
        float(x) for x in board_draw(rng, state.turn, company_id, REQUEST_KEY, state.turn)
    )
    if whether >= (cfg.chance if avg >= cfg.calm else cfg.uneasy_chance):
        return None
    kind = kinds[min(len(kinds) - 1, int(which * len(kinds)))]
    share, baseline = 0.0, 0
    if kind == "cut_burn":
        share = round(cfg.cut.lo + (cfg.cut.hi - cfg.cut.lo) * size, 2)
        baseline = max(0, burn())
        if not baseline:
            return None
    months = {
        "cut_burn": cfg.cut_months,
        "hire_cfo": cfg.cfo_months,
        "independent": cfg.independent_months,
        "delay_region": cfg.delay_months,
    }[kind]
    return BoardRequest(
        company_id=company_id,
        made_turn=state.turn,
        kind=kind,
        firmness=cfg.firmness.lo + (cfg.firmness.hi - cfg.firmness.lo) * firm,
        share=share,
        baseline_cents=baseline,
        months=months,
    )


def _judge(
    state: GameState, r: BoardRequest, burn: Callable[[], int], balance: Balance
) -> str | None:
    """An accepted request's outcome this month end: kept, missed, or None while it runs."""
    assert r.deadline_turn is not None and r.answered_turn is not None
    due = state.turn >= r.deadline_turn
    if r.kind == "cut_burn":
        if burn() <= burn_target(r):
            return "kept"
        return "missed" if due else None
    if r.kind == "hire_cfo":
        if state.seat_holder(r.company_id, CFO) is not None:
            return "kept"
        return "missed" if due else None
    if _region_since(state, r.company_id, r.answered_turn):  # delay_region
        return "missed"
    return "kept" if due else None


def requests_month(
    state: GameState,
    company_id: int,
    runway: int | None,
    avg: float,
    burn: Callable[[], int],
    rng: RngFactory,
    balance: Balance,
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Before the month's confidence: accepted requests are judged, an unanswered one lapses,
    and a new one may come. `burn` gives the projected net burn, read only when needed."""
    cfg = balance.board_room.request
    logs: list[LogItem] = []

    def note(template: str, r: BoardRequest) -> None:
        logs.append(
            inbox_item(
                state.turn, company_id, template, link_kind="finance", request=request_words(r)
            )
        )

    for r in state.board_room.requests_of(company_id):
        result: str | None = None
        if r.status == "accepted":
            result = _judge(state, r, burn, balance)
        elif r.status == "open" and state.turn >= r.made_turn + cfg.lapse:
            result = "lapsed"
        if result is None:
            continue
        state = state.evolve(board_room=state.board_room.with_request(replace(r, status=result)))
        state = move_board(
            state,
            company_id,
            {"kept": cfg.kept, "missed": -cfg.missed, "lapsed": -cfg.lapsed}[result],
        )
        note(f"board_request_{result}", r)
    room = state.board_room
    last = max((r.made_turn for r in room.requests_of(company_id)), default=None)
    busy = any(r.status in ("open", "accepted") for r in room.requests_of(company_id))
    if busy or (last is not None and state.turn < last + cfg.spacing):
        return state, tuple(logs)
    new = _new_request(state, company_id, runway, avg, burn, rng, balance)
    if new is not None:
        state = state.evolve(board_room=room.with_request(new))
        note("board_request_made", new)
    return state, tuple(logs)


# --- Actions ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AnswerBoardRequest:
    """Accept, refuse, or negotiate with one of M48's board moves (71.3)."""

    actor_id: int
    answer: str  # accept, refuse or negotiate
    move: str = ""  # negotiate: explain, commit or push_back
    kind: Literal["answer_board_request"] = "answer_board_request"


@dataclass(frozen=True, slots=True)
class AskBoard:
    """Ask the board for a budget, an acquisition mandate or an IPO window (71.3)."""

    actor_id: int
    ask: str
    kind: Literal["ask_board"] = "ask_board"


type BoardAction = AnswerBoardRequest | AskBoard
ACTION_TYPES: Final[dict[str, type]] = {
    "answer_board_request": AnswerBoardRequest,
    "ask_board": AskBoard,
}


def _confidence(state: GameState, company_id: int) -> float:
    from tst.sim.finance.board import average_confidence

    avg = average_confidence(state, company_id)
    if avg is None:
        raise FinanceRuleError("the company has no board to answer")
    return avg


def _accept(
    state: GameState,
    r: BoardRequest,
    points: float,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> GameState:
    """A yes: an independent director is seated at once; anything else gets its deadline."""
    status = "accepted"
    if r.kind == "independent":
        from tst.sim.finance.board import _add_seat

        state = _add_seat(state, r.company_id, "independent", rng, balance, data, round_id=None)
        status, points = "kept", points + balance.board_room.request.kept
    done = replace(r, status=status, answered_turn=state.turn, deadline_turn=state.turn + r.months)
    state = state.evolve(board_room=state.board_room.with_request(done))
    return move_board(state, r.company_id, points)


def talk_score(state: GameState, company_id: int, move: str, balance: Balance) -> float:
    """HIDDEN (it reads the founder's true skills): how good a negotiation is (71.3)."""
    from tst.sim.meetings.agenda import founder_factor

    cfg = balance.board_room.request
    founder = state.founder_of(state.player.id)
    skills = founder.skills.as_dict() if founder is not None else {}
    factor = founder_factor(skills, balance.meetings)
    trust = (_confidence(state, company_id) - PCT / 2) / PCT
    return cfg.moves[move] + cfg.skill_weight * (factor - 1) + cfg.trust_weight * trust


def _negotiate(
    state: GameState,
    r: BoardRequest,
    move: str,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, str]:
    cfg = balance.board_room.request
    if move not in REQUEST_MOVES:
        raise FinanceRuleError(f"negotiate with one of {', '.join(REQUEST_MOVES)}")
    if r.negotiated:
        raise FinanceRuleError("you have already argued this request: accept it or refuse it")
    won = talk_score(state, r.company_id, move, balance) >= r.firmness
    r = replace(r, negotiated=move)
    if not won:
        state = state.evolve(board_room=state.board_room.with_request(r))
        return move_board(state, r.company_id, -cfg.failed_talk), "board_request_stands"
    if move == "push_back":
        done = replace(r, status="dropped", answered_turn=state.turn)
        state = state.evolve(board_room=state.board_room.with_request(done))
        return move_board(state, r.company_id, -cfg.dropped), "board_request_dropped"
    if r.kind == "delay_region":  # a delay softens by being shorter, whichever the move
        r = replace(r, months=max(1, r.months - cfg.extra_months))
    elif move == "commit" and r.kind == "cut_burn":
        r = replace(r, share=round(r.share * cfg.ease, 2))
    else:
        r = replace(r, months=r.months + cfg.extra_months)
    return _accept(state, r, cfg.accepted, rng, balance, data), "board_request_softened"


def _answer(
    state: GameState,
    action: AnswerBoardRequest,
    company_id: int,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, str, BoardRequest]:
    cfg = balance.board_room.request
    r = state.board_room.open_request(company_id)
    if r is None:
        raise FinanceRuleError("the board has no open request")
    if action.answer == "accept":
        state = _accept(state, r, cfg.accepted, rng, balance, data)
        template = "board_request_accepted"
    elif action.answer == "refuse":
        done = replace(r, status="refused", answered_turn=state.turn)
        state = state.evolve(board_room=state.board_room.with_request(done))
        state = move_board(state, company_id, -cfg.refused)
        template = "board_request_refused"
    elif action.answer == "negotiate":
        state, template = _negotiate(state, r, action.move, rng, balance, data)
    else:
        raise FinanceRuleError("accept, negotiate or refuse")
    now = next(x for x in state.board_room.requests_of(company_id) if x.made_turn == r.made_turn)
    return state, template, now


def _settled(r: BoardRequest) -> int:
    """The month a request ended: its deadline, else its answer, else when it was made."""
    if r.deadline_turn is not None:
        return r.deadline_turn
    return r.answered_turn if r.answered_turn is not None else r.made_turn


def remembered(state: GameState, company_id: int, balance: Balance) -> int:
    """Refusals, lapses and broken yeses the board still remembers (71.3)."""
    since = state.turn - balance.board_room.request.memory_months
    return sum(
        1
        for r in state.board_room.requests_of(company_id)
        if r.status in REMEMBERED and _settled(r) > since
    )


def ask_problem(state: GameState, company_id: int, ask: str, balance: Balance) -> str | None:
    """Why the question cannot be put now, or None (public)."""
    from tst.sim.state import public_of

    if ask not in ASK_KINDS:
        return f"ask for one of {', '.join(ASK_KINDS)}"
    room = state.board_room
    if room.granted(company_id, ask, state.turn) is not None:
        return "the board has already agreed"
    if ask == "ipo" and public_of(state, company_id) is not None:
        return "the company is already listed"
    past = [a for a in room.asks_of(company_id) if a.kind == ask and not a.granted]
    if past and state.turn < past[-1].until_turn:
        return f"the board said no; ask again in {past[-1].until_turn - state.turn} months"
    return None


def _ask(
    state: GameState, action: AskBoard, company_id: int, balance: Balance
) -> tuple[GameState, BoardAsk]:
    """The answer, its reason in public words: the year's expectations, then the memory."""
    cfg = balance.board_room.ask
    problem = ask_problem(state, company_id, action.ask, balance)
    if problem is not None:
        raise FinanceRuleError(problem)
    avg = _confidence(state, company_id)
    memory = remembered(state, company_id, balance)
    points = expectation_points(state, company_id, balance)
    score = avg + points - balance.board_room.request.memory_points * memory
    y = state.board_room.latest(company_id)
    need = cfg.needs[action.ask]
    yes = score >= need - (y.leniency if y is not None else 0.0)
    worst = furthest_behind(state, company_id, balance)
    at = f"confidence is {int(avg)}"
    if yes:
        why = f"{at} and the year is on course" if points > 0 else f"{at}, enough for this"
    else:
        parts = [f"{at} and this needs about {need:.0f}"]
        if worst is not None:
            parts.append(f"it expects {worst.label}, and it sees {worst.now}")
        if memory:
            parts.append(
                "it remembers a request you turned down or did not finish"
                if memory == 1
                else f"it remembers {memory} requests you turned down or did not finish"
            )
        why = "; ".join(parts)
        if worst is not None:
            why += f". What would change its mind: {worst.fix}"
    until = state.turn + (cfg.months[action.ask] if yes else cfg.cooldown)
    answer = BoardAsk(company_id, state.turn, action.ask, yes, until, why)
    return state.evolve(board_room=state.board_room.with_ask(answer)), answer


def apply_board(
    state: GameState, action: Any, rng: RngFactory, balance: Balance, data: GameData
) -> Outcome:
    """An answer to the board or a question to it (actions `answer_board_request`,
    `ask_board`): the founder's, as CEO."""
    from tst.sim.actions.hiring import Outcome, acting_company, spend_energy

    mine = acting_company(state, action.actor_id)
    founder = state.founder_of(mine)
    if founder is None or founder.id != action.actor_id:
        raise FinanceRuleError("only the founder answers the board")
    company_id = board_of(state, mine)
    if isinstance(action, AnswerBoardRequest):
        state, template, r = _answer(state, action, company_id, rng, balance, data)
        log = inbox_item(
            state.turn, company_id, template, link_kind="finance", request=request_words(r)
        )
        return Outcome(state, (), (log,))
    state, answer = _ask(state, action, company_id, balance)
    state = spend_energy(
        state, action.actor_id, "ask_board", balance, cost=balance.board_room.ask.energy
    )
    log = inbox_item(
        state.turn,
        company_id,
        "board_ask_yes" if answer.granted else "board_ask_no",
        link_kind="finance",
        ask=ASK_WORDS[action.ask],
        reason=answer.reason,
        months=answer.until_turn - state.turn,
    )
    return Outcome(state, (), (log,))
