"""M56 sub-task 2 (SC-3; sim-core SC-0002): TST's stream table is sim-core's, built from TST's
own rows with `board` as the alias of core `governance` and `legacy_reserved`, and every name
draws exactly what TST's own factory drew. The recorded digests are sim-core's corpus for TST
(tests/fixtures/m56_simcore_tst_streams.json, copied unchanged from sim-core v0.3.0); `media`
(76, M55) came after that recording, so its digest was taken from `main` at 14d9565 with TST's
own factory before M56 changed it."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from simcore.kernel.rng import CORE_STREAMS, GAME_DEFINED_IDS
from simcore.kernel.rng import RngFactory as CoreFactory

from tst.sim.rng import OWN_ROWS, STREAM_IDS, TABLE, RngFactory

SPEC = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "m56_simcore_tst_streams.json").read_text(
        encoding="utf-8"
    )
)["tst"]
MEDIA_DIGEST = "ef0d357530cedbb1534412e45acfef4c5e12e3f9c425b278528cdf75cf72a701"


def _digest(factory: type, name: str) -> str:
    h = hashlib.sha256()
    for seed in (0, 42, 2**64 - 1):
        rng = factory(seed, TABLE)
        for turn in SPEC["turns"]:
            for key in SPEC["keys"]:
                g = rng.stream(turn, name, *key)
                h.update(
                    g.integers(0, 2**63, size=3, dtype="int64").tobytes()
                    + float.hex(float(g.random())).encode()
                )
    return h.hexdigest()


def test_own_rows_are_the_recorded_ones_plus_media() -> None:
    # M62 appended `strategy` (77), `strategy_review` (79) and `strategy_guess` (80), drawn only
    # by tst/sim/rivals/strategy/ (tests/unit/test_m62_reactions.py and test_m62_guess.py); M63
    # appended `careers` (78), drawn only by M63 (tests/unit/test_m63_careers.py pins it)
    m62 = {"strategy": 77, "strategy_review": 79, "strategy_guess": 80}
    # M70 appended `talent` (81), drawn only by M70 (tests/unit/test_m70_scouts.py pins it)
    assert dict(OWN_ROWS) == {**SPEC["streams"], "media": 76, "careers": 78, **m62, "talent": 81}
    assert SPEC["aliases"] == {"board": "governance"} and SPEC["legacy_reserved"] is True


def test_legacy_ids_stay_tsts() -> None:
    legacy = {name: sid for name, sid in OWN_ROWS.items() if sid in GAME_DEFINED_IDS}
    assert legacy == {"market": 4, "rivals": 5, "product_dev": 15, "finance": 16, "rival_spawn": 18}


def test_core_names_keep_tsts_ids() -> None:
    for name, sid in STREAM_IDS.items():
        assert TABLE.id_of(name) == sid
        if name in CORE_STREAMS:
            assert CORE_STREAMS[name] == sid
    assert STREAM_IDS["board"] == CORE_STREAMS["governance"] == 17
    assert "governance" not in STREAM_IDS  # sim-core's name for 17; TST says board


@pytest.mark.parametrize("name", sorted(SPEC["draws"]))
def test_every_recorded_stream_draws_as_recorded(name: str) -> None:
    assert _digest(RngFactory, name) == SPEC["draws"][name]


def test_media_draws_as_before_m56() -> None:
    assert _digest(RngFactory, "media") == MEDIA_DIGEST


def test_tsts_factory_is_simcores_on_tsts_table() -> None:
    assert isinstance(RngFactory(7), CoreFactory)
    assert RngFactory(7).table is TABLE
