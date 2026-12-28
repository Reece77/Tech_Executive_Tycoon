"""The scale preview of a drug programme (docs/formulas.md 72.2, M78).

A programme's scale is the peak sales a year that pay back its remaining stages and its
commercial support over `pharma.demand.horizon_years` on the market. Everything is public: the
stages' planned costs and months, the efficacy estimate's range and the shown chances
(55.7, `pharma.value`); never a molecule's hidden values. The cash is what success costs: a
programme that fails stops sooner.
"""

from __future__ import annotations

from simcore.kernel import dmath

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import PharmaRuleError
from tst.sim.pharma import data as pd
from tst.sim.pharma import pipeline as pl
from tst.sim.pharma import value
from tst.sim.pharma.config import TRIALS, Modality
from tst.sim.pharma.models import Programme
from tst.sim.scaleview.preview import Project, Smaller, short_money
from tst.sim.state import GameState

CENTS = 100  # tunable-exempt: dollars to cents


def _new(
    state: GameState,
    company: int,
    indication: str,
    modality: Modality,
    ai: bool,
    balance: Balance,
    data: GameData,
) -> Programme:
    """A programme nobody has started: the prior's means, no molecule drawn."""
    ind = pd.indication(data, indication)
    pd.modality(data, modality)
    pb = balance.pharma
    return Programme(
        id=0,
        company_id=company,
        name=f"{ind.label} programme",
        indication=ind.key,
        area=ind.area,
        modality=modality,
        stage="discovery",
        start_turn=state.turn,
        due_turn=state.turn,
        efficacy=pb.efficacy.mean,
        safety=pb.safety.mean,
        ai=ai,
    )


def _stages(p: Programme, balance: Balance, data: GameData) -> list[tuple[str, int, int]]:
    """(stage, months, cost) left to pay for, discovery included for a new programme."""
    out = []
    names = value.remaining(p)
    if p.id == 0:
        names = ["discovery", *names]
    for s in names:
        months = pl.stage_months(p, s, "standard", balance, data)
        n = pl.stage_patients(s, "standard", data) if s in TRIALS else 0
        out.append((s, months, pl.stage_cost_cents(p, s, n, months, balance, data)))
    return out


def programme(
    state: GameState,
    company: int,
    balance: Balance,
    data: GameData,
    *,
    indication: str | None = None,
    modality: Modality = "small_molecule",
    ai: bool = False,
    programme_id: int | None = None,
) -> Project:
    if programme_id is not None:
        found = next(
            (
                x
                for x in state.pharma_programmes
                if x.id == programme_id and x.company_id == company
            ),
            None,
        )
        if found is None:
            raise PharmaRuleError(f"no programme {programme_id} of the company")
        p = found
    elif indication is not None:
        if indication not in {i.key for i in pd.file(data).indications}:
            raise PharmaRuleError(f"unknown indication {indication!r}")
        p = _new(state, company, indication, modality, ai, balance, data)
    else:
        raise PharmaRuleError("choose an indication or a programme")
    v = value.explain(p, balance, data, state)
    stages = _stages(p, balance, data)
    review = round(sum(pd.review_def(data, pd.us_regulator(data).key).standard_months) / 2)
    regions = len(data.region_keys)
    # money-exact: estimate: a preview's support a month, only shown, never posted
    support = pd.area(data, p.area).sales_cents * regions * balance.pharma.scale
    # value's peak: every region's patients at the public estimate, less a contract maker's share
    peak = value.peak_cents(p, pl.estimate(p, balance)[0], balance, data, state)
    db = balance.pharma.demand
    sold = db.horizon_years * pd.MONTHS
    ramp = [1.0 - float(dmath.exp(-(i + 1) / db.ramp_months)) for i in range(sold)]
    flows: list[tuple[float, float, float]] = []
    for _, months, cost in stages:
        # money-exact: estimate: a preview only shown, never posted
        flows += [(cost / months, 0.0, 0.0)] * months
    flows += [(0.0, 0.0, 0.0)] * review
    ready = len(flows)
    flows += [(0.0, support, peak / pd.MONTHS * r) for r in ramp]
    cost_all = sum(c for _, _, c in stages)
    # money-exact: estimate: a preview only shown, never posted
    fixed = cost_all / sold + support
    margin = CENTS * sum(ramp) / sold / pd.MONTHS
    scale = fixed / margin
    chance = (v.chance_lo + v.chance_hi) / 2
    first = stages[0] if stages else None
    label = pd.indication(data, p.indication).label
    lo, hi = short_money(v.peak_lo_cents), short_money(v.peak_hi_cents)
    risk = (
        f" Counting the ones that fail, a drug that works has to sell "
        f"{short_money(scale / chance * CENTS)} a year."
        if chance > 0
        else ""
    )
    return Project(
        kind="programme",
        title=f"A drug for {label}" if p.id == 0 else p.name,
        unit="$ of peak sales a year",
        fixed_cents=fixed,
        margin_cents=margin,
        # money-exact: estimate: a preview only shown, never posted
        limit=v.peak_hi_cents / CENTS,
        limit_label="the best this market offers one drug",
        expected=peak / CENTS,
        capex_cents=round(cost_all),
        flows=tuple(flows),
        assumptions=(
            f"Its stages cost {short_money(cost_all)} if every one succeeds; a failure stops the "
            "spending there.",
            f"About {v.chance_lo:.0%} to {v.chance_hi:.0%} of such programmes reach patients."
            + risk,
            f"It would be on sale about {ready / pd.MONTHS:.0f} years from now, with peak sales "
            f"of {lo} to {hi} a year after making it.",
            f"Selling it in {regions} regions costs {short_money(support)} a month; the sums run "
            f"to {db.horizon_years} years on the market.",
        ),
        smaller=(
            Smaller(
                "stage",
                "Pay one stage at a time",
                f"The next stage costs {short_money(first[2])} over {first[1]} months; you can "
                "stop at any result.",
            ),
            Smaller(
                "partner",
                "Share it with a partner",
                "After a good result a larger drugmaker can license it or pay half for half.",
            ),
        )
        if first is not None
        else (),
    )
