"""M71 sub-task 6: search (playtest 7 card 2, review 12 #20 and A57).

Results read "Rival · Rival"; a rival's product ("Zoho CRM") found nothing; an event's link to a
retired product opened a page that refuses it.
"""

from __future__ import annotations

from dataclasses import replace

import tst.sim.actions  # noqa: F401  (import order: the actions package first)
from tests.helpers import fresh_game
from tst.api.event_links import event_links
from tst.api.routers.onboarding import palette
from tst.api.routers.search import index, search
from tst.loader import LoadedData
from tst.sim.events.models import GameEvent


def test_a_rival_is_labelled_once(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    rivals = [e for e in palette(state, loaded) if e.kind == "rival"]
    assert rivals
    assert all(e.detail != "Rival" for e in rivals), "the kind is shown once, by the palette"


def test_a_rivals_product_is_found_by_name(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    me = state.player.id
    theirs = next(p for p in state.products if p.company_id != me and p.status != "retired")
    owner = state.company(theirs.company_id)
    hits = search(index(state, loaded), theirs.name)
    hit = next(h for h in hits if h.kind == "rival_product" and h.id == theirs.id)
    assert hit.path == f"competitors/{owner.id}"
    assert owner.name in hit.detail
    # and the rival itself names what it sells
    rival = next(e for e in palette(state, loaded) if e.kind == "rival" and e.id == owner.id)
    assert loaded.game_data.category(theirs.category).label in rival.detail


def test_an_event_link_to_a_retired_product_opens_its_history(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    me = state.player.id
    event = GameEvent(1, me, state.turn, "x", "products", "minor", "t", 0.5, product_id=999)
    links = [link.path for link in event_links(state, event, loaded)]
    assert "history/timeline?product=999" in links  # gone from the state: retired
    assert "products/999" not in links
    theirs = next(p for p in state.products if p.company_id != me)
    links = [link.path for link in event_links(state, replace(event, product_id=theirs.id), loaded)]
    assert f"competitors/{theirs.company_id}" in links
