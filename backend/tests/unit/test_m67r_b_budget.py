"""M67r-B (review 11 item 16): the conversation budget never loses or misdates a charge. A
call reserved in November and settled in December is charged to November; a process that
stops between the reservation's release and the charge leaves it to the next holder of the
folder lock, which adds it exactly once; settling twice charges once; every spend write
holds the folder lock; the conversation's output bound is sim-core's."""

from __future__ import annotations

import ast
import multiprocessing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tst.conversations import budget
from tst.llm.settings import add_spend, month_key, month_spend

NOV = datetime(2026, 11, 20, tzinfo=UTC)
DEC = datetime(2026, 12, 3, tzinfo=UTC)


def _reserve_in(
    month: datetime, tmp_path: Path, cents: float, monkeypatch: pytest.MonkeyPatch
) -> budget.Reservation:
    monkeypatch.setattr(budget, "month_key", lambda now=None: month_key(now or month))
    held = budget.reserve(tmp_path, 1000.0, cents)
    assert held is not None
    return held


def test_a_charge_goes_to_the_reservations_month(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review 11 C08: reserved in November, settled in December, it recorded 0 for November
    and 9 cents for December."""
    held = _reserve_in(NOV, tmp_path, 10.0, monkeypatch)
    monkeypatch.setattr(budget, "month_key", lambda now=None: month_key(now or DEC))
    budget.settle(tmp_path, held, 9.0, 1)
    assert month_spend(tmp_path, NOV).conversation_cents == pytest.approx(9.0)
    assert month_spend(tmp_path, NOV).conversation_calls == 1
    assert month_spend(tmp_path, DEC).conversation_cents == 0.0


def test_settling_twice_charges_once(tmp_path: Path) -> None:
    held = budget.reserve(tmp_path, 100.0, 5.0)
    assert held is not None
    budget.settle(tmp_path, held, 3.0, 1)
    budget.settle(tmp_path, held, 3.0, 1)
    assert month_spend(tmp_path).conversation_cents == pytest.approx(3.0)
    assert month_spend(tmp_path).conversation_calls == 1


@pytest.mark.parametrize("stop_after", ["commit", "charge"])
def test_a_stop_mid_settlement_loses_nothing_and_adds_nothing_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop_after: str
) -> None:
    """Review 11 C08: the reservation was released before the charge was recorded, so a
    process exit between them lost both. Now the charge is written with the release; a stop
    after it (before or after the spend file moved) is finished by the next lock holder."""
    held = budget.reserve(tmp_path, 100.0, 5.0)
    assert held is not None

    class Stop(Exception):
        pass

    real_add = budget.add_spend

    def stop_before_charge(*args: object, **kwargs: object) -> None:
        raise Stop

    def stop_after_charge(*args: object, **kwargs: object) -> None:
        real_add(*args, **kwargs)  # type: ignore[arg-type]
        raise Stop

    monkeypatch.setattr(
        budget, "add_spend", stop_before_charge if stop_after == "commit" else stop_after_charge
    )
    with pytest.raises(Stop):
        budget.settle(tmp_path, held, 4.0, 1)
    monkeypatch.setattr(budget, "add_spend", real_add)
    assert budget.outstanding(tmp_path) == 0.0  # released either way
    budget.reserve(tmp_path, 100.0, 1.0)  # the next holder of the lock finishes it
    assert month_spend(tmp_path).conversation_cents == pytest.approx(4.0)
    assert month_spend(tmp_path).conversation_calls == 1
    budget.reserve(tmp_path, 100.0, 1.0)
    assert month_spend(tmp_path).conversation_cents == pytest.approx(4.0)


def _spend(folder: str, n: int) -> None:
    for _ in range(n):
        budget.locked_add_spend(Path(folder), 1.0, calls=1)


def test_spend_writes_from_two_processes_lose_nothing(tmp_path: Path) -> None:
    """Review 11 F41: sim-core's add_spend holds a thread lock only, so a CLI advance beside
    the API could lose a write. Every TST writer goes through the folder lock."""
    ctx = multiprocessing.get_context("spawn")
    procs = [ctx.Process(target=_spend, args=(str(tmp_path), 40)) for _ in range(3)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(120)
        assert p.exitcode == 0
    assert month_spend(tmp_path).calls == 120


def unlocked_spend_writers(root: Path) -> list[str]:
    """Every use of sim-core's `add_spend` outside the budget's lock, read from the AST (M71r-B,
    review 12 R12-47: the regex missed `module.add_spend(`): a call or reference by its name or
    any alias it is imported under, as an attribute of anything (`settings.add_spend`,
    `_settings.add_spend`), or through getattr. Only tst/conversations/budget.py, which holds the
    folder lock around it, may use it; tst/llm/settings.py only re-exports it."""
    out: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if path.name == "budget.py" and path.parent.name == "conversations":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {"add_spend"} | {
            a.asname
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for a in node.names
            if a.name == "add_spend" and a.asname
        }
        for node in ast.walk(tree):
            hit = (
                (isinstance(node, ast.Name) and node.id in names)
                or (isinstance(node, ast.Attribute) and node.attr == "add_spend")
                or (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "getattr"
                    and any(
                        isinstance(a, ast.Constant) and a.value == "add_spend" for a in node.args
                    )
                )
            )
            if hit:
                out.append(f"{path.relative_to(root).as_posix()}:{node.lineno}")  # type: ignore[attr-defined]
    return sorted(set(out))


def test_every_spend_writer_holds_the_folder_lock() -> None:
    """No TST module calls sim-core's add_spend outside the budget's lock."""
    root = Path(__file__).resolve().parents[2] / "tst"
    assert unlocked_spend_writers(root) == []


def test_the_lock_guard_catches_planted_writers(tmp_path: Path) -> None:
    """Review 12 R12-47: a planted unlocked `_settings.add_spend` in tst/db/coo.py passed."""
    db = tmp_path / "db"
    db.mkdir()
    (db / "coo.py").write_text(
        "from tst.llm import settings as _settings\n"
        "from tst.llm.settings import add_spend as record\n"
        "def f(d):\n"
        "    _settings.add_spend(d, 1.0)\n"
        "    record(d, 1.0)\n"
        "    getattr(_settings, 'add_spend')(d, 1.0)\n"
        "    w = _settings.add_spend\n",
        encoding="utf-8",
    )
    conversations = tmp_path / "conversations"
    conversations.mkdir()
    (conversations / "budget.py").write_text("def g(d):\n    add_spend(d, 1.0)\n")
    assert unlocked_spend_writers(tmp_path) == [f"db/coo.py:{n}" for n in (4, 5, 6, 7)]


def test_the_output_bound_is_sim_cores() -> None:
    """Review 11 F41: `MAX_OUTPUT_TOKENS` must equal sim-core's TEXT_MAX_TOKENS."""
    from simcore_llm.anthropic_adapter import TEXT_MAX_TOKENS

    assert budget.MAX_OUTPUT_TOKENS == TEXT_MAX_TOKENS


def test_add_spend_alone_still_counts(tmp_path: Path) -> None:
    add_spend(tmp_path, 0.0, conversation_cents=2.0, conversation_calls=1)
    assert month_spend(tmp_path).conversation_cents == 2.0
