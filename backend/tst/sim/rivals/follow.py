"""Incumbents' headcount follows their revenue (M72, review 12 item 23).

From 2010 each month every incumbent rival with sales, whose products are all in
`rivals.follow_revenue_categories` (those whose costs 15.1's sizing covers), moves its
workforce pools `rivals.follow_revenue_share` of the way toward the headcount its revenue
pays for: 15.1's sizing (revenue x (1 - target margin), less this month's hosting, marketing
and key people), every region's sales counted, split by its function mix. Before 2010 a game
keeps the sizes it began with (its products start with no customers: M50), and a company with
no sales keeps its pools (it is building). Pushes and cost cuts still move pools between
months. It draws nothing.
"""

from __future__ import annotations

from dataclasses import replace

from tst.sim.data_models import FUNCTIONS, Balance, GameData
from tst.sim.products.phases import product_costs_by_division
from tst.sim.rivals.models import INCUMBENT_KEY
from tst.sim.rivals.setup import (
    function_mix,
    key_people_monthly_cents,
    monthly_revenue_cents,
    sized_pools,
)
from tst.sim.state import GameState, with_pool


def follow_revenue(state: GameState, balance: Balance, data: GameData) -> GameState:
    """Month end, from 2010: each incumbent rival's pools toward its revenue's headcount."""
    share = balance.rivals.follow_revenue_share
    if state.turn < 0 or share <= 0:
        return state
    margins = {inc.name: inc.target_margin_bp for inc in data.incumbents}
    sized = frozenset(balance.rivals.follow_revenue_categories)
    for company in state.companies:
        if (
            company.is_player
            or not company.alive
            or company.parent_id is not None
            or company.rival_key[:1] != (INCUMBENT_KEY,)
            or company.name not in margins
        ):
            continue
        products = state.company_products(company.id)
        if not products or any(p.category not in sized for p in products):
            continue  # a system books costs 15.1's estimate misses (balance.yaml's comment)
        revenue = float(monthly_revenue_cents(state, company.id, data))
        if revenue <= 0:
            continue
        hosting, marketing = product_costs_by_division(state, company.id, data, balance)
        target = sized_pools(
            revenue,
            float(sum(hosting.values())),
            float(sum(marketing.values())),
            key_people_monthly_cents(state, company.id, balance),
            margins[company.name],
            function_mix(state, company.id, balance),
            balance,
            data,
        )
        for pool in state.company_pools(company.id):
            if pool.function in FUNCTIONS:
                # money-exact: ratio (headcount)
                heads = pool.headcount + share * (target[pool.function] - pool.headcount)
                state = with_pool(state, replace(pool, headcount=max(0.0, heads)))
    return state
