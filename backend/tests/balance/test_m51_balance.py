"""M51's 63.4 targets 1-2 (nightly; tst.balance.m51): each new scenario won by the sensible
script on 3-8 of seeds 1-10 and by the passive one on at most 2 (M67: ev_maker carried to v8),
and each challenge rule lowering the scripted player's median score by at least 10% (two rules
carried by Reece's decision).
Target 3 is M30's state cache. The full run is `tools/m51_targets.py`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m51


@pytest.mark.nightly
def test_63_4_targets_1_and_2() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m51.run_table(m51.NEW, workers=jobs)
    rows = m51.target_2(workers=jobs)
    print(m51.report(runs, rows))
    from tst.balance.known_misses import Reading, known_text, verdict

    # M67 (sub-task 6): each scenario's wins are judged as a reading, so a miss on main too
    # (ev_maker 9 of 10) is a known miss within its bound rather than a bare assertion
    low, high = m51.WIN_BAND
    readings = [
        Reading(
            f"M51.T1.{key}",
            ok,
            float(max(low - won, won - high, idle - m51.PASSIVE_MAX)),
            f"sensible {won}/10, passive {idle}/10",
        )
        for key, won, idle, ok in m51.target_1([r for r in runs if r.key in m51.NEW])
    ]
    # M57r-B (review 10 item 36): each rule's drop is judged; a carried rule is a known miss
    # within its bound, never a skip
    readings += [
        Reading(f"M51.T2.{rule}", drop >= m51.TARGET2_DROP, m51.TARGET2_DROP - drop)
        for rule, _base, _hit, drop in rows
    ]
    failed = [r for r in readings if verdict(r) == "fail"]
    assert not failed, (failed, m51.report(runs, rows))
    # M67r-B (ruling 8): every rule's drop in the message, met or known
    shown = ", ".join(f"{rule} {drop:+.1%}" for rule, _base, _hit, drop in rows)
    if any(verdict(r) == "known" for r in readings):
        pytest.xfail(f"drops {shown}; {known_text(readings)}")
    print(f"M51.T2 drops: {shown}")
