"""The scale preview's shape and its verdict (docs/formulas.md 72.2, M78).

`Project` is what an industry's own module works out from public numbers (telecom.py, bank.py,
plants.py, space.py, pharma.py): the running costs an order adds, what a unit sold leaves, the
capital by month and the money coming in by month. `preview` turns it into what the player reads:
the scale that breaks even, the months until it does, the cash the whole thing needs, how that
compares with the company's cash and credit, and a verdict in plain words.

Money inside a projection is a float estimate, only shown and never posted.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Literal

from tst.sim.calendar import MONTHS_PER_YEAR, turn_to_ym
from tst.sim.data_models import INSTRUMENTS, Balance, GameData
from tst.sim.finance import debt
from tst.sim.state import GameState

type Verdict = Literal["affordable", "borrow", "raise", "beyond", "loses", "never"]
RAISE_LIMIT: Final = 4.0  # tunable-exempt: 72.2: "this needs a raise" up to this x cash


MARKS: Final = ((1e9, "B"), (1e6, "M"), (1e3, "K"))  # tunable-exempt: display
WHOLE_FROM: Final = 10  # tunable-exempt: display: from here a scale shows no decimals


def short_money(cents: float) -> str:
    """Money as a preview says it: three figures ("$90.6M", "$350K", "$6.99")."""
    # money-exact: display: shown to the player
    dollars = cents / 100  # tunable-exempt: cents
    sign, size = ("-" if dollars < 0 else ""), abs(dollars)
    for unit, mark in MARKS:
        if size >= unit:
            n = size / unit
            return f"{sign}${n:,.0f}{mark}" if n >= 100 else f"{sign}${n:.3g}{mark}"
    return f"{sign}${size:,.2f}" if size < 100 else f"{sign}${size:,.0f}"


@dataclass(frozen=True, slots=True)
class Smaller:
    """A smaller way into the same business."""

    key: str
    label: str
    text: str


@dataclass(frozen=True, slots=True)
class Project:
    """What an order would do, from public numbers (module docstring). `flows` are the months from
    the order: (capital paid, running costs, money in), without the capital's financing."""

    kind: str
    title: str
    unit: str  # what its scale counts ("customers", "% of capacity")
    fixed_cents: float  # running costs a month once it runs, whatever is sold
    margin_cents: float  # what a unit leaves a month after its own costs
    limit: float  # the most units there are (the market it reaches, its capacity)
    limit_label: str
    expected: float | None  # units the projection reaches (None: the player must find them)
    capex_cents: int
    flows: tuple[tuple[float, float, float], ...]
    assumptions: tuple[str, ...]
    smaller: tuple[Smaller, ...] = ()
    # a business whose profit is not the parent's cash (a bank): what it earns each month after
    # running costs, from the order; `flows` stay the parent's cash
    earned: tuple[float, ...] | None = None


@dataclass(frozen=True, slots=True)
class ScalePreview:
    kind: str
    title: str
    unit: str
    scale: float | None  # None: no scale breaks even at these prices
    scale_share: float | None  # of `limit`; above 1 it cannot be reached
    limit: float | None  # None: nothing limits it
    limit_label: str
    expected: float | None
    months: int | None  # from the order until it pays its own way
    capex_cents: int
    losses_cents: int  # operating losses before it does
    need_cents: int  # the deepest the running total goes
    cash_cents: int
    credit_cents: int
    verdict: Verdict
    text: str
    assumptions: tuple[str, ...]
    smaller: tuple[Smaller, ...]


def credit_cents(state: GameState, company: int, balance: Balance, data: GameData) -> int:
    """What lenders would add now (20.3): the most of each loan offered."""
    offers = (debt.terms(state, company, i, balance, data) for i in INSTRUMENTS)
    return sum(t.max_cents for t in offers if t.problem is None)


def deepest(flows: Sequence[tuple[float, float, float]]) -> float:
    """The most that has been paid out beyond what came in, at the end of any month."""
    total = low = 0.0
    for capital, running, came in flows:
        total += came - running - capital
        low = min(low, total)
    return -low


def pays_its_way(flows: Sequence[tuple[float, float, float]]) -> int | None:
    """Months from the order until the business pays its running costs for good: the capital is
    spent, and from there on what comes in covers what goes out, counted from that month to any
    later one. None when it is still losing money in the horizon's last year."""
    last_capital = max((i for i, (capital, _, _) in enumerate(flows) if capital > 0), default=-1)
    total = low = 0.0
    after = 0  # the month after the running total's last low
    for i, (_, running, came) in enumerate(flows):
        total += came - running
        if total <= low:
            low, after = total, i + 1
    after = max(after, last_capital + 1)
    if after > len(flows) - MONTHS_PER_YEAR:
        return None
    return after + 1


def _span(months: int) -> str:
    if months < 2 * MONTHS_PER_YEAR:
        return f"{months} month{'s' if months != 1 else ''}"
    return f"{months / MONTHS_PER_YEAR:.1f} years"


def _verdict(
    p: Project,
    scale: float | None,
    months: int | None,
    need: float,
    cash: int,
    credit: int,
    b: Balance,
) -> tuple[Verdict, str]:
    pb = b.scaleview.preview
    if scale is None:
        return "loses", "This loses money at any scale at today's prices."
    if scale > p.limit:
        return (
            "never",
            f"This cannot break even: it needs {units(scale, p.unit)}, and {p.limit_label} is "
            f"{units(p.limit, p.unit)}.",
        )
    if months is None:
        years = pb.horizon_months // MONTHS_PER_YEAR
        won = f" You would win about {units(p.expected, p.unit)}." if p.expected is not None else ""
        return (
            "never",
            f"This does not pay its own way within {years} years: it needs "
            f"{units(scale, p.unit)}.{won}",
        )
    money = short_money(round(need))
    # money-exact: ratio: a share, not an amount
    if need <= pb.comfort * cash:
        return "affordable", f"You can afford this: it needs {money} of your {short_money(cash)}."
    if need <= cash + credit:
        return (
            "borrow",
            f"This takes most of what you have: it needs {money}, against {short_money(cash)} of "
            f"cash and {short_money(credit)} lenders would add.",
        )
    if cash > 0 and need <= RAISE_LIMIT * cash:
        return "raise", f"This needs a raise first: {money}, {need / cash:.1f}x your cash."
    times = f"{need / cash:,.0f}x your cash" if cash > 0 else "and you have no cash"
    return "beyond", f"This is beyond the company today: it needs {money}, {times}."


def units(n: float, unit: str) -> str:
    if unit.startswith("$"):
        return f"{short_money(n * 100)}{unit[1:]}"
    whole = n >= WHOLE_FROM or n == 0
    return f"{n:,.0f} {unit}" if whole else f"{n:,.1f} {unit}"


def preview(
    p: Project, state: GameState, company: int, cash: int, balance: Balance, data: GameData
) -> ScalePreview:
    # money-exact: ratio: a share, not an amount
    scale = max(0.0, p.fixed_cents) / p.margin_cents if p.margin_cents > 0 else None
    months = None
    if scale is not None and scale <= p.limit:
        months = pays_its_way(p.flows if p.earned is None else [(0.0, 0.0, x) for x in p.earned])
    need = max(deepest(p.flows), 0.0)
    credit = credit_cents(state, company, balance, data)
    verdict, text = _verdict(p, scale, months, need, cash, credit, balance)
    return ScalePreview(
        kind=p.kind,
        title=p.title,
        unit=p.unit,
        scale=scale,
        scale_share=scale / p.limit
        if scale is not None and p.limit > 0 and math.isfinite(p.limit)
        else None,
        limit=p.limit if math.isfinite(p.limit) else None,
        limit_label=p.limit_label,
        expected=p.expected,
        months=months,
        capex_cents=p.capex_cents,
        losses_cents=max(0, round(need) - p.capex_cents),
        need_cents=round(need),
        cash_cents=cash,
        credit_cents=credit,
        verdict=verdict,
        text=text,
        assumptions=p.assumptions,
        smaller=p.smaller,
    )


def year(state: GameState) -> int:
    return turn_to_ym(state.turn)[0]
