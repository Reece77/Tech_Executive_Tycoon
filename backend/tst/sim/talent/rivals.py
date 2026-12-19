"""Rivals scout too (docs/formulas.md 69.6, M70): rivals shortlist people from the player's pool,
race the player to sign them, and approach the player's own graduates.

Only while the player has a pool or own graduates: a game without the pipeline draws nothing
here. A rival's appetite is its strategy's `poach_appetite` (67.4; 1 before strategies act). A
rival's shortlist and picks are HIDDEN; only a signing is public."""

from __future__ import annotations

from dataclasses import replace

from simcore.kernel.money import times

from tst.sim.data_models import Balance, GameData
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.models import Employment, role_ability
from tst.sim.rivals.models import PoachApproach, stream_key
from tst.sim.rivals.poaching import leave_rival
from tst.sim.rivals.strategy.archetypes import eligible, levers, poach_appetite
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_approach, with_candidate, with_employment
from tst.sim.talent import draws
from tst.sim.talent import scouts as sc
from tst.sim.talent.models import RivalShortlist


def _busy(state: GameState, person_id: int) -> bool:
    """In the player's own pipeline: an intern, a place, an open offer."""
    t = state.talent
    if any(x.person_id == person_id for x in t.interns):
        return True
    if any(p.person_id == person_id and p.status != "declined" for p in t.places):
        return True
    return any(o.candidate_id == person_id and o.status == "pending" for o in state.offers)


def _sign(
    state: GameState, rival_id: int, person_id: int, balance: Balance, data: GameData
) -> tuple[GameState, LogItem]:
    """The rival signs the prospect: a generated person leaves the game, a rival's employee
    moves to it; the player's candidacy is withdrawn."""
    from tst.sim.talent.pool import drop_people

    person = state.person(person_id)
    name = f"{person.first_name} {person.last_name}"
    log = inbox_item(
        state.turn,
        state.player.id,
        "prospect_signed_elsewhere",
        link_kind="shortlist",
        name=name,
        rival=state.company(rival_id).name,
    )
    cand = state.candidate(person_id)
    if cand is not None and cand.status == "open":
        state = with_candidate(state, replace(cand, status="withdrawn"))
    t = state.talent
    pool = tuple(e for e in t.pool if e.person_id != person_id)
    reports = tuple(r for r in t.reports if r.person_id != person_id)
    state = sc.with_talent(state, replace(t, pool=pool, reports=reports))
    old = state.employment_of(person_id)
    if old is None:
        return drop_people(state, {person_id}), log
    state = leave_rival(state, person_id, balance, data)
    emp_id, ids = state.next_ids.take("rival_employment")
    state = with_employment(
        state.evolve(next_ids=ids),
        Employment(
            id=emp_id,
            person_id=person_id,
            company_id=rival_id,
            role=old.role,
            level=old.level,
            salary_cents=times(old.salary_cents, balance.talent.rivals.graduate_offer),
            equity_bp=0,
            start_turn=state.turn,
            end_turn=None,
            status="active",
        ),
    )
    return state, log


def rivals_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, list[LogItem]]:
    t = state.talent
    player = state.player.id
    pool = [e for e in t.pool if e.company_id == player]
    graduates = [g for g in t.graduates if g.company_id == player]
    if not pool and not graduates and not t.shortlists:
        return state, []
    rb = balance.talent.rivals
    logs: list[LogItem] = []
    pool_ids = {e.person_id for e in pool}
    shortlists = [s for s in t.shortlists if s.person_id in pool_ids]
    signed: set[int] = set()
    for rival in sorted((c for c in state.rivals() if eligible(c)), key=lambda c: c.id):
        gen = draws.gen(rng, state.turn, draws.RIVALS, *stream_key(rival.id, rival.rival_key))
        appetite = poach_appetite(state, rival, balance, data)
        # 1. Shortlist one of the player's pool: the best true potential of `picks` drawn.
        u_short = float(gen.random())
        mine = {s.person_id for s in shortlists if s.rival_id == rival.id}
        own = {e.person_id for e in state.staff(rival.id)}
        open_ids = sorted(pool_ids - mine - own - signed)
        open_ids = [pid for pid in open_ids if not _busy(state, pid)]
        if u_short < rb.shortlist * appetite and open_ids:
            idx = gen.integers(len(open_ids), size=rb.picks)
            picks = [open_ids[int(i)] for i in idx]
            best = max(picks, key=lambda pid: (state.person(pid).potential_ability, -pid))
            shortlists.append(RivalShortlist(rival.id, best, state.turn))
        # 2. The race: each of the rival's shortlisted prospects may sign this month.
        for s in sorted(
            (s for s in shortlists if s.rival_id == rival.id), key=lambda s: s.person_id
        ):
            u = float(gen.random())
            if s.person_id in signed or _busy(state, s.person_id):
                continue
            entry = state.talent.entry(player, s.person_id)
            contested = entry is not None and entry.approached_turn is not None
            if u < (rb.sign_contested if contested else rb.sign):
                state, log = _sign(state, rival.id, s.person_id, balance, data)
                logs.append(log)
                signed.add(s.person_id)
        # 3. Poaching graduates: the player's own graduate with the highest true CA.
        u_grad = float(gen.random())
        if graduates and levers(state, rival, balance, data) is not None:
            state, made = _approach_graduate(state, rival.id, u_grad, appetite, balance, data)
            if made is not None:
                from tst.sim.rivals.decisions import approach_note

                logs.append(approach_note(state, made))
    kept = tuple(
        sorted(
            (s for s in shortlists if s.person_id not in signed),
            key=lambda s: (s.rival_id, s.person_id),
        )
    )
    state = sc.with_talent(state, replace(state.talent, shortlists=kept))
    return state, logs


def _approach_graduate(
    state: GameState,
    rival_id: int,
    u: float,
    appetite: float,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, PoachApproach | None]:
    rb = balance.talent.rivals
    if u >= rb.graduate_poach * appetite:
        return state, None
    pending = {a.person_id for a in state.approaches if a.status in ("pending", "accepted")}
    best = None
    best_ca = -1.0
    for g in state.talent.graduates:
        e = state.employment_of(g.person_id)
        if e is None or e.status != "active" or g.person_id in pending:
            continue
        ca = role_ability(state.person(g.person_id).skills, data.role(e.role))
        if ca > best_ca:
            best, best_ca = e, ca
    if best is None:
        return state, None
    approach_id, ids = state.next_ids.take("approach")
    made = PoachApproach(
        id=approach_id,
        rival_id=rival_id,
        person_id=best.person_id,
        offer_cents=times(best.salary_cents, rb.graduate_offer),
        made_turn=state.turn,
    )
    return with_approach(state.evolve(next_ids=ids), made), made
