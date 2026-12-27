"""M76 sub-task 5 (formulas.md 70.4): a product ready to launch and a delegate at risk are What
next items, the first said once in the inbox; and what What next never says about them."""

from __future__ import annotations

from dataclasses import replace

from tests.helpers import with_product
from tests.unit.test_m76_silence import LOADED, RICH, B, company, resign
from tst.sim.automation import succession
from tst.sim.automation.models import Deputy
from tst.sim.people.careers import ApproachNote
from tst.sim.rivals.models import PoachApproach
from tst.sim.state import GameState, with_person_state
from tst.sim.state import with_product as put_product
from tst.sim.whatnext import Item, what_next

DATA = LOADED.game_data


def _items(state: GameState, key: str) -> list[Item]:
    return [i for i in what_next(state, RICH, B, DATA) if i.key == key]


def _building(quality: float, *, price: int | None = 4_000) -> GameState:
    return with_product(
        company(),
        name="Ledger",
        status="in_development",
        quality=quality,
        feature_points=500.0,
        prices={"smb": price},
    )


def test_a_product_whose_gates_are_met_is_said_once_and_stays_in_what_next() -> None:
    """Playtest 8: Holiday ran two years past a product that was ready to launch."""
    assert _items(_building(5.0), "launch_ready") == []
    ready = _building(80.0)
    (item,) = _items(ready, "launch_ready")
    (product,) = ready.company_products(1)
    assert "Ledger is ready to launch" in item.text
    assert (item.link_kind, item.link_id) == ("product", product.id)
    said, logs = succession.launches(ready, B, DATA)
    assert [(i.template, i.link_id) for i in logs] == [("launch_ready", product.id)]
    again, logs = succession.launches(said, B, DATA)
    assert logs == [] and _items(again, "launch_ready") == [item]
    launched = put_product(said, replace(product, status="live", launched_turn=0))
    after, logs = succession.launches(launched, B, DATA)
    assert (after.succession.notices, logs) == ((), []) and _items(after, "launch_ready") == []


def test_only_the_price_missing_is_said_too() -> None:
    (item,) = _items(_building(80.0, price=None), "launch_ready")
    assert item.text == "Ledger is ready to launch: it only needs a price."


def _unhappy(state: GameState, person_id: int, morale: float) -> GameState:
    return with_person_state(state, replace(state.person_state(person_id), morale=morale))


def test_a_delegate_with_low_morale_is_at_risk_and_said_once() -> None:
    state = company()
    assert _items(_unhappy(state, 2, B.succession.at_risk_morale), "delegate_at_risk") == []
    low = _unhappy(state, 2, B.succession.at_risk_morale - 1)
    (item,) = _items(low, "delegate_at_risk")
    assert "who runs Hiring, is unhappy: name a deputy for it" in item.text
    assert (item.link_kind, item.link_id) == ("person", 2)
    assert all(i.link_id != 2 for i in _items(low, "morale"))
    assert _items(resign(low, 2), "delegate_at_risk") == []  # already leaving: "no_owner"
    named = succession.set_deputy(low, Deputy(1, "hiring", 3, "named", 0), B)
    assert "name a deputy" in _items(named, "delegate_at_risk")[0].text  # 3 could not run it


def test_a_rivals_approach_counts_only_once_the_player_was_told() -> None:
    state = company()
    approach = PoachApproach(id=1, person_id=2, rival_id=2, offer_cents=20_000_000, made_turn=0)
    told = replace(state, approaches=(approach,))
    careers = replace(state.careers, notes=(ApproachNote(1, told=False),))
    hidden = told.evolve(careers=careers)
    assert _items(hidden, "delegate_at_risk") == []
    (item,) = _items(told, "delegate_at_risk")
    assert "has a rival's offer" in item.text


def test_proposed_deputies_wait_in_one_line() -> None:
    state = succession.set_deputy(company(), Deputy(1, "hiring", 2, "proposed", 0), B)
    (item,) = _items(state, "deputies_proposed")
    assert item.text == "A deputy is proposed for Hiring: agree, or name your own."


def test_rivals_offers_never_push_an_area_without_an_owner_off_the_list() -> None:
    """Found by 70.6's run: five approaches in a month filled What next's five lines."""
    from tst.sim.whatnext import MAX_ITEMS

    state = company(staff=8, level="senior")
    offers = tuple(
        PoachApproach(id=i, person_id=20 + i, rival_id=2, offer_cents=10**7, made_turn=0)
        for i in range(1, 8)
    )
    state = replace(resign(state, 2), approaches=offers)
    items = what_next(state, RICH, B, DATA)
    assert len(items) == MAX_ITEMS
    assert [i.key for i in items].count("no_owner") == 1
    assert [i.key for i in items].count("offer") == MAX_ITEMS - 1
