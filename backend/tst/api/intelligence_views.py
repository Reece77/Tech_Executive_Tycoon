"""Rival Intelligence views (M62, docs/formulas.md 67.6). Reads observed inputs only: moves,
statements, prices, the player's staff and observed relation events; the stored archetype and
relation scores are never read here (the paired-state test)."""

from __future__ import annotations

from tst.api.rival_views import move_out
from tst.api.schemas.intelligence import (
    IntelligenceOut,
    IntelRivalOut,
    RivalStatementOut,
    StrategyOut,
)
from tst.loader import LoadedData
from tst.sim.calendar import format_turn
from tst.sim.people.approaches import visible_moves
from tst.sim.press.names import rival_ceo_name
from tst.sim.rivals.models import RivalMove
from tst.sim.rivals.setup import main_category
from tst.sim.rivals.strategy.archetypes import eligible
from tst.sim.rivals.strategy.guess import analyst_skill, guess, observed_index
from tst.sim.rivals.strategy.ledger import observed_score, stance
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

RECENT_MOVES = 6  # tunable-exempt: moves shown per rival
RECENT_STATEMENTS = 3  # tunable-exempt: statements shown per rival
EVENT_WORDS = {
    "hostile_bid": "a hostile bid",
    "poaching": "poaching",
    "price_war": "a price war",
    "joint_venture": "a joint venture",
    "supply_deal": "a supply deal",
    "licence": "a licence",
}


def intelligence_out(state: GameState, data: LoadedData) -> IntelligenceOut:
    # M67r-B (review 11 item 1): an approach the person did not tell of is no observed move:
    # the moves, the guess and its index all read the moves the player has seen (68.7)
    state = state.evolve(rival_moves=tuple(visible_moves(state, state.rival_moves)))
    b, gd = data.balance, data.game_data
    gb = b.strategy.guess
    rng = RngFactory(state.save_meta.master_seed)
    index = observed_index(state, gb.window)
    skill = analyst_skill(state, b)
    by_company: dict[int, list[RivalMove]] = {}
    for m in state.rival_moves:
        by_company.setdefault(m.company_id, []).append(m)
    said: dict[int, list[RivalStatementOut]] = {}
    for st in sorted(state.statements, key=lambda s: -s.id):
        row = said.setdefault(st.rival_id, [])
        if len(row) < RECENT_STATEMENTS:
            row.append(
                RivalStatementOut(
                    turn=st.turn,
                    date_label=format_turn(st.turn),
                    speaker=rival_ceo_name(state, st.rival_id) or state.company(st.rival_id).name,
                    text=st.text,
                )
            )
    events = state.rival_strategy.events
    player = state.player.id
    labels: dict[str, str] = (
        {str(k): a.label for k, a in gd.rivals.archetypes.items()} if gd.rivals else {}
    )
    rows = []
    for company in sorted(state.rivals(), key=lambda c: c.name):
        if not eligible(company):
            continue
        g = guess(state, company, rng, b, gd, index.get(company.id, {}), skill)
        mine = [e for e in events if {e.actor_id, e.other_id} == {player, company.id}]
        value = observed_score(tuple(mine), player, company.id, state.turn, b)
        core = main_category(state, company.id)
        moves = sorted(by_company.get(company.id, []), key=lambda m: (-m.turn, -m.id))
        rows.append(
            IntelRivalOut(
                company_id=company.id,
                name=company.name,
                category_label=gd.category(core).label if core is not None else None,
                is_startup=company.is_startup,
                guess=g.archetype,
                guess_label=labels.get(g.archetype) if g.archetype else None,
                confidence=g.confidence,
                moves_read=g.moves,
                stance=stance(value, b),
                stance_events=[
                    f"{format_turn(e.turn)}: {EVENT_WORDS[e.kind]}"
                    f" ({'yours' if e.actor_id == player else 'theirs'})"
                    for e in sorted(mine, key=lambda e: -e.turn)
                ],
                recent_moves=[move_out(m) for m in moves[:RECENT_MOVES]],
                statements=said.get(company.id, []),
            )
        )
    return IntelligenceOut(
        analysts=min(gb.analysts, len(state.staff(player))),
        window_months=gb.window,
        strategies=[StrategyOut(key=k, label=v) for k, v in labels.items()],
        rivals=rows,
    )
