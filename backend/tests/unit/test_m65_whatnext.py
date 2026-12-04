"""M65: What next's lines for v3-v6 systems, each drawn from the player's visible state."""

from __future__ import annotations

from dataclasses import replace

import tst.sim.actions  # noqa: F401  # loads before tst.sim.fx.cfo, as the API does (see Follow-ups)
from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.fabs.models import Fab
from tst.sim.facilities.models import Facility
from tst.sim.family.models import Family
from tst.sim.power.models import GridOutage
from tst.sim.regulation.models import Case, DesignationWarning
from tst.sim.state import GameState
from tst.sim.telecom.models import SpectrumLicence
from tst.sim.whatnext import system_items, what_next


def _keys(state: GameState, loaded: LoadedData) -> list[str]:
    return [i.key for i in system_items(state, loaded.balance, loaded.game_data)]


def test_a_new_game_has_no_system_lines(loaded: LoadedData) -> None:
    assert _keys(fresh_game(loaded), loaded) == []


def test_regulation_case_before_warning(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    cid = state.player.id
    warned = state.evolve(designation_warnings=(DesignationWarning("dma", cid, state.turn),))
    assert _keys(warned, loaded) == ["regulation_warning"]
    item = system_items(warned, loaded.balance, loaded.game_data)[0]
    assert "Digital Markets Act" in item.text and item.link_key == "regulation"
    # a warning more than a year old has lapsed
    old = state.evolve(designation_warnings=(DesignationWarning("dma", cid, state.turn - 12),))
    assert _keys(old, loaded) == []
    case = Case(
        id=1, regulator="eu_commission", company_id=cid, conduct="fees", market="b2b_saas",
        opened_turn=state.turn, stage="inquiry", stage_turn=state.turn, due_turn=state.turn + 9,
    )  # fmt: skip
    both = warned.evolve(reg_cases=(case,))
    assert _keys(both, loaded) == ["regulation_case"]
    assert "European Commission" in system_items(both, loaded.balance, loaded.game_data)[0].text


def test_fab_waiting_for_tools(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    cid = state.player.id
    fab = Fab(facility_id=1, company_id=cid, node="7nm", estimate_cents=1, build_months=1, tools=4)
    assert _keys(state.evolve(fabs=(fab,)), loaded) == ["fab_tools"]
    assert _keys(state.evolve(fabs=(replace(fab, tools_turn=state.turn),)), loaded) == []


def test_grid_outage_at_an_uncovered_site(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    site = Facility(
        id=1, company_id=state.player.id, kind="data_centre", region="europe", capacity=1,
        on_time=0, ordered_turn=0, ready_turn=0, late_turn=0, capex_cents=1, input_index=1.0,
        status="live",
    )  # fmt: skip
    out = state.evolve(facilities=(site,), grid_outages=(GridOutage(state.turn - 1, "europe"),))
    assert _keys(out, loaded) == ["power_outage"]
    assert "Europe" in system_items(out, loaded.balance, loaded.game_data)[0].text
    elsewhere = state.evolve(facilities=(site,), grid_outages=(GridOutage(state.turn - 1, "x"),))
    assert _keys(elsewhere, loaded) == []


def test_idle_spectrum(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    lic = SpectrumLicence(
        id=1, company_id=state.player.id, region="europe", area="all", band="mid", mhz=20.0,
        auction_id=1, paid_cents=1, turn=0, expires_turn=240,
    )  # fmt: skip
    telecom = replace(state.telecom, licences=(lic,))
    assert _keys(state.evolve(telecom=telecom), loaded) == ["telecom_idle"]


def test_family_strain(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    fb = loaded.balance.family
    fam = Family(id=1, setting="married", head_id=1, created_turn=0,
                 partner_since=0, relationship=fb.strain_below + 5)  # fmt: skip
    assert _keys(state.evolve(family=fam), loaded) == []
    low = replace(fam, relationship=fb.strain_below - 5)
    assert _keys(state.evolve(family=low), loaded) == ["family_strain"]
    assert _keys(state.evolve(family=replace(low, succession_open="choice")), loaded) == [
        "family_succession"
    ]


def test_system_lines_reach_what_next(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    warned = state.evolve(
        designation_warnings=(DesignationWarning("dma", state.player.id, state.turn),)
    )
    items = what_next(warned, 10**12, loaded.balance, loaded.game_data)
    assert any(i.key == "regulation_warning" and i.link_kind == "screen" for i in items)
