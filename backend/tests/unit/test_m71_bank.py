"""M71 sub-task 5 (review 12 item 16; playtest 7 bug 15): "pt-bank › Financial services › Apply
for a charter, then Use a partner bank: HTTP 400 'the company already has a bank or a partner
there'", though Bank offers a partner "while one is decided". A partner now runs while the
charter is decided and ends when it comes, as one taken before applying does."""

from __future__ import annotations

from dataclasses import replace

import pytest

import tst.sim.actions  # noqa: F401
from tests.helpers import fresh_game
from tests.unit.test_m54_banks import NA, PLAYER, banking_line
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.errors import FinservRuleError
from tst.sim.finserv import phase
from tst.sim.finserv.actions import ApplyCharter, PartnerBank, apply_finserv
from tst.sim.ledger import CASH, USD
from tst.sim.rng import RngFactory


def test_a_partner_while_the_charter_is_decided(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    start = ym_to_turn(2019, 1)
    state = banking_line(replace(fresh_game(loaded), turn=start), 100_000.0, 5_000.0)
    founder = state.founder_of(PLAYER).id  # type: ignore[union-attr]
    cash = {(PLAYER, CASH, USD): 10**12}
    state = apply_finserv(state, ApplyCharter(founder, NA), cash, b, d).state
    state = apply_finserv(state, PartnerBank(founder, NA), cash, b, d).state
    assert [x.status for x in state.finserv.banks] == ["partner", "applying"]
    bank_in = state.finserv.bank_in(PLAYER, NA)
    assert bank_in is not None and bank_in.status == "partner"  # the line sells through it
    with pytest.raises(FinservRuleError, match="already has a bank or a partner"):
        apply_finserv(state, PartnerBank(founder, NA), cash, b, d)  # one partner
    charter = state.finserv.banks[1].charter_turn
    assert charter is not None
    rng = RngFactory(3)
    for turn in range(start, charter + 1):
        state, _, _ = phase.after_sales(replace(state, turn=turn), rng, b, d)
    assert [x.status for x in state.finserv.banks] == ["chartered"]  # the partner ended
