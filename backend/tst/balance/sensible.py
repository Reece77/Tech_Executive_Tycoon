"""v7's sensible player (M67 sub-task 2; CLAUDE.md section 9 rule 2): what every balance script
does each month after its own actions, as a sensible player of M62's rivals and M63's people
would. `Game.turn` runs it; each step spends only the energy the script's own actions left, and
a step the rules refuse (no energy, no cash) is simply not taken that month.

- **Contract talks (68.6):** a contract that falls due is renewed (M67r-B, ruling 6), a raise
  request is answered and a rival's approach a senior or above told of is countered (juniors
  and mids are let go), each by a contract talk closed by Skip (the zone's midpoint, ADR-0023).
- **Mentoring (68.4):** each month one junior or mid without a mentor is paired with a senior
  of their skill family whose relationship the player sees is not hostile, the best label
  first (the player's view: `tst.api.careers_views`).
- **Promises (68.5):** a one-to-one, at most yearly, with each senior or above whose shown
  morale is under `TALK_MORALE`: `listen` while nothing is
  stated; once a wish is stated, a promise only where the script will keep it (a raise, or a
  mentor for a junior or mid when one is free), kept the month after it is made. Nothing else
  is promised, so no promise is ever broken.
- **Price wars (67.4):** while a rival's price war runs against one of the player's segments,
  the player meets it part way: its price at the rival's, but at most `WAR_CUT` below the
  price it held when the war began; the script's own pricing takes over when the war ends.
- **Store removals (44.5, M68):** an app a store has removed is complied with from the
  Platforms screen the month it shows as removed: the answer `Game.turn` already gives the
  removal's critical event, without waiting for the event, which can queue behind other
  critical events for many months (M46's slot) while the app stays off the store.
- **The board's requests (71.3, M77):** an independent director is welcomed, and so is waiting
  to open a region by a script that never opens one (it sets `HOME_ONLY`); any other request
  is argued once (`push_back`) and, if it stands, refused, as a script does not plan its year
  around it, so none is ever accepted and then missed.
- **Allies (67.5):** no script makes a hostile bid or a poach search (the moves 67.5 scores as
  hostile), so none needs a rule against allies (M67 decision: recorded, no change).

Everything read here is what the player sees (stated wishes, told approaches, relationship
labels, a rival's public price war), never a hidden value.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from tst.sim.errors import SimError

if TYPE_CHECKING:
    from tst.balance.game import Game
    from tst.sim.press.models import Promise

PLAYER: Final = 1
TALK_EVERY: Final = 12  # months between one-to-ones with one person
TALKS_A_MONTH: Final = 1  # one-to-ones a month
TALK_MORALE: Final = 60.0  # shown morale (0-100) under which a senior gets a one-to-one
TALK_LEVELS: Final = ("senior", "staff", "principal")  # who gets a yearly one-to-one
# whose told approaches the player counters (M71r-A, review 12 R12-28: kept as play once a
# rival's offer sits above current pay, and executives added; see contract_talks)
COUNTER_LEVELS: Final = (*TALK_LEVELS, "exec")
KEEPABLE: Final = ("raise", "mentor")  # the promises a script makes, and keeps
PAIRS_A_MONTH: Final = 1  # new mentor pairs a month
MENTOR_MARGIN: Final = 2.0  # shown mentoring skill above balance.mentoring.q_mid a mentor needs
NO_MENTORING: Final = "no_mentoring"  # a `Game.notes` key: the step makes no mentoring pair
NO_COMPLYING: Final = "no_complying"  # a `Game.notes` key: the step leaves store removals be
# a `Game.notes` key: the step only renews contracts that fall due (M71r-A, review 12 R12-31:
# 40.10's automated founder does nothing but approve proposals, so nobody's contract lapses)
RENEWALS_ONLY: Final = "renewals_only"
HOME_ONLY: Final = "home_only"  # a script that never opens a region: it can promise not to
# the labels the player sees for a pair, best first; an untracked pair reads neutral, and a
# hostile one is never paired (68.10's mentor bands: hostile hurts)
LABEL_RANK: Final = ("close", "good", "neutral", "strained")
WAR_CUT: Final = 0.10  # the largest cut below the pre-war price a script makes in a price war


def step(game: Game) -> None:
    """The month's sensible-player moves, after the script's own."""
    if game.notes.get(RENEWALS_ONLY):
        contract_talks(game, renewals_only=True)
        return
    store_removals(game)
    contract_talks(game)
    keep_promises(game)
    mentoring(game)
    one_to_ones(game)
    price_wars(game)
    board_requests(game)


# --- Store removals (44.5) ------------------------------------------------------------------


def store_removals(game: Game) -> None:
    """Comply at once with every removal of one of the group's apps (the module's docstring);
    none while `NO_COMPLYING` is noted (a tool measuring a removal left standing: m31)."""
    if game.notes.get(NO_COMPLYING):
        return
    from tst.balance.game import group_ids
    from tst.sim.platforms.actions import ComplyListing

    s = game.state
    group = group_ids(s)
    removed = sorted(
        {
            x.product_id
            for x in s.platform_listings
            if x.status == "removed"
            and (p := s.product(x.product_id)) is not None
            and p.company_id in group
        }
    )
    for product_id in removed:
        game.act(ComplyListing(game.founder_id, product_id))


# --- Contract talks (68.6) -------------------------------------------------------------------


def _talk(game: Game, params: dict[str, object]) -> bool:
    """One contract talk opened and closed by Skip; False if it cannot be held."""
    from tst.sim.negotiation import deals, engine
    from tst.sim.rng import RngFactory
    from tst.sim.wages import dated

    b = game.loaded.balance
    d = dated(game.loaded.game_data, b, game.state.turn)  # M72: the year's bands, as the game
    rng = RngFactory(game.state.save_meta.master_seed)
    skills, persona = deals.negotiator(game.state, b)
    skill = engine.skill_factor(skills, b.negotiation)
    try:
        deal = deals.deal_for(game.state, "contract", params, rng, game.balances, b, d)
    except SimError:
        return False
    neg = engine.open_negotiation(deal.ref, rng, game.state.turn, skill, persona, 0, b)
    terms = engine.skip_terms(neg, b.negotiation)
    v = _market_value(game, params)
    if not game.act(deals.agreement(deal, terms, game.founder_id, deal.ref.terms[0].base)):
        return False
    game.talks.append((game.state.turn, str(params["occasion"]), terms[0], v))
    return True


def _market_value(game: Game, params: dict[str, object]) -> int:
    """V (68.6) of the person a talk is with, before it closes (M68: the talks' fairness)."""
    from tst.sim.people.contracts import market_value

    s = game.state
    pid = params.get("person_id")
    if pid is None:
        aid = params["approach_id"]
        pid = next(a.person_id for a in s.approaches if a.id == aid)
    assert isinstance(pid, int)
    occasion = params["occasion"]
    from tst.sim.wages import dated

    b = game.loaded.balance
    d = dated(game.loaded.game_data, b, s.turn)  # M72: V at the year's market rate
    return market_value(s, pid, occasion, False, b, d)  # type: ignore[arg-type]


def contract_talks(game: Game, *, renewals_only: bool = False) -> None:
    """Renewals due, open raise requests, then told approaches (each person once a month);
    renewals alone with `renewals_only`."""
    from tst.sim.people.approaches import known
    from tst.sim.people.contracts import renewal_due

    s, b = game.state, game.loaded.balance
    staff = s.staff(PLAYER)
    done: set[int] = set()
    for e in staff:
        if renewal_due(s, e.person_id, b) and _talk(
            game, {"occasion": "renewal", "person_id": e.person_id}
        ):
            done.add(e.person_id)
    if renewals_only:
        return
    for e in game.state.staff(PLAYER):
        record = game.state.careers.record(e.person_id)
        if e.person_id in done or record is None or record.raise_asked_turn is None:
            continue
        if _talk(game, {"occasion": "raise", "person_id": e.person_id}):
            done.add(e.person_id)
            game.notes["raises_answered"] = game.notes.get("raises_answered", 0) + 1
    # M71r-A (review 12 R12-28, ruling 6): counters for key people only, as play. A rival now
    # offers above current pay (`rivals.poach.pay_premium`, playtest 7 bug 5), so a counter
    # costs that premium for good (about 1.4x market value on median); a sensible player pays
    # it for the seniors who lead units and mentor, and for its executives, and replaces a
    # junior or mid at market. Countering everyone was re-tested: M46's listed planner lost
    # its lift (0.7%, against 5.4% seniors-only) and 68.9 T5's talks drifted to 1.16x market
    # value. Executives were added once offers landed: uncountered, steady_regions lost 14 of
    # them on seed 3 (main 4) and V2 read 1.45x (band 1.0-1.4; 1.27x with them countered)
    mine = {
        e.person_id
        for e in game.state.staff(PLAYER)
        if e.status == "active" and e.level in COUNTER_LEVELS
    }
    for a in game.state.approaches:
        if a.status != "pending" or a.person_id not in mine or a.person_id in done:
            continue
        if not known(game.state, a.id):
            continue
        if _talk(game, {"occasion": "counter", "approach_id": a.id}):
            done.add(a.person_id)
            game.notes["counters"] = game.notes.get("counters", 0) + 1


# --- Mentoring (68.4) ------------------------------------------------------------------------


def _label(game: Game, x: int, y: int) -> str:
    """The relationship label the player sees for a pair; neutral while untracked."""
    from tst.sim.people.relationships import pair_key, relationship_label

    key = pair_key(x, y)
    for r in game.state.relationships_of(x):
        if r.key == key:
            return relationship_label(r.value, game.loaded.balance.relationships)
    return "neutral"


def _shown_mentoring(game: Game, person_id: int) -> float:
    """The midpoint of the mentoring range the player sees (0 when unseen)."""
    from tst.sim.people.reveal import revealed_range

    reveal = game.state.reveal(PLAYER, person_id)
    if reveal is None:
        return 0.0
    lo, hi = revealed_range(game.state.person(person_id), reveal, "mentoring")
    return (lo + hi) / 2


def best_mentor(game: Game, mentee_id: int) -> int | None:
    from tst.sim.people.mentoring import check_pair

    s, b, d = game.state, game.loaded.balance, game.loaded.game_data
    best: tuple[int, int] | None = None
    for e in s.staff(PLAYER):
        if check_pair(s, PLAYER, mentee_id, e.person_id, b, d) is not None:
            continue
        label = _label(game, mentee_id, e.person_id)
        if label not in LABEL_RANK:
            continue
        if _shown_mentoring(game, e.person_id) < b.mentoring.q_mid + MENTOR_MARGIN:
            continue  # a mentor the player cannot see teaching costs output for nothing (68.4)
        rank = (LABEL_RANK.index(label), e.person_id)
        if best is None or rank < best:
            best = rank
    return None if best is None else best[1]


def _pair(game: Game, mentee_id: int) -> bool:
    from tst.sim.people.mentoring import AssignMentor

    if game.notes.get(NO_MENTORING):
        return False  # a measurement's controlled arms (m63's target 3) pair by themselves
    mentor = best_mentor(game, mentee_id)
    if mentor is None:
        return False
    if game.act(AssignMentor(game.founder_id, mentee_id, mentor)):
        game.notes["pairs"] = game.notes.get("pairs", 0) + 1
        return True
    return False


def mentoring(game: Game) -> None:
    levels = game.loaded.balance.mentoring.mentee_levels
    made = 0
    for e in game.state.staff(PLAYER):
        if made >= PAIRS_A_MONTH:
            return
        if e.status != "active" or e.level not in levels:
            continue
        if game.state.careers.mentor_of(e.person_id) is not None:
            continue
        if _pair(game, e.person_id):
            made += 1


# --- Promises (68.5) -------------------------------------------------------------------------


def _open_promises(game: Game) -> list[Promise]:
    from tst.sim.people.careers_config import PERSON_PROMISES

    return [
        p
        for p in game.state.promises
        if p.open and p.kind in PERSON_PROMISES and p.company_id == PLAYER
    ]


def keep_promises(game: Game) -> None:
    """Every open promise the script made, kept: the raise paid, the mentor assigned."""
    from tst.sim.actions.org import GiveRaise

    for p in _open_promises(game):
        pid = p.level or 0
        e = game.state.employment_of(pid)
        if e is None:
            continue
        if p.kind == "raise" and e.salary_cents < p.baseline:
            game.act(GiveRaise(game.founder_id, pid, p.baseline))
        elif p.kind == "mentor" and game.state.careers.mentor_of(pid) is None:
            _pair(game, pid)


def _keepable(game: Game, kind: str, person_id: int) -> bool:
    if kind == "raise":  # two years of the current (annual) salary in the bank
        e = game.state.employment_of(person_id)
        return e is not None and game.cash >= e.salary_cents * 2
    if kind == "mentor":
        return best_mentor(game, person_id) is not None
    return False


def one_to_ones(game: Game) -> None:
    """Yearly one-to-ones with the senior staff: listen until a wish is stated, then promise
    what the script will keep (as m49's founder plays a talk: the engine's own moves)."""
    from tst.sim.people.person_offers import has_open_promise
    from tst.sim.rng import RngFactory
    from tst.sim.talks import engine, opening
    from tst.sim.talks.actions import outcome_action
    from tst.sim.talks.models import Move

    s, b, d = game.state, game.loaded.balance, game.loaded.game_data
    held = 0
    for e in s.staff(PLAYER):
        if held >= TALKS_A_MONTH:
            return
        if e.status != "active" or e.level not in TALK_LEVELS:
            continue
        last = game.notes.get(f"talk:{e.person_id}")
        if last is not None and game.state.turn - last < TALK_EVERY:
            continue
        if has_open_promise(game.state, e.person_id):
            continue
        morale = game.state.person_state(e.person_id).morale
        if morale is None or morale >= TALK_MORALE:
            continue  # a one-to-one for someone who looks unhappy, not a yearly round
        try:
            talk = opening.open_one_to_one(
                game.state,
                e.person_id,
                RngFactory(game.state.save_meta.master_seed),
                b,
                d,
                morale_shown=round(morale) if morale is not None else None,
            )
        except SimError:
            continue
        record = game.state.careers.record(e.person_id)
        stated = record is not None and bool(record.stated)
        offer = talk.offer
        promise = (
            stated
            and offer is not None
            and offer.kind in KEEPABLE
            and _keepable(game, offer.kind, e.person_id)
        )
        moves = ("promise",) if promise else ("listen",)
        while talk.status == "open":
            talk = engine.play(talk, tuple(Move(m) for m in moves), b.talks)
        action = outcome_action(
            talk, game.founder_id, e.salary_cents, b.talks.one_to_one.raise_share
        )
        game.notes[f"talk:{e.person_id}"] = game.state.turn
        held += 1
        if game.act(action) and promise:
            game.notes["promises"] = game.notes.get("promises", 0) + 1


# --- Price wars (67.4) -----------------------------------------------------------------------


def price_wars(game: Game) -> None:
    """Meet a rival's running price war part way (see the module's docstring)."""
    from tst.balance.game import group_ids
    from tst.sim.actions.products import SetPrice

    s = game.state
    if not s.rival_strategy.wars:
        return
    group = group_ids(s)
    wars = [w for w in s.rival_strategy.wars if w.end_turn >= s.turn and w.target_id in group]
    if not wars:
        return
    for w in wars:
        seg_key = f"war:{w.company_id}:{w.start_turn}"
        for product in s.company_products(w.target_id):
            if product.status != "live":
                continue
            mine = s.product_segment(product.id, w.segment)
            theirs = s.product_segment(w.product_id, w.segment)
            if mine is None or theirs is None or not mine.price_cents or not theirs.price_cents:
                continue
            rival_product = game.state.product(w.product_id)
            if rival_product is None or rival_product.category != product.category:
                continue
            key = f"{seg_key}:{product.id}"
            before = game.notes.setdefault(key, mine.price_cents)
            floor = math.ceil(before * (1 - WAR_CUT))
            price = max(floor, min(before, theirs.price_cents))
            if price != mine.price_cents and game.act(
                SetPrice(game.founder_id, product.id, w.segment, price)
            ):
                game.notes["war_answers"] = game.notes.get("war_answers", 0) + 1


# --- The board's requests (71.3) ------------------------------------------------------------


def board_requests(game: Game) -> None:
    """Answer the board the month it asks (the module's docstring)."""
    from tst.sim.finance.board_requests import AnswerBoardRequest
    from tst.sim.finance.board_year import board_of

    def open_now() -> str | None:
        r = game.state.board_room.open_request(board_of(game.state, PLAYER))
        return r.kind if r is not None else None

    kind = open_now()
    if kind is None:
        return
    me = game.founder_id
    if kind == "independent" or (kind == "delay_region" and game.notes.get(HOME_ONLY)):
        game.act(AnswerBoardRequest(me, "accept"))
        return
    game.act(AnswerBoardRequest(me, "negotiate", "push_back"))
    if open_now() is not None:
        game.act(AnswerBoardRequest(me, "refuse"))
