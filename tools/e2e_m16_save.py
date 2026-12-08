"""Create saves for the M16 Playwright flows and tests (an e2e fixture tool). Never used by the
game.

- `eligible <save dir> <name>`: M13's listed Kestrel (tools/e2e_m13_save.py) that has kept two
  rival startups as brands through the real closing path (settle, then the brand closing):
  eligible to form a holding company (formulas.md 31.2).
- `formed <save dir> <name>`: the same with the holding company formed and a month played
  (its events answered with their first choice).
- `advance <save dir> <name>`: play a month of an existing save and answer its events.
- `complaint <save dir> <name>`: `formed`, then 30% of a brand sold and that brand supplying
  the operating company's compute at cost (20% under market, at its minorities' expense)
  until the minority complaint (31.6) is open, unanswered.

Usage: uv run --project backend python tools/e2e_m16_save.py <mode> <save dir> <name>
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

from tst.config import Settings
from tst.db.mappers import entry_to_row
from tst.db.repository import (
    ledger_balances,
    load_state,
    open_session,
    run_action,
    run_turn,
    save_path,
)
from tst.db.state_io import sync_state
from tst.loader import LoadedData, load_all
from tst.sim.group.holding import FormHolding
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry, apply_entries
from tst.sim.mna import deals as mna_deals
from tst.sim.mna import integration
from tst.sim.mna.closing import settle
from tst.sim.mna.models import Deal
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_acquisition

FOUNDER = 1  # the founder's person id in every new save
BRANDS = 2
QUARTERS = 4  # at most this many quarters played waiting for BRANDS startups
PREMIUM = 1.2  # a brand's price: its book equity x this (goodwill the rest)


def _state(path: Path) -> GameState:
    with open_session(path) as session:
        return load_state(session)


def _candidates(state: GameState, data: LoadedData) -> list[int]:
    """Rival startups still in business with no parent, smallest first by staff, then id."""
    alive = [
        c
        for c in state.rivals()
        if c.is_startup and c.parent_id is None and state.company_products(c.id)
    ]
    return [c.id for c in sorted(alive, key=lambda c: (len(state.staff(c.id)), c.id))]


def keep_brand(path: Path, data: LoadedData, target: int) -> None:
    """Buy `target` for cash at its book equity x PREMIUM and keep it as a brand, through
    the closing path (28.3, 28.5): the player's books post the price, 1810 and goodwill."""
    with open_session(path) as session, session.begin():
        before = load_state(session)
        balances = ledger_balances(session)
        book = sum(v for _, v in mna_deals.net_assets(balances, target, data.game_data))
        price = max(round(max(book, 0) * PREMIUM), 1_000_000_00)
        top_up = LedgerEntry.transfer(
            turn=before.turn,
            entity_id=1,
            memo="E2E funding for an acquisition",
            debit=CASH,
            credit=COMMON_EQUITY,
            amount=price,
        )
        balances = apply_entries(balances, [top_up])
        deal_id, ids = before.next_ids.take("deal")
        deal = Deal(
            id=deal_id,
            acquirer_id=1,
            target_id=target,
            price_cents=price,
            cash_share=1.0,
            made_turn=before.turn,
            status="closed",
            resolved_turn=before.turn,
            mode="brand",
        )
        state, posted, acquisition = settle(
            replace(before, next_ids=ids), deal, (), balances, data.balance, data.game_data
        )
        state, acquisition, more, _ = integration.after_closing(
            state,
            acquisition,
            RngFactory(before.save_meta.master_seed),
            apply_entries(balances, posted),
            data.balance,
            data.game_data,
        )
        state = with_acquisition(state, acquisition)
        for entry in (top_up, *posted, *more):
            session.add(entry_to_row(entry))
        sync_state(session, before, state)


def eligible(save_dir: Path, name: str, data: LoadedData) -> Path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from e2e_m13_save import eligible as listed_eligible
    from e2e_m13_save import play_chain

    path = listed_eligible(save_dir, name, data)
    play_chain(path, data)
    state = _state(path)
    # M67r-A: whole quarters until BRANDS rival startups are in business (the founding stream's
    # stable keys found one by July 2010 on this seed, a second by October; it was two by July)
    for _ in range(QUARTERS):
        if len(_candidates(state, data)) >= BRANDS:
            break
        for _ in range(3):
            _answer(path, data)
            run_turn(path, data)
        _answer(path, data)
        state = _state(path)
    for target in _candidates(state, data)[:BRANDS]:
        keep_brand(path, data, target)
    return path


def _answer(path: Path, data: LoadedData) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from e2e_m13_save import answer_open

    answer_open(path, data)


def formed(save_dir: Path, name: str, data: LoadedData) -> Path:
    path = eligible(save_dir, name, data)
    _answer(path, data)
    run_action(path, data, FormHolding(FOUNDER))
    run_turn(path, data)
    _answer(path, data)
    return path


def advance(save_dir: Path, name: str, data: LoadedData) -> Path:
    path = save_path(save_dir, name)
    _answer(path, data)
    run_turn(path, data)
    _answer(path, data)
    return path


def complaint(save_dir: Path, name: str, data: LoadedData) -> Path:
    from tst.sim.group.capital import SellStake
    from tst.sim.group.transfer import COMPLAINT_TEMPLATE, SetTransferPrice
    from tst.sim.state import group_companies, listed_id

    path = formed(save_dir, name, data)
    state = _state(path)
    seller = next(c.id for c in group_companies(state, listed_id(state))[1:] if c.id != 1)
    buyer = 1  # the operating company buys compute every month
    run_action(path, data, SellStake(FOUNDER, seller, 3_000))
    run_action(path, data, SetTransferPrice(FOUNDER, seller, buyer, "compute", "cost"))
    for _ in range(12):
        run_turn(path, data)
        state = _state(path)
        if any(e.template_id == COMPLAINT_TEMPLATE for e in state.open_events(state.player.id)):
            return path
        _answer(path, data)
    raise SystemExit("the complaint did not come")


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 2
    mode, save_dir, name = argv[0], Path(argv[1]), argv[2]
    data = load_all(Settings().data_dir)
    modes = {"eligible": eligible, "formed": formed, "advance": advance, "complaint": complaint}
    if mode not in modes:
        print(__doc__)
        return 2
    path = modes[mode](save_dir, name, data)
    print(path)
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    raise SystemExit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv[1:])))
