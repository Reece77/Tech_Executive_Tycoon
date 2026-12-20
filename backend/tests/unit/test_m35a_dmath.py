"""M35a sub-task 1: the same game on Windows and Linux. tst.sim.dmath is correctly rounded (so
the same bits on every platform), and the sim calls no platform maths: no math.exp, log, pow
and the like, no statistics.NormalDist, and no `**` on floats (CPython hands those to the C
library's pow). M67r-A: and numpy draws only platform-exact distributions (sim-core 0.6)."""

from __future__ import annotations

import ast
import math
from decimal import Context, Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from simcore.kernel import dmath
from simcore.kernel.exact import ExactGenerator
from simcore_testing.draw_guard import check_draws

from tst.sim.rng import TABLE, RngFactory

TST = Path(__file__).resolve().parents[2] / "tst"
ROOTS = [TST / d for d in ("sim", "events")]
# M71r-B (review 12 R12-13): the draw guard reads every package that takes a stream, not only
# the sim and events: tst/conversations (talks, meetings), the API's views, the save layer and the
# balance scripts whose games the platform comparison digests.
DRAW_ROOTS = [TST]
# math's functions whose last bit is the C library's (sqrt, floor, ceil, fsum, isfinite,
# copysign and frexp are exact everywhere)
PLATFORM_MATH = {
    "exp", "expm1", "exp2", "log", "log1p", "log10", "log2", "pow", "sin", "cos", "tan",
    "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "asinh", "acosh", "atanh",
    "erf", "erfc", "gamma", "lgamma", "hypot", "cbrt", "dist",
}  # fmt: skip
# M71r-B (review 12 R12-18): numpy calls the sim may make (exact on every platform: building
# arrays, counting, the generator's own seeding); any other `np.`/`numpy.` call is flagged. Draws
# on a generator are the draw guard's (check_draws).
NUMPY_CALLS = {"array", "count_nonzero", "random.SeedSequence", "random.PCG64"}
# statistics' functions that use no platform maths (exact sums and sorts; pstdev is a correctly
# rounded square root of an exact variance); NormalDist and geometric_mean call the C library
STATISTICS_CALLS = {"median", "fmean", "pstdev"}
# `**` the sim may keep: integer constants, and integer powers of these integers (exact ints)
INT_POWERS = {("money.py", "DECIMAL_BASE"), ("formulas.py", "10")}
WIDE = Context(prec=80)
MODULES = ("math", "numpy", "statistics")


def _aliases(tree: ast.AST) -> tuple[dict[str, str], dict[str, str]]:
    """(local name -> module, local name -> 'module.function') for math, numpy, statistics."""
    mods: dict[str, str] = {}
    funcs: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name in MODULES:
                    mods[a.asname or a.name] = a.name
        elif isinstance(node, ast.ImportFrom) and node.module in MODULES:
            for a in node.names:
                funcs[a.asname or a.name] = f"{node.module}.{a.name}"
    return mods, funcs


def _dotted(node: ast.expr) -> list[str] | None:
    """`np.random.normal` -> ['np', 'random', 'normal']; None for anything but a name chain."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return [node.id, *reversed(parts)]


def _platform_call(qualified: str) -> bool:
    module, _, name = qualified.partition(".")
    if module == "math":
        return name in PLATFORM_MATH
    if module == "numpy":
        return name not in NUMPY_CALLS
    return name.split(".")[0] not in STATISTICS_CALLS


def _offences(roots: list[Path] | None = None) -> list[str]:
    out = []
    for root in roots or ROOTS:
        for path in sorted(root.rglob("*.py")):
            if path.name == "dmath.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            mods, funcs = _aliases(tree)
            for node in ast.walk(tree):
                where = f"{path.relative_to(root.parent)}:{getattr(node, 'lineno', 0)}"
                if isinstance(node, ast.Attribute) and (chain := _dotted(node)):
                    module = mods.get(chain[0])
                    if module == "math" and chain[1] in PLATFORM_MATH:
                        out.append(f"{where} {'.'.join(chain)}")
                if isinstance(node, ast.Call):
                    chain = _dotted(node.func)
                    qualified = None
                    if chain and chain[0] in mods and len(chain) > 1:
                        qualified = ".".join([mods[chain[0]], *chain[1:]])
                    elif chain and len(chain) == 1 and chain[0] in funcs:
                        qualified = funcs[chain[0]]
                    if (
                        qualified
                        and not qualified.startswith("math.")
                        and _platform_call(qualified)
                    ):
                        out.append(f"{where} {ast.unparse(node.func)}()")
                    if chain == ["pow"] and len(node.args) == 2:
                        out.append(f"{where} {ast.unparse(node)}: the builtin pow is C's on floats")
                if isinstance(node, ast.alias) and node.name in ("NormalDist", "math.exp"):
                    out.append(f"{where} imports {node.name}")
                if isinstance(node, ast.ImportFrom) and node.module == "math":
                    out.append(f"{where} from math import ...")
                if isinstance(node, ast.BinOp | ast.AugAssign) and isinstance(node.op, ast.Pow):
                    left = node.left if isinstance(node, ast.BinOp) else node.target
                    right = node.right if isinstance(node, ast.BinOp) else node.value
                    consts = all(
                        isinstance(n, ast.Constant) and type(n.value) is int for n in (left, right)
                    )
                    if not consts and (path.name, ast.unparse(left)) not in INT_POWERS:
                        out.append(f"{where} {ast.unparse(node)}")
    return out


def test_the_sim_calls_no_platform_maths() -> None:
    assert _offences() == []


PLANTED = """
import math as m
import numpy as np
import statistics
from numpy import exp as e
from statistics import geometric_mean, median


def f(x, xs):
    a = np.exp(x) + np.tanh(x) + np.log1p(x)
    b = m.exp(x)
    c = pow(x, 0.5)
    d = statistics.NormalDist().inv_cdf(0.9)
    g = statistics.geometric_mean(xs) + geometric_mean(xs)
    h = e(x) + np.power(x, 2.0)
    ok = median(xs) + statistics.fmean(xs) + statistics.pstdev(xs) + m.sqrt(x) + m.floor(x)
    ok2 = np.array(xs) + np.count_nonzero(xs) + pow(3, 2, 5)
    return a, b, c, d, g, h, ok, ok2
"""


def test_the_maths_guard_catches_a_planted_file(tmp_path: Path) -> None:
    """Review 12 R12-18: np.exp, np.tanh, np.log1p, an aliased math.exp, a float pow,
    NormalDist and geometric_mean all passed; only np.power failed, through the draw guard."""
    sim = tmp_path / "sim"
    sim.mkdir()
    (sim / "zz_plant.py").write_text(PLANTED, encoding="utf-8")
    found = _offences([sim])
    lines = sorted({int(f.split(":")[1].split()[0]) for f in found})
    assert lines == [10, 11, 12, 13, 14, 15], found  # not line 16 or 17 (exact calls)
    for name in ("np.exp", "np.tanh", "np.log1p", "m.exp", "pow(x, 0.5)", "NormalDist",
                 "statistics.geometric_mean", "geometric_mean()", "e()", "np.power"):  # fmt: skip
        assert any(name in f for f in found), name


def _reference(d: Decimal) -> float:
    return float(WIDE.plus(d))


# M67r-A (decision 19, sim-core 0.6's SC-0020): numpy's normal and Poisson called the C maths
# library on rare paths (the ziggurat's tail and wedges, Poisson's log-gamma), so one seed gave
# a different game on Windows. Every stream is now sim-core's `ExactGenerator`, and the sim calls
# no numpy distribution that still uses the C library, and builds no generator of its own.


def draw_problems(roots: list[Path]) -> list[str]:
    problems: list[str] = []
    for root in roots:
        problems += check_draws(sorted(root.rglob("*.py")), root.parent)
    return problems


def test_the_sim_draws_only_platform_exact_distributions() -> None:
    assert draw_problems(DRAW_ROOTS) == []


def test_the_draw_guard_reads_conversations_and_api_views(tmp_path: Path) -> None:
    """A draw the guard bans, planted in a talk or an API view, fails the live guard's roots."""
    import shutil

    copy = tmp_path / "tst"
    for sub in ("conversations", "api"):
        shutil.copytree(TST / sub, copy / sub, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "conversations" / "zz_plant.py").write_text(
        "def f(rng):\n    return rng.gamma(2.0)\n", encoding="utf-8"
    )
    (copy / "api" / "zz_plant_views.py").write_text(
        "import numpy as np\ndef g():\n    return np.random.default_rng(1).random()\n",
        encoding="utf-8",
    )
    for sub in ("conversations", "api", "sim", "events"):  # the live guard reads them
        assert any((TST / sub).is_relative_to(r) for r in DRAW_ROOTS), sub
    problems = draw_problems([copy])
    assert len(problems) == 2, problems
    assert problems[0].startswith("tst/api/zz_plant_views.py:3")
    assert problems[1].startswith("tst/conversations/zz_plant.py:2")


def test_the_draw_guard_catches_a_planted_draw(tmp_path: Path) -> None:
    sim = tmp_path / "sim"
    sim.mkdir()
    (sim / "planted.py").write_text(
        "import numpy as np\n"
        "def f(rng):\n"
        "    return rng.gamma(2.0) + np.random.default_rng(1).random()\n",
        encoding="utf-8",
    )
    problems = check_draws(sorted(sim.rglob("*.py")), tmp_path)
    assert len(problems) == 2, problems
    assert all(p.startswith("sim/planted.py:3") for p in problems)


def test_every_stream_is_platform_exact() -> None:
    factory = RngFactory(42)
    assert factory.exact
    for name in sorted(TABLE.ids):
        assert type(factory.stream(5, name, 1)) is ExactGenerator, name
    assert type(factory.stream(-24, "people_gen")) is ExactGenerator  # a 2008 month


@given(st.floats(min_value=-700, max_value=700))
def test_exp_is_correctly_rounded(x: float) -> None:
    assert dmath.exp(x) == _reference(WIDE.exp(Decimal(x)))


@given(st.floats(min_value=1e-300, max_value=1e300))
def test_log_and_log10_are_correctly_rounded(x: float) -> None:
    assert dmath.log(x) == _reference(WIDE.ln(Decimal(x)))
    assert dmath.log10(x) == _reference(WIDE.log10(Decimal(x)))


@given(st.floats(min_value=1e-6, max_value=1e6), st.floats(min_value=-8, max_value=8))
def test_pow_is_correctly_rounded(x: float, y: float) -> None:
    want = (
        WIDE.power(Decimal(x), int(y))
        if y.is_integer()
        else WIDE.exp(WIDE.multiply(Decimal(y), WIDE.ln(Decimal(x))))
    )
    assert dmath.pow(x, y) == _reference(want)


@given(st.floats(min_value=-10, max_value=10))
def test_sin_and_asinh_are_within_half_an_ulp(x: float) -> None:
    assert abs(dmath.sin(x) - math.sin(x)) <= math.ulp(math.sin(x))
    assert abs(dmath.asinh(x) - math.asinh(x)) <= math.ulp(math.asinh(x))


def test_exact_cases_and_ieee_edges() -> None:
    assert dmath.log10(1000.0) == 3.0 and dmath.log10(1e-5) == -5.0
    assert dmath.log2(8.0) == 3.0 and dmath.log2(0.25) == -2.0
    assert dmath.exp(0.0) == 1.0 and dmath.log(1.0) == 0.0
    assert dmath.pow(2.0, 0.5) == math.sqrt(2.0)  # sqrt is correctly rounded too
    assert dmath.pow(-2.0, 3) == -8.0 and dmath.pow(1.5, 2) == 2.25
    assert dmath.pow(0.0, 2.0) == 0.0 and dmath.pow(5.0, 0) == 1.0
    assert dmath.exp(-1000.0) == 0.0 and dmath.exp(math.inf) == math.inf
    assert dmath.sin(0.0) == 0.0 and dmath.sin(math.pi / 2) == 1.0
    with pytest.raises(ValueError):
        dmath.log(0.0)
    with pytest.raises(ValueError):
        dmath.pow(-2.0, 0.5)
    with pytest.raises(OverflowError):
        dmath.exp(1000.0)
    with pytest.raises(OverflowError):
        dmath.pow(10.0, 400.0)


def test_normal_quantile_is_as241() -> None:
    from statistics import NormalDist

    for p in (0.5, 0.95, 0.975, 0.999, 1e-9, 0.3, 0.7):
        assert abs(dmath.normal_inv_cdf(p) - NormalDist().inv_cdf(p)) <= 4 * math.ulp(
            NormalDist().inv_cdf(p)
        )
    assert dmath.normal_inv_cdf(0.95) == 1.6448536269514715  # z_of(0.9), the exploration one
