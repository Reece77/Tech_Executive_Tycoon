"""M56 sub-task 2 (SC-3; sim-core SC-0002): TST's stream table is sim-core's, built from TST's
own rows with `board` as the alias of core `governance` and `legacy_reserved`, and every name
draws exactly what TST's own factory drew. The recorded digests are sim-core's corpus for TST
(tests/fixtures/m56_simcore_tst_streams.json, copied unchanged from sim-core v0.3.0); `media`
(76, M55) came after that recording, so its digest was taken from `main` at 14d9565 with TST's
own factory before M56 changed it."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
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


def _core(seed: int, table: object) -> CoreFactory:
    """sim-core's own factory, as TST's is (exact generators)."""
    return CoreFactory(seed, table, exact=True)  # type: ignore[arg-type]


def _digest(factory: Callable[..., CoreFactory], name: str, signed: bool | None = None) -> str:
    """The corpus's draws for `name`: all of them (signed None), only keys from 0 (False), or
    only keys with a negative turn or part (True)."""
    h = hashlib.sha256()
    for seed in (0, 42, 2**64 - 1):
        rng = factory(seed, TABLE)
        for turn in SPEC["turns"]:
            for key in SPEC["keys"]:
                if signed is not None and (turn < 0 or any(p < 0 for p in key)) != signed:
                    continue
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
    # M76 appended `succession` (82), drawn only by M76 (tests/unit/test_m76_succession.py pins it);
    # M77 `board_year` (83), drawn only by M77 (tests/unit/test_m77_board.py pins it)
    later = {"talent": 81, "succession": 82, "board_year": 83}
    assert dict(OWN_ROWS) == {**SPEC["streams"], "media": 76, "careers": 78, **m62, **later}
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


# M72 (R12-32, ADR-0024 amendment): TST packs a spawn key with a negative turn or part apart
# from every key from 0 (`tst.sim.rng.signed_part`), so the recording (sim-core's derivation,
# unchanged) is TST's for every key from 0, and TST's draws for the rest are pinned here
SIGNED_DIGESTS = {
    "actions": "6dd576ce120349cd404900d15ef637e8c90f1b013929c24d5f67d072a34cb008",
    "automation": "7ea38d8d09b8c8c752d11b042462cf72f7a940b1b8dbeff120c6f30eeb5b0f31",
    "board": "daf7ad620fd5a5c26946bac45a16e1713064a33bbbcce7c208f6013c579131a6",
    "commodity": "1ef2c2a1fa6b94d55b66ae21926c50d9c133c92c553627d648c2dc55af047a76",
    "defence": "2cc9dfa00870936758074f5f7dc236da678718d758a934fa8217a77bd8d6bbb6",
    "delegate": "dd8fefe5ac9e5288f646c655cfa200bfd4110b4a08f209f5a83664d3e3ea862a",
    "dynasty": "6eb3d6695ee9abf18f5ba7522b4f65f130de4bf1f2f49a68ddd6c4d6e303a4a0",
    "entrants": "fe1a50d2fb2651bd27565e80ee3a1fa50d908860531b3e983c71c56fc4223933",
    "equipment": "6f0a69a82f6db1b9c863ecc4a7c845fc532405c517e0a70d0da9b2898cb4aa02",
    "era_window": "4d97a2af828c8888c3ae48e858ab68f290bc7f3ddb2f0eaca18711cb50c8b66c",
    "events": "6c3e6436173ca18a7d957bfd0ce2ae07650718ebc4cd5fd2f703fb6677112978",
    "exploration": "0258b8e5024a952ae1a547ac8aa1d9f92c0926149092ed0e0ccd50db1bd5123c",
    "fab": "61c8fdc4a437d62b2af9e4544e96890050a9dce63695060aa813164dd0555e4e",
    "facility": "83a050a4bc637c381d530a5985b8e416afd29098a7085d332297a2f6d3f1edc8",
    "family": "face7de48ce2e31465243f9361d22099a2c30a635cfb9e76509439760cd00e39",
    "finance": "079611138e81af460bbc334310fcadff4697e5e23d6484fc105ba280b2274aaf",
    "finserv": "173cc65e493719a2fc7d9d388be418694fcfc11b9e5d1f9e03ddec7f3feebf52",
    "founder": "1b0d88dba2059738e897183bb5a74e9d665ae89afe8f3aa6baf735b080962c08",
    "founder_life": "57458466bebc53e3403ee01ba9bc5c0e447ef9a2eb72a917e639fe320715aecf",
    "fx": "e6856752b751b4bfacbbd09ca8ee17129a97e1a93396725a72a89afee93c98cc",
    "geology": "97c04c9c522d2ea222293db26f75c905ff0ea161fe71931bcd3b197c0d61c41e",
    "geopolitics": "c312eba6597a63be718303154542f15d0a868fa9a8cb2674b474c78168029f87",
    "group": "94e53f62213a4d8a05e23495c6d11e40f2084e1d4146a6bf86693c0dfbf85b4d",
    "growth": "942d43633b8b28118da5c12dddec52bf78f3e4a215a67647d45dacb4e9ce4fe7",
    "hiring": "a2fa8f2b87b7ef16d6e2dbb237a9594996e45d07305366b8c42e7cbad949c081",
    "integration": "3c10b424cbd872caf393101f9ca31c0dd8ddd52f12b4b2e2489865b2f06bb808",
    "ipo": "38a4634e533176223bae5dde9573afc9c225f2a0149ff2550d3cad90e97c10bb",
    "lead_reveal": "4862ecbc0431543417bf79644414583d85e7f7173cffd5fc65b03db503eccb9a",
    "macro": "e69fedee91cd5009eab8c3af065538145be311cead85918671dece94c2c5e4fa",
    "manufacturing": "df03b5d6637f6c0937547b7ea1bf77385275cda69dd1b596c5ec32473315d3be",
    "market": "835c65b679f72f6a79bb77c6c90747188cbc5da2f0b76ab88379031ebbe63332",
    "market_sentiment": "587b8b90dfaf743b61dfbab89ddc3b0a6f85b456449a70afba282d793dd5e4aa",
    "medical": "67387d9513c5de7fe0bbae6c4e7c4690bd85db5a3fb676bf426f8d89ed20a024",
    "meetings": "4536711057e9d85460ef5ff2f23fd896ec98654ff1457ecd232aba315dd8da5a",
    "mining": "554db1be6364db87a49d2061659561df8d9360304e859d630921253713f3420d",
    "misc": "a5e275923ec6bafb4df254c0fc4972d2884b9dde4ffad993802ccfbbf7d6caf1",
    "mna": "46e6b22a7b6aa60974db23e69fdd94ada2da1ac1803e3e54e43aa1690905da10",
    "morale": "bdbaf50262e163a19b34fc096261000dfd5b17ca384d1e0e92c30bc8ae6baf36",
    "negotiation": "76df327ac812b406489505d21d47836c76fa3f2baccce00ff7da8205976754c7",
    "people_gen": "0bd719822906a75f3a64d2b115f16625f14e959160ad4525072978aa727b0b46",
    "personal": "e75bd47de3637b75bcae7628567f791d59aa56fc9a9bd82213bb53b09cb12ede",
    "pharma": "6d0c0aeade823ec5cd6ddfa48b4f9bfc1b9c0ed3c77d9222088cb32cd203b5fd",
    "pitch": "d73162525352fb21570914f86b52872e9fdab70c6a30a673c2333f4691c0d3c5",
    "platforms": "d0a96a0f471f9e958666164c76517a7205c88ebe2a8840ec2aa896edf64bfd6b",
    "poach": "6a00d72f4644b461e7b02fee5facd27fee6c838cb34dce02c68742e0c653e1a8",
    "power": "7a2ba8db5c39361a043e26f386f8d2c8f0af597f219f377441d190ccfca7cae6",
    "press": "c22ec4f7f05327fba836d48f8ddb3550af74796bd812bd5842e85c36b12da07a",
    "product_dev": "68f81e7ac6903751fa1feff16c8a2164e00d9adf9352820b0e838a0324a95b8f",
    "refining": "5c6db5baac3652ecbbba0fa11c0ff20d52f59dd4f7705ed3f70de5b0579deb63",
    "region_risk": "9c0bab2dbb027ef15566c632ea5f083a4425716d8df18bcce46e3cb00d0ac337",
    "regulation": "6089c231a0425570795a438fbd4bacdc201012ab3bfc8bd3ed2a6f81197b0fec",
    "research": "61626c59e7a24c65c50ed612675ab6ca6709bf5a0db6607c19326764f4158414",
    "resign": "6da5d8805ed79b28b977746ca1484a0d6c070c76ddf88b9abb2d3034a77d3cda",
    "retire": "a5028b3179d34d64b1cb6b8a36a6d2d8c787c54c530255ca167c4f55e9c1c6bf",
    "reveal": "4417742a4bdb256b8c44c56d309dafa7fd9916756ae700a5b58f0bf95bb4a6c5",
    "rival_mna": "696470294c5857a532b40d6cd54c248ca0e3f448db3ae8e20a9f96367d78be69",
    "rival_region": "65eed5b746ffe3b3fef035e16283b07360f687089f72b5f87e5c7695be5914f1",
    "rival_research": "b7eab08451ce7c94f350d9e3a1a2d4dc83aba6163ff5e601298de7d49e23d417",
    "rival_spawn": "bc5cf3aa69195c7651d0d09170687e0185f13a6871b40c8601013875bd6ba12a",
    "rivals": "56a5c38ae6df66f8501c923bfdd6727571361f67cee44065b028ea4dcbfa87e1",
    "robotics": "607b16114f6496e614af2d188621379d3a3018ec60214e947dc085c188d3fc64",
    "scenario": "7536f525aa409fe92dc1f665b5b8d6ccb1ccb0bd5b078192153916f504ad62a6",
    "space": "e50b51a870fe5feb19cae55aa758a92a2b021f410dd43e65db4374d600c8cddb",
    "supply": "01c9571f7c1e0979ff1615913794716f4db851f5b0e3a7be2e31aba8482bd50c",
    "tags": "eca388dc66514a8f59321479f3f820d3117e5242c2e29321587886719857efde",
    "talks": "bd3d0c9eff3ef176a09ada6f2c4cab24815874873cae85f17663be91e5019b29",
    "telecom": "0298f0a0456bb721aaefd77a4a47402b3069845f0d4b886e54e13e4ea8eb6e98",
    "vehicles": "c64643255f1edcc960f8dc3f3146caa0e4f22e0e8a726dc20775912544cd154a",
    "world": "d04a7b0f7c50223689a29364ee935dc340d99f990f5b024e938e0dcea40401d6",
    "media": "3efcbbd4c430503b68d404e590ef79eae3d224302a2860a59f9ec0689b065a7a",
}


@pytest.mark.parametrize("name", sorted(SPEC["draws"]))
def test_every_recorded_stream_draws_as_recorded(name: str) -> None:
    assert _digest(_core, name) == SPEC["draws"][name]
    assert _digest(RngFactory, name, signed=False) == _digest(_core, name, signed=False)


def test_media_draws_as_before_m56() -> None:
    assert _digest(_core, "media") == MEDIA_DIGEST
    assert _digest(RngFactory, "media", signed=False) == _digest(_core, "media", signed=False)


@pytest.mark.parametrize("name", [*sorted(SPEC["draws"]), "media"])
def test_negative_keys_draw_as_m72_packs_them(name: str) -> None:
    assert _digest(RngFactory, name, signed=True) == SIGNED_DIGESTS[name]
    assert _digest(RngFactory, name, signed=True) != _digest(_core, name, signed=True)


def test_tsts_factory_is_simcores_on_tsts_table() -> None:
    assert isinstance(RngFactory(7), CoreFactory)
    assert RngFactory(7).table is TABLE
