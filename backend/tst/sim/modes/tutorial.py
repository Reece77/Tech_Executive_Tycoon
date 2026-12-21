"""The tutorial campaign (M65): five chapters, each played as a scenario game (63.1) whose
`GameMode.scenario` is "tutorial/<key>". Its goal is a checklist: every step holds at once,
judged each month by 63.1's judge (`scenarios.reached`, goal kind "tutorial"); the deadline
judges it either way.

Pure and read-only except `apply_start`, which sets chapter 3's scripted rival price once at
the start (an existing rival price lever; no stream, no new rule). The coach's lines are
written text from `tutorial.yaml`, never the LLM."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final

from simcore.kernel.money import times

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import InvalidModeError
from tst.sim.ledger import LedgerBalances
from tst.sim.modes.tutorial_config import TUTORIAL_PREFIX, TutorialChapter, TutorialStep
from tst.sim.products.models import SELLING, Product
from tst.sim.state import GameState, public_of, with_company, with_product_segment

CENTS_A_DOLLAR: Final = 100  # tunable-exempt: cents in a dollar
MONTHS_A_YEAR: Final = 12  # tunable-exempt: calendar
PERCENT: Final = 100  # tunable-exempt: a share shown as a percentage


def is_tutorial_key(key: str | None) -> bool:
    return key is not None and key.startswith(TUTORIAL_PREFIX)


def chapter_key(key: str) -> str:
    """ "found_and_ship" or "tutorial/found_and_ship" -> "tutorial/found_and_ship"."""
    return key if is_tutorial_key(key) else TUTORIAL_PREFIX + key


def chapter(data: GameData, key: str) -> TutorialChapter:
    found = data.tutorial_chapter(chapter_key(key))
    if found is None:
        raise InvalidModeError(f"no tutorial chapter {key!r}")
    return found


def of_state(state: GameState, data: GameData) -> TutorialChapter | None:
    """The chapter a save plays, or None outside the tutorial."""
    mode = state.mode
    if mode is None or mode.kind != "scenario" or not is_tutorial_key(mode.scenario):
        return None
    assert mode.scenario is not None
    return data.tutorial_chapter(mode.scenario)


def next_chapter(data: GameData, key: str) -> TutorialChapter | None:
    """The chapter after `key`, which completing it unlocks; None after the last."""
    keys = [c.key for c in data.tutorial]
    i = keys.index(chapter_key(key))
    return data.tutorial[i + 1] if i + 1 < len(keys) else None


# --- The steps -------------------------------------------------------------------------------


def _live(state: GameState, cid: int) -> list[Product]:
    return [p for p in state.company_products(cid) if p.status in SELLING]


def _first(state: GameState, ch: TutorialChapter) -> Product | None:
    """The chapter's first product (its start's), by name."""
    if not ch.products:
        return None
    name = ch.products[0].name
    return next((p for p in state.company_products(state.player.id) if p.name == name), None)


def customers(state: GameState, cid: int) -> float:
    return sum(s.customers for p in _live(state, cid) for s in state.segments_of(p.id))


def _regions(state: GameState, cid: int) -> int:
    """Regions a product of the company sells in: home, and each launched region (19.5)."""
    mine = {p.id for p in _live(state, cid)}
    if not mine:
        return 0
    away = {r.region for r in state.product_regions if r.product_id in mine and r.live(state.turn)}
    return 1 + len(away)


def step_done(
    step: TutorialStep,
    ch: TutorialChapter,
    state: GameState,
    start_turn: int,
    balance: Balance,
) -> bool:
    """Whether one step holds now. Pure: reads only what the player can see."""
    cid = state.player.id
    kind = step.check
    if kind == "hires":
        hired = [e for e in state.staff(cid) if not state.person(e.person_id).is_founder]
        return len(hired) >= (step.n or 0)
    if kind == "launched":
        return any(p.launched_turn is not None for p in state.company_products(cid))
    if kind == "customers":
        return customers(state, cid) >= (step.n or 0)
    if kind == "marketing":
        return any(p.marketing_budget_cents > 0 for p in _live(state, cid))
    if kind in ("price_changed", "responded", "customers_growth"):
        return _first_product_step(step, ch, state)
    if kind == "round":
        return any(
            r.series == step.series
            and r.status == "closed"
            and (r.closed_turn if r.closed_turn is not None else 0) >= start_turn
            for r in state.company_rounds(cid)
        )
    if kind == "arr_gate":
        assert step.series is not None
        gates = balance.finance.round.gate_arr_cents
        gate = next(v for k, v in gates.items() if k == step.series)
        history = state.company(cid).mrr_history
        return (history[-1] if history else 0) * MONTHS_A_YEAR >= gate
    if kind == "regions":
        return _regions(state, cid) >= (step.n or 0)
    if kind == "seat":
        assert step.seat is not None
        return state.seat_holder(cid, step.seat) is not None
    if kind == "board":
        from tst.sim.finance.board import average_confidence

        confidence = average_confidence(state, cid)
        return confidence is not None and confidence >= balance.ipo.board_min_confidence
    if kind == "listed":
        return public_of(state, cid) is not None
    # M67r-B (review 11 item 19): only an acquisition agreed in a negotiation counts
    talked = state.mode.talked_targets if state.mode is not None else ()
    closed = [
        a
        for a in state.acquisitions
        if a.acquirer_id == cid and a.closed_turn >= start_turn and a.target_id in talked
    ]
    if kind == "acquired":
        return bool(closed)
    return any(a.mode == "integrate" for a in closed)  # integrated


def _first_product_step(step: TutorialStep, ch: TutorialChapter, state: GameState) -> bool:
    product = _first(state, ch)
    if product is None:
        return False
    spec = ch.products[0]
    if step.check == "customers_growth":
        start = sum(s.customers for s in spec.segments.values())
        now = sum(s.customers for s in state.segments_of(product.id))
        return now >= (step.ratio or 0) * start
    segments = {
        s.segment: s.price_cents for s in state.segments_of(product.id) if s.price_cents is not None
    }
    start_price = {k: round(v.price_dollars * CENTS_A_DOLLAR) for k, v in spec.segments.items()}
    if step.check == "price_changed":
        return any(segments.get(k, v) != v for k, v in start_price.items())
    # responded: a lower price, marketing, or a segment it did not sell to at the start
    lower = any(segments.get(k, v) < v for k, v in start_price.items())
    niche = any(k not in start_price for k in segments)
    return lower or niche or product.marketing_budget_cents > 0


@dataclass(frozen=True, slots=True)
class StepState:
    step: TutorialStep
    done: bool


def steps(
    state: GameState, balance: Balance, data: GameData
) -> tuple[TutorialChapter, tuple[StepState, ...]] | None:
    """The chapter's steps, each ticked from state now; None outside the tutorial."""
    ch = of_state(state, data)
    if ch is None or state.mode is None:
        return None
    start = state.mode.start_turn
    return ch, tuple(StepState(s, step_done(s, ch, state, start, balance)) for s in ch.steps)


def reached(
    state: GameState,
    _balances: LedgerBalances,
    data: GameData,
    start_turn: int,
    balance: Balance,
) -> bool:
    """The chapter's goal (63.1's judge, goal kind "tutorial"): every step at once."""
    ch = of_state(state, data)
    if ch is None:
        return False
    return all(step_done(s, ch, state, start_turn, balance) for s in ch.steps)


def coach_line(ch: TutorialChapter, done: tuple[StepState, ...]) -> str:
    """The coach's line now: the first step not yet done, else the closing line."""
    for s in done:
        if not s.done:
            return s.step.hint
    return "Every step is done: the chapter completes at this month's end."


# --- The start -------------------------------------------------------------------------------


def _rivals(state: GameState, ch: TutorialChapter) -> list[Product]:
    category = ch.products[0].category
    return [
        p
        for p in state.products
        if p.company_id != state.player.id and p.category == category and p.status in SELLING
    ]


def undercut_of(state: GameState, ch: TutorialChapter) -> Product | None:
    """Chapter 3's undercut rival product, the same at the start and at any month after
    (M67r-B, review 11 item 19): the named company's product in the first product's category;
    else the rival product with the most customers in the segments the player sells to, among
    those priced in one of them (a product with no priced shared segment is never chosen)."""
    if ch.undercut is None or not ch.products:
        return None
    spec = ch.products[0]
    rivals = _rivals(state, ch)
    named = ch.undercut.company
    if named is not None:
        for p in sorted(rivals, key=lambda p: p.id):
            if state.company(p.company_id).name == named:
                return p

    def priced(p: Product) -> bool:
        return any(
            s.segment in spec.segments and s.price_cents is not None
            for s in state.segments_of(p.id)
        )

    def shared(p: Product) -> float:
        return sum(s.customers for s in state.segments_of(p.id) if s.segment in spec.segments)

    candidates = [p for p in rivals if priced(p)]
    if not candidates:
        return None
    return max(candidates, key=lambda p: (shared(p), -p.id))


def _seed_arr(state: GameState) -> GameState:
    """M67r-B (review 11 item 30): the start month's MRR as the history's first month, so ARR
    (and the Fundraising tab's gate) reads the chapter's revenue before a month has played."""
    from tst.sim.org.pitches import product_mrr

    player = state.player
    mrr = sum(
        product_mrr(state, p.id) for p in state.company_products(player.id) if p.status == "live"
    )
    if not mrr or player.mrr_history:
        return state
    return with_company(state, replace(player, mrr_history=(mrr,)))


def apply_start(state: GameState, key: str, data: GameData, balance: Balance) -> GameState:
    """Every chapter: ARR seeded at the start (`_seed_arr`). Chapter 3's scripted rival
    (`undercut`, `undercut_of`), priced at `share` of the player's start price in every segment
    both sell to (and at `quality`, if given). M71 (playtest 7, card 1): the cut is a price war
    on the player until the chapter's deadline (67.4's, so the rival holds its price instead of
    stepping back to its target each month), and a move in the news the month it starts."""
    ch = chapter(data, key)
    state = _seed_arr(state)
    rival = undercut_of(state, ch)
    if rival is None or ch.undercut is None:
        return state
    spec = ch.products[0]
    cut = ch.undercut
    cut_segments: list[str] = []
    for seg in state.segments_of(rival.id):
        mine = spec.segments.get(seg.segment)
        if mine is not None:
            price = times(round(mine.price_dollars * CENTS_A_DOLLAR), cut.share)
            state = with_product_segment(state, replace(seg, price_cents=price))
            cut_segments.append(seg.segment)
    if cut.quality is not None:
        from tst.sim.state import with_product

        state = with_product(state, replace(rival, quality=max(rival.quality, cut.quality)))
    return _declare_war(state, ch, rival, cut_segments, data, balance)


def _declare_war(
    state: GameState,
    ch: TutorialChapter,
    rival: Product,
    segments: list[str],
    data: GameData,
    balance: Balance,
) -> GameState:
    """M71: chapter 3's cut as 67.4's price war on the player in each cut segment, running to
    the deadline, and one `price_cut` move naming it (Competitors' news, the headlines)."""
    from tst.sim.modes.scenarios import deadline_turn
    from tst.sim.rivals.models import RivalMove
    from tst.sim.rivals.strategy.ledger import start_war
    from tst.sim.rivals.strategy.models import PriceWar
    from tst.sim.state import with_rival_move

    if not segments:
        return state
    company = state.company(rival.company_id)
    mine = next(p for p in state.company_products(state.player.id) if p.name == ch.products[0].name)
    for segment in segments:
        war = PriceWar(
            company_id=company.id,
            target_id=state.player.id,
            product_id=rival.id,
            segment=segment,
            start_turn=state.turn,
            end_turn=deadline_turn(ch),
        )
        state = start_war(state, war, balance)
    labels = " and ".join(data.segment(s).label for s in segments)
    share = round((ch.undercut.share if ch.undercut else 0) * PERCENT)
    move_id, ids = state.next_ids.take("rival_move")
    move = RivalMove(
        id=move_id,
        company_id=company.id,
        turn=state.turn,
        action="price_cut",
        product_id=rival.id,
        segment=segments[0],
        detail=(
            f"{company.name} cut {rival.name}'s prices to {share}% of {mine.name}'s in {labels},"
            " starting a price war"
        ),
    )
    return with_rival_move(state.evolve(next_ids=ids), move)


def rival_of(state: GameState, data: GameData) -> Product | None:
    """Chapter 3's rival as the coach names it: the product `apply_start` undercut."""
    ch = of_state(state, data)
    if ch is None:
        return None
    return undercut_of(state, ch)
