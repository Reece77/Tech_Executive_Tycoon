"""M36r sub-task 2 (Codex review 7; ADR-0003): no new float arithmetic on money in tst/sim/.

The scan is tests/money_guard.py (an AST check). A new occurrence fails here: fix it with
tst.sim.money's exact helpers (`exact`, `times`, `pct_of`, Fraction), or, when it is not a
money amount or is provably exact, add `# money-exact: <why>` on its line or the line above.
"""

from __future__ import annotations

from pathlib import Path

from tests.money_guard import Hit, scan

# Lines in files another lane is editing in flight (M36r decision: not edited here, to keep
# their merges clean; each is in the M36r audit table and handed to that lane). Keyed by the
# line's code, so a line moving does not break the guard; a deferred line that is fixed
# drops out (see the last test).
# M67r-B (review 11 item 8): the talks line M57r-A deferred is annotated; none deferred now.
DEFERRED: dict[tuple[str, str], str] = {}


# M71r-B (review 12 R12-43): the lines the widened scan (generator draws as floats; salary,
# proceeds, equity, gain, capital as money names) found, triaged by reading each: none posts or
# stores a float amount. Each is a category from tests/money_guard.py's list and why. Kept here,
# not as `# money-exact:` comments, because M71r-B edits no game code; a lane that touches one
# of these lines annotates it in place and removes it here (the last test keeps the list current).
TRIAGED: dict[tuple[str, str], str] = {
    (
        "dynasty/nodes.py",
        "gain = 1 + (first_gain - 1) * dmath.pow(nr.density_decay, j)",
    ): "ratio: a node's density gain factor, not money",
    (
        "fabs/market.py",
        "return capital * mid_c, wafer * mid_w",
    ): "rate: capital per wafer-per-year, a planning estimate in float cents",
    (
        "fabs/nodes.py",
        "capital[fut.key] = capital[prev] * _lerp(",
    ): "rate: capital per wafer-per-year (float cents, nodes.py:42) x a multiplier",
    (
        "fabs/nodes.py",
        "capital[step.key] = capital[prev] * step.capital_mult",
    ): "rate: capital per wafer-per-year (float cents, nodes.py:42) x a multiplier",
    (
        "group/conglomerate.py",
        "return self.operating_profit / self.capital_employed",
    ): "ratio: return on capital employed, a ratio",
    (
        "hiring/formulas.py",
        "w_eq = offer.w_equity * (",
    ): "ratio: an offer's weights times a ratio to the asking terms; a score",
    (
        "hiring/formulas.py",
        "offer.w_salary * (ratio - 1)",
    ): "ratio: an offer's weights times a ratio to the asking terms; a score",
    (
        "org/pitches.py",
        "score=room * b.pitch.record_months * min(1.0, gain * rnd.cap_per_point),",
    ): "ratio: a pitch's score from a quality gain, not money",
    (
        "people/mentoring.py",
        "return 1 + m.gain * q * r if r >= 0 else 1 + m.clash * r",
    ): "ratio: a mentee's growth multiplier",
    (
        "products/phases.py",
        "gained = output * team.gain_mult  # CPO (18.3), tech factor (21.2)",
    ): "ratio: feature points gained (output x gain_mult)",
    (
        "research/estimates.py",
        "net = gain - (lead + gain) * balance.rnd.decay",
    ): "ratio: research lead points gained and decayed",
    (
        "rivals/formulas.py",
        "return clamp01(gain / need.poach_gain) if has_target else 0.0",
    ): "ratio: a poaching score from attribute gain and a salary-weight ratio",
    (
        "rivals/formulas.py",
        "pb.salary_weight * (ratio - 1)",
    ): "ratio: a poaching score from attribute gain and a salary-weight ratio",
    (
        "talent/training.py",
        "return gain * (1 + tb.centre_gain) if centre_live(state, company_id, balance) else gain",
    ): "ratio: an attribute gain from a course, not money",
    (
        "talent/training.py",
        "step = c.gain / months * room(person, role, balance)",
    ): "ratio: an attribute gain from a course, not money",
}


def _key(h: Hit) -> tuple[str, str]:
    return (h.path, h.code)


def test_no_float_money_arithmetic_in_the_sim() -> None:
    new = [str(h) for h in scan() if _key(h) not in DEFERRED and _key(h) not in TRIAGED]
    assert new == [], "float arithmetic on money (see tests/money_guard.py):\n" + "\n".join(new)


def test_every_deferred_line_is_still_there() -> None:
    """A deferred line that has been fixed (or moved) leaves the list: keep it current."""
    found = {_key(h) for h in scan()}
    assert set(DEFERRED) <= found, set(DEFERRED) - found
    assert set(TRIAGED) <= found, set(TRIAGED) - found


WIDER = """
def f(price_cents: int, gen, salary: int, proceeds: int, equity: int, gain: int, capital: int):
    a = round(price_cents * gen.normal(1.0, 0.1))  # flag
    b = round(price_cents * gen.uniform(0.9, 1.1))  # flag
    c = round(salary * 1.05)  # flag
    d = proceeds / 3  # flag
    e = round(equity * 0.2)  # flag
    g = round(gain * 0.5)  # flag
    h = round(capital * 0.07)  # flag
    k = price_cents * gen.integers(1, 4)
    m = salary * gen.poisson(2)
"""


def test_the_scan_reads_draws_and_the_wider_money_names(tmp_path: Path) -> None:
    """Review 12 R12-43: a numpy draw not wrapped in float() and money under five more names
    passed."""
    pkg = tmp_path / "sim"
    pkg.mkdir()
    (pkg / "wider.py").write_text(WIDER, encoding="utf-8")
    flagged = [i + 1 for i, line in enumerate(WIDER.splitlines()) if line.endswith("# flag")]
    assert [h.line for h in scan(pkg)] == flagged


SNIPPET = """
from dataclasses import dataclass
from fractions import Fraction


@dataclass
class App:
    paid_share: float
    users: float


def fee_for(app: App) -> float:
    return 0.15


def f(revenue_cents: int, app: App, rate: float, n: int, q: Fraction) -> None:
    a = round(revenue_cents * 0.15)  # flag
    b = round(revenue_cents * app.paid_share * app.users)  # flag
    c = round(revenue_cents * fee_for(app))  # flag
    d = round(revenue_cents * rate)  # flag
    e = revenue_cents / 12  # flag
    share = float(n)
    g = round(revenue_cents * share)  # flag
    h = round(revenue_cents * exact(app.paid_share) * exact(app.users))
    i = times(revenue_cents, rate)
    j = round(Fraction(revenue_cents, 12))
    k = round(exact(rate) * revenue_cents / 12)
    m = revenue_cents * n // 12
    o = round(revenue_cents * q)
    t = f"{revenue_cents / 100:,.0f}"
"""


def test_the_scan_catches_floats_and_passes_exact_arithmetic(tmp_path: Path) -> None:
    pkg = tmp_path / "sim"
    pkg.mkdir()
    (pkg / "snippet.py").write_text(SNIPPET, encoding="utf-8")
    flagged = [i + 1 for i, line in enumerate(SNIPPET.splitlines()) if line.endswith("# flag")]
    assert [h.line for h in scan(pkg)] == flagged


def test_the_allow_comment_and_the_line_above_are_honoured(tmp_path: Path) -> None:
    pkg = tmp_path / "sim"
    pkg.mkdir()
    (pkg / "x.py").write_text(
        "def f(price_cents: int) -> float:\n"
        "    a = price_cents * 0.5  # money-exact: ratio\n"
        "    # money-exact: rate\n"
        "    b = price_cents * 0.25\n"
        "    return price_cents * 0.75\n",
        encoding="utf-8",
    )
    assert [h.line for h in scan(pkg)] == [5]


# --- M43r (Codex review 9 finding 10): money under other names, unpacking, mapping iteration --

ALIASES_SNIPPET = """
from dataclasses import dataclass


@dataclass
class Rates:
    cost_shares: dict[str, float]
    royalty: float


def rate_pair() -> tuple[float, float]:
    return 0.1, 0.2


def f(cents: int, rates: Rates, revenue: dict[int, int], sales: int, pid: int) -> None:
    for account, s in sorted(rates.cost_shares.items()):
        cost = round(cents * s)  # flag
    for s in rates.cost_shares.values():
        a = round(cents * s)  # flag
    b = round(sales * rates.royalty)  # flag
    got = revenue.get(pid, 0)
    c = round(got * rates.royalty)  # flag
    lo, hi = rate_pair()
    d = round(cents * hi)  # flag
    e = round(revenue[pid] * rates.royalty)  # flag
    g = times(sales, rates.royalty)
    for account, n in sorted(revenue.items()):
        h = round(cents * n)
"""


def test_the_scan_follows_money_aliases_unpacking_and_mapping_iteration(tmp_path: Path) -> None:
    """Each flagged line is one the M36r guard passed (review 9's rival COGS line is the first)."""
    pkg = tmp_path / "sim"
    pkg.mkdir()
    (pkg / "snippet.py").write_text(ALIASES_SNIPPET, encoding="utf-8")
    flagged = [
        i + 1 for i, line in enumerate(ALIASES_SNIPPET.splitlines()) if line.endswith("# flag")
    ]
    assert [h.line for h in scan(pkg)] == flagged
