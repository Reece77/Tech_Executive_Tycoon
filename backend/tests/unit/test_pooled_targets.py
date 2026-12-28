"""V4.T1, V5.T1, I3 and M34's target 4 are judged on seeds 1-30 together (Reece, 2026-12-28):
on all 30 a miss fails; on a shard's fewer seeds the row prints without a verdict."""

from __future__ import annotations

import pytest

from tst.balance import m34, v3, v4, v5
from tst.balance.known_misses import verdict
from tst.balance.report import POOLED_SEEDS, Row

SHARD = POOLED_SEEDS[:10]


def _v4(strategy: str, seed: int, revenue: int = 100, value: int = 1) -> v4.V4Run:
    return v4.V4Run(strategy, seed, value, revenue, 12 * revenue, {}, 0, 0, 0, ())


def _v5(strategy: str, seed: int, revenue: int) -> v5.V5Run:
    return v5.V5Run(strategy, seed, 1, revenue, 12 * revenue, {})


@pytest.mark.parametrize(("top", "want"), [(90, "ok"), (89, "fail"), (140, "ok"), (141, "fail")])
def test_v4_t1_is_judged_on_thirty_seeds(top: int, want: str) -> None:
    def row(seeds: tuple[int, ...]) -> Row:
        runs = [_v4("platform_owner", s, top) for s in seeds]
        runs += [_v4("devices_regions", s) for s in seeds]
        return next(r for r in v4.t1_rows(runs) if r.target == "V4.T1.1")

    assert verdict(row(POOLED_SEEDS)) == want
    assert verdict(row(SHARD)) == verdict(row(POOLED_SEEDS[:-1])) == "printed"


@pytest.mark.parametrize(("top", "want"), [(90, "ok"), (89, "fail"), (140, "ok"), (141, "fail")])
def test_v5_t1_is_judged_on_thirty_seeds(top: int, want: str) -> None:
    def row(seeds: tuple[int, ...]) -> Row:
        runs = [_v5("life_sciences", s, top) for s in seeds]
        runs += [_v5("devices_regions", s, 100) for s in seeds]
        return next(r for r in v5.t1_rows(runs) if r.target == "V5.T1.life_sciences")

    assert verdict(row(POOLED_SEEDS)) == want
    assert verdict(row(SHARD)) == "printed"


@pytest.mark.parametrize(("won", "want"), [(12, "ok"), (13, "fail")])
def test_i3_allows_four_wins_in_ten(won: int, want: str) -> None:
    runs = [_v4("foundry", s, value=2) for s in POOLED_SEEDS]
    runs += [_v4("full_integrator", s, value=3 if s <= won else 1) for s in POOLED_SEEDS]
    row = v3.wins_row(runs, "I3", 30)
    assert row.value.startswith(f"{won} (") and verdict(row) == want
    assert verdict(v3.wins_row([r for r in runs if r.seed <= 10], "I3", 30)) == "printed"


def test_v4_plays_every_strategy_i3_compares() -> None:
    assert set(v3.COMPARED) <= set(v4.PLAYED)
    assert all(v4.ALL[s] is v3.ALL[s] for s in v3.COMPARED)
    assert v4.LONG_TURNS == v3.LONG_TURNS


@pytest.mark.parametrize(("careful", "want"), [(70, "ok"), (71, "fail"), (40, "ok"), (39, "fail")])
def test_m34_target_4_is_judged_on_thirty_seeds(careful: int, want: str) -> None:
    pairs = [m34.Fines(s, 100, careful) for s in POOLED_SEEDS]
    assert verdict(m34.fines_row(pairs)) == want
    assert verdict(m34.fines_row(pairs[:10])) == "printed"


def test_m34_plays_only_the_seeds_not_yet_played(monkeypatch: pytest.MonkeyPatch) -> None:
    played: list[int] = []

    def fines(seed: int) -> m34.Fines:
        played.append(seed)
        return m34.Fines(seed, 0, 0)

    monkeypatch.setattr(m34, "fines", fines)
    run = m34.Run(0, 7, 7, 0, None, False, False)
    done = [m34.SeedResult(s, run, run, run, run) for s in SHARD]
    pairs = m34.run_fines(done)
    assert [p.seed for p in pairs] == list(POOLED_SEEDS)
    assert played == list(POOLED_SEEDS[10:])
    assert pairs[0].defiant == pairs[0].careful == 7
