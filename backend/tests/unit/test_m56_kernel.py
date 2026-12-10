"""M56 sub-task 3 (SC-3; sim-core plan guard 15): money, dmath and the generic errors are
sim-core's. TST's copies are gone, nothing under tst/ redefines a sim-core kernel name, and
the thin module (money_ext, the two helpers sim-core 0.3 lacked) is gone since sim-core 0.5
has both (M67r-A; Reece77/Sim-core#2)."""

from __future__ import annotations

import ast
from fractions import Fraction
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st
from simcore.kernel import dmath as core_dmath
from simcore.kernel import errors as core_errors
from simcore.kernel import money as core_money

from tst.sim import errors

TST = Path(__file__).resolve().parents[2] / "tst"
EXT_NAMES = frozenset({"times_over", "ceil_div"})  # money_ext's, now sim-core's (0.5)


def _public(module: object) -> frozenset[str]:
    return frozenset(n for n in vars(module) if not n.startswith("_"))


def _functions(path: Path) -> dict[str, str]:
    """Every function in a file (any depth) by name, as the dump of its body less its
    docstring: two functions with the same dump are copies whatever their names."""
    out: dict[str, str] = {}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.FunctionDef):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                body = body[1:]
            out[node.name] = ast.dump(ast.Module(body=body, type_ignores=[]))
    return out


KERNEL_BODIES = {
    dump: f"{Path(m.__file__ or '').name}:{name}"
    for m in (core_money, core_dmath)
    for name, dump in _functions(Path(m.__file__ or "")).items()
}


def test_tsts_copies_are_gone() -> None:
    assert not (TST / "sim" / "money.py").exists()
    assert not (TST / "sim" / "dmath.py").exists()


def test_no_module_carries_a_copy_of_a_kernel_function() -> None:
    """Plan guard 15: a shadow copy is caught by its body, not its name (TST has its own
    `cents(real_usd, balance)` in pharma, which is not money's `cents`)."""
    hits = sorted(
        f"{p.relative_to(TST.parent)}:{name} copies {KERNEL_BODIES[dump]}"
        for p in sorted(TST.rglob("*.py"))
        for name, dump in _functions(p).items()
        if dump in KERNEL_BODIES
    )
    assert hits == []
    assert not [p for p in TST.rglob("*.py") if p.name in ("money.py", "dmath.py")]


def test_the_thin_module_is_gone_and_sim_core_has_its_helpers() -> None:
    """M67r-A: sim-core 0.5 ships `times_over` and `ceil_div` (Reece77/Sim-core#2), so TST's
    thin `money_ext` is deleted and nothing under tst/ defines either name again."""
    assert not (TST / "sim" / "money_ext.py").exists()
    assert _public(core_money) >= EXT_NAMES
    redefined = sorted(
        f"{p.relative_to(TST.parent)}:{name}"
        for p in sorted(TST.rglob("*.py"))
        for name in _functions(p)
        if name in EXT_NAMES
    )
    assert redefined == []


def test_generic_errors_are_sim_cores_classes() -> None:
    for name in (
        "SimError",
        "UnbalancedEntryError",
        "UnknownStreamError",
        "InvalidMoneyError",
        "InvalidDateError",
        "InvalidSeedError",
        "UnknownKnowledgeActionError",
        "NotFoundError",
        "InvalidActionError",
    ):
        assert getattr(errors, name) is getattr(core_errors, name)
    own = [
        c
        for c in vars(errors).values()
        if isinstance(c, type) and issubclass(c, Exception) and c.__module__ == errors.__name__
    ]
    assert own and all(issubclass(c, core_errors.SimError) for c in own)
    codes = [c.code for c in own]
    assert len(codes) == len(set(codes))


RATES = st.one_of(
    st.integers(-1000, 1000),
    st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False),
    st.fractions(max_denominator=10_000),
)


@given(
    st.integers(-(10**15), 10**15),
    st.integers(1, 10_000),
    st.lists(RATES, max_size=3),
)
def test_times_over_is_the_exact_value_rounded_half_even_once(
    amount: int, divisor: int, rates: list[float | int | Fraction]
) -> None:
    want = Fraction(amount) / divisor
    for r in rates:
        want *= core_money.exact(r)
    assert core_money.times_over(amount, divisor, *rates) == round(want)


@given(st.integers(-(10**12), 10**12), st.integers(1, 10**6))
def test_ceil_div_rounds_up(n: int, d: int) -> None:
    q = core_money.ceil_div(n, d)
    assert q * d >= n > (q - 1) * d


def test_the_copy_check_catches_a_renamed_copy(tmp_path: Path) -> None:
    source = Path(core_money.__file__ or "").read_text(encoding="utf-8")
    copy = tmp_path / "helpers.py"
    copy.write_text(source.replace("def round_half_even(", "def rhe("), encoding="utf-8")
    found = {KERNEL_BODIES[d] for d in _functions(copy).values() if d in KERNEL_BODIES}
    assert "money.py:round_half_even" in found and len(found) >= 5


REPO = TST.parent.parent
GONE = frozenset({"tst.sim.money", "tst.sim.dmath", "tst.sim.money_ext"})


def test_nothing_imports_a_deleted_kernel_copy() -> None:
    """Every Python file in the repository (engine, tests, migrations, tools): sub-task 3's
    first CI run found a migration and three tools still importing the deleted copies."""
    hits = []
    for root in (REPO / "backend", REPO / "tools"):
        for path in sorted(root.rglob("*.py")):
            if ".venv" in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names: list[str] = []
                if isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
                elif isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                if GONE & set(names):
                    hits.append(f"{path.relative_to(REPO)}:{node.lineno}")
    assert hits == []
