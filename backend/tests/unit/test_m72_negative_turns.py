"""M72 sub-task 4 (review 12 item 24): negative turns (months before January 2010, ADR-0024) are
ordinary months in every system. Each test reproduces a bug found in review 12 or playtest 7
before its fix (ruling 8)."""

from __future__ import annotations

import importlib
from dataclasses import replace

from tests.medical_helpers import PID, medical_state
from tests.pharma_helpers import marketed
from tst.loader import LoadedData
from tst.sim.calendar import turn_to_ym, ym_to_turn
from tst.sim.medical import data as md
from tst.sim.medical import studies
from tst.sim.pharma import demand


def test_a_medical_study_can_start_before_december_2009(loaded: LoadedData) -> None:
    """R12-15: `redesign_until` -1 ("never failed") read as "being redesigned" in every month
    before December 2009, so a 2008 game waited two years and a 1995 game fifteen."""
    d = loaded.game_data
    for turn in (ym_to_turn(1996, 6), ym_to_turn(2008, 3), -2):
        state = medical_state(loaded, category="implantables", use="cardiac_rhythm", turn=turn)
        product = state.product(PID)
        assert product is not None
        state, _ = studies.start(state, product, "pivotal", 241, d)
        assert state.med_studies[-1].start_turn == turn


def test_a_failed_study_still_blocks_redesign_until_its_month(loaded: LoadedData) -> None:
    d = loaded.game_data
    turn = ym_to_turn(2001, 1)
    state = medical_state(loaded, category="implantables", use="cardiac_rhythm", turn=turn)
    design = md.design_of(state, PID)
    assert design is not None
    blocked = replace(state, med_designs=(replace(design, redesign_until=turn + 3),))
    product = blocked.product(PID)
    assert product is not None
    try:
        studies.start(blocked, product, "pivotal", 241, d)
    except Exception as err:  # the domain error's text is the check
        assert "redesigned" in str(err)
    else:
        raise AssertionError("a redesign month still refuses a new study")


def test_a_recall_ending_at_turn_minus_one_stops_shipments(loaded: LoadedData) -> None:
    """R12-37: a recall at turn -3 with a 2-month block sets `blocked_until` -1, the old "never
    recalled" value, so the drug kept shipping."""
    b, d = loaded.balance, loaded.game_data
    state = marketed(loaded, turn=-3)
    drug = state.pharma_drugs[0]
    shipping = demand.month(state, b, d)[2].revenue.get(state.player.id, 0)
    assert shipping > 0
    blocked = replace(state, pharma_drugs=(replace(drug, blocked_until=-1),))
    assert demand.month(blocked, b, d)[2].revenue.get(state.player.id, 0) == 0


def test_products_show_the_feature_score_of_the_month_played(loaded: LoadedData) -> None:
    """R12-16: before 2010 the Products screen, the rival profile and the launch check used
    January 2010's F_exp (`max(turn - 1, 0)`), while demand used the month played: a 1995 game's
    Sitecraft at month -166 showed 38.8 where the engine priced 100."""
    from tst.balance import m50
    from tst.sim.products.phases import shown_turn

    game = m50.start(1, 1995)
    assert shown_turn(game.state) == -180  # the world's first month: nothing played yet
    assert shown_turn(replace(game.state, turn=-166)) == -167
    assert shown_turn(replace(m50.start(1, 2010).state, turn=0)) == 0


def test_the_power_screen_labels_months_before_2010(loaded: LoadedData) -> None:
    """R12-17: the Power screen printed "undefined 2009" for a PPA quote in a 2008 game (the front
    end's `turnLabel` did `MONTHS[turn % 12]`, undefined for a negative turn). The API now sends
    each month's label from `tst.sim.calendar.format_turn`."""
    from tst.balance import m50  # first: tst.api.power_views needs tst.sim.actions loaded
    from tst.sim.calendar import format_turn

    ppa_quote_out = importlib.import_module("tst.api.power_views").ppa_quote_out

    state = replace(m50.start(1, 2008).state, turn=ym_to_turn(2009, 1))
    q = ppa_quote_out(state, loaded, "north_america", "nextera", 500.0, 10)
    assert q.start_turn < 0
    assert q.start_label == format_turn(q.start_turn) and q.start_label.endswith("2009")
    assert q.end_label == format_turn(q.end_turn) and "undefined" not in q.start_label


def _same(a: object, b: object) -> bool:
    import numpy as np

    return bool(np.array_equal(a, b))  # type: ignore[arg-type]


def test_negative_turns_never_meet_a_people_gen_stream() -> None:
    """R12-32: numpy packs each spawn-key part into 32-bit words with no length marker, and
    ADR-0024 entered turn -t as 2**32 + t (words [t, 1]; 1 is people_gen's id), so
    stream(-t, X, *k) was people_gen's stream(t, id(X), *k), bit for bit; likewise
    stream(t, X, -k) was stream(t, X, k, 1)."""
    from tst.sim.rng import TABLE, RngFactory

    rng = RngFactory(7)
    for t in (5, 60, 150, 179):
        for name in ("market", "rivals", "finance", "entrants"):
            neg = rng.stream(-t, name, 3).random(4)
            pos = rng.stream(t, "people_gen", TABLE.ids[name], 3).random(4)
            assert not _same(neg, pos), (t, name)
        signed, unsigned = rng.stream(t, "market", -4), rng.stream(t, "market", 4, 1)
        assert not _same(signed.random(4), unsigned.random(4))


def test_a_2010_games_streams_are_unchanged() -> None:
    import numpy as np

    from tst.sim.rng import TABLE, RngFactory

    for turn, key in ((0, (5,)), (359, (2, 9)), (12, ())):
        seq = np.random.SeedSequence(entropy=42, spawn_key=(turn, TABLE.ids["hiring"], *key))
        expected = RngFactory(42).generator_type(np.random.PCG64(seq)).random(3)
        assert _same(RngFactory(42).stream(turn, "hiring", *key).random(3), expected)


def test_entrants_are_keyed_by_name(loaded: LoadedData) -> None:
    """B14: an entrant's stored rival_key (its streams' key) was its position in entrants.yaml,
    so inserting a row moved every later entrant's draws. From M72 it is its name's text key; a
    save from before M72 keeps the position it stored, and both name the same entrant."""
    from tst.balance import m50
    from tst.sim.mna.valuation import listed_from
    from tst.sim.rivals.models import ENTRANT_KEY, entrant_of
    from tst.sim.rng import text_key

    d = loaded.game_data
    game = m50.start(1, 2008)
    for _ in range(11):  # Airbnb (August 2008) and Groupon (November 2008) are founded
        game.turn()
    founded = [c for c in game.state.companies if c.rival_key[:1] == (ENTRANT_KEY,)]
    assert {c.name for c in founded} >= {"Airbnb", "Groupon"}
    for c in founded:
        assert c.rival_key == (ENTRANT_KEY, text_key(c.name))
        spec = entrant_of(c.rival_key, d)
        assert spec is not None and spec.name == c.name
        assert listed_from(c, d) == spec.listed_from
        old = replace(c, rival_key=(ENTRANT_KEY, d.entrants.index(spec)))  # a pre-M72 save
        assert entrant_of(old.rival_key, d) == spec and listed_from(old, d) == spec.listed_from


def test_the_determinism_job_plays_the_early_starts_and_past_2030() -> None:
    """Sub-task 5 (item 25): tools/platform_digests.py's M72 runs end where the brief says: a
    1995 and a 2000 start through December 2003, and a 2010 game through January 2031."""
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[3] / "tools" / "platform_digests.py"
    spec = importlib.util.spec_from_file_location("tst_platform_digests", path)
    assert spec is not None and spec.loader is not None
    digests = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(digests)
    last = {name: turn_to_ym(until - 1) for name, (_, until, _) in digests.EARLY_JOBS.items()}
    assert last == {"start_1995": (2003, 12), "start_2000": (2003, 12), "past_2030": (2031, 1)}
    starts = {name: year for name, (year, _, _) in digests.EARLY_JOBS.items()}
    assert starts == {"start_1995": 1995, "start_2000": 2000, "past_2030": 2010}
