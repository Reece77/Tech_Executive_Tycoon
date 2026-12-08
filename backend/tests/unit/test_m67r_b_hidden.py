"""M67r-B (review 11 items 2-4, 6, 8 and 9; ruling 2): each P1's reproduction as a test. The
generic harness (tests/hidden/) covers every hidden field on a played save; these pin the
findings at function level, with the reviews' own pairs."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from tests.helpers import fresh_game, make_person, with_employee
from tst.api.rival_views import band
from tst.loader import load_all
from tst.sim.negotiation import deals, engine
from tst.sim.negotiation.models import Counterpart, DealRef, TermSpec
from tst.sim.people import approaches as ap
from tst.sim.people import contracts as pc
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.people.careers import ApproachNote
from tst.sim.rivals.models import PoachApproach
from tst.sim.rivals.strategy.models import Relation, RelationEvent
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_approach

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 10_000_000
LATE = 204  # January 2027: M62's strategies are active


def _staffed(turn: int = LATE) -> tuple[GameState, int]:
    state = fresh_game(LOADED)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), SALARY)
    state = replace(state, turn=turn)
    state, _ = careers_month(state, RngFactory(5), B, D)
    return state, pid


def _with_ambitions(state: GameState, pid: int, ambitions: tuple[str, ...]) -> GameState:
    record = state.careers.record(pid)
    assert record is not None
    return put_record(state, replace(record, ambitions=ambitions, stated=()))


def _approached(state: GameState, pid: int, offer: int, told: bool = True) -> GameState:
    rival = next(c for c in state.companies if not c.is_player)
    state = with_approach(state, PoachApproach(1, rival.id, pid, offer, state.turn))
    notes = (ApproachNote(1, told, rival.id, state.turn),)
    return state.evolve(careers=replace(state.careers, notes=notes))


def _deal(state: GameState, kind: str, **params: object) -> deals.Deal:
    rng = RngFactory(state.save_meta.master_seed)
    return deals.deal_for(state, kind, params, rng, {}, B, D)  # type: ignore[arg-type]


def _opened(ref: DealRef, state: GameState) -> engine.Negotiation:
    return engine.open_negotiation(ref, RngFactory(1), state.turn, 1.0, (), 0, B)


def _shown(neg: engine.Negotiation) -> tuple[object, ...]:
    """What the player sees of opened talks, and what Skip gives."""
    b = B.negotiation
    return neg.opening, engine.revealed(neg, b), engine.skip(neg, b).final


# --- Item 2: the rival's exact offer -----------------------------------------------------------


def test_retention_and_the_counter_preview_read_the_band_not_the_offer() -> None:
    """Review 11 C02: Skip returned 12,345,678 cents from a $120,000-$140,000 band."""
    state, pid = _staffed()
    lo, hi = deals.offer_band(12_345_678)
    one = _approached(state, pid, 12_345_678)
    other = _approached(state, pid, hi - 1)
    assert deals.offer_band(hi - 1) == (lo, hi)
    shown = [_shown(_opened(_deal(s, "retention", approach_id=1).ref, s)) for s in (one, other)]
    assert shown[0] == shown[1]
    assert 12_345_678 not in shown[0][2]  # type: ignore[operator]
    a, b = (s.approaches[0] for s in (one, other))
    assert band(one, a, LOADED) == band(other, b, LOADED)
    assert band(one, a, LOADED, salary=SALARY * 2) == band(other, b, LOADED, salary=SALARY * 2)


def test_a_counters_shown_numbers_read_the_band_not_the_offer() -> None:
    state, pid = _staffed()
    lo, _hi = deals.offer_band(13_456_789)
    pair = [_approached(state, pid, offer) for offer in (13_456_789, lo + 1)]
    refs = [_deal(s, "contract", occasion="counter", approach_id=1).ref for s in pair]
    assert refs[0].public_zones == refs[1].public_zones
    assert _shown(_opened(refs[0], pair[0])) == _shown(_opened(refs[1], pair[1]))


# --- Item 3: a contract's opening, ranges and Skip ---------------------------------------------


def test_a_contracts_shown_numbers_ignore_ambitions_and_loyalty() -> None:
    """Review 11 C03: impact against money moved the opening from $74,000 to $81,000; loyalty
    4 against 17 from $77,000 to $72,000. The true reservation still moves."""
    state, pid = _staffed(B.careers.contract.default_term)
    seen = []
    true = []
    for ambitions, loyalty in ((("impact",), 4.0), (("money",), 4.0), (("impact",), 17.0)):
        s = _with_ambitions(state, pid, ambitions)
        person = s.person(pid)
        items = tuple((k, loyalty if k == "loyalty" else v) for k, v in person.personality.items)
        s = s.evolve(
            people=tuple(
                replace(p, personality=replace(p.personality, items=items)) if p.id == pid else p
                for p in s.people
            )
        )
        s = s.evolve(reveals=tuple(r for r in s.reveals if r.person_id != pid))  # none shown
        ref = _deal(s, "contract", occasion="renewal", person_id=pid).ref
        seen.append(_shown(_opened(ref, s)))
        true.append(ref.zones)
    assert seen[0] == seen[1] == seen[2]
    assert len(set(true)) == 3


def test_skip_is_rounded_in_the_counterparts_favour_and_never_past_its_reservation() -> None:
    """Review 11 C03: Skip's unrounded midpoint gave the reservation to about 0.8%."""
    term = TermSpec("price", "Salary a year", "cents", "lower")
    who = Counterpart("A", "engineer", "Co", "person:1", person_id=1)
    ref = DealRef(
        "contract", (0, 1), "x", (term,), (1_234_567,), who, (), ((1_300_000, 1_200_000),)
    )
    state = fresh_game(LOADED)
    step = engine.step_of(1_250_000, B.negotiation)
    final = engine.skip(_opened(ref, state), B.negotiation).final
    assert final is not None and final[0] % step == 0 and final[0] >= 1_200_000
    # a public estimate below the true reservation: the reservation is never harder than the
    # public median, so the opening and Skip are public and inside the zone
    low = replace(ref, public_medians=(900_000,), public_zones=((950_000, 860_000),))
    neg = _opened(low, state)
    assert neg.hidden.reservation[0] <= neg.hidden.medians[0] < 1_200_000
    final = engine.skip(neg, B.negotiation).final
    assert final is not None and final[0] < 1_200_000 and engine.inside(neg, final)
    assert engine.inside(neg, neg.opening)


# --- Item 4: the relation score ----------------------------------------------------------------


def _related(state: GameState, score: float, events: tuple[RelationEvent, ...]) -> GameState:
    other = next(c for c in state.companies if not c.is_player)
    lo, hi = sorted((other.id, state.player.id))
    st = state.rival_strategy
    return state.evolve(
        rival_strategy=replace(st, relations=(Relation(lo, hi, score),), events=events)
    )


def test_the_hidden_relation_score_moves_only_the_reservation() -> None:
    """Review 11 C04, F06: a licence-out's Skip inverted the score exactly (-37 -> -37.000)."""
    state, _ = _staffed()
    other = next(c for c in state.companies if not c.is_player)
    term = TermSpec("price", "Price", "cents", "higher")
    who = Counterpart("B", "chief", other.name, f"company:{other.id}", company_id=other.id)
    ref = DealRef("licence_out", (1,), "x", (term,), (25_000_000,), who, ())
    shifted = [deals.relation_shift(_related(state, s, ()), ref, B) for s in (-37.0, 60.0)]
    assert shifted[0].public_medians == shifted[1].public_medians == ref.medians
    assert shifted[0].medians != shifted[1].medians  # the true zone still moves
    # what the player sees moves the shown side: a hostile bid it saw
    seen = (RelationEvent(LATE - 2, other.id, state.player.id, "hostile_bid"),)
    moved = deals.relation_shift(_related(state, -37.0, seen), ref, B)
    assert moved.public_medians is not None and moved.public_medians != ref.medians


# --- Item 8: exact money -----------------------------------------------------------------------


def test_the_reservation_is_exact() -> None:
    """Review 11 C05: `math.ceil(v * share)` on floats; now ceil(V x share) in rationals."""
    inputs = pc.Inputs(("money",), 47.3, 12.6)
    share = pc.share_fraction(inputs, "raise", pc.Package(150, True, 36), B)
    assert isinstance(share, Fraction)
    cfg = B.careers.contract
    assert Fraction(str(cfg.r_clamp.lo)) <= share <= Fraction(str(cfg.r_clamp.hi))
    state, pid = _staffed(cfg.default_term)
    res = pc.reservation_of(state, {"occasion": "renewal", "person_id": pid}, RngFactory(3), B, D)
    true = pc.share_fraction(
        pc.true_inputs(state, pid, "renewal", RngFactory(3), B), "renewal", res.package, B
    )
    assert res.true * true.denominator >= res.value * true.numerator
    assert (res.true - 1) * true.denominator < res.value * true.numerator


def test_the_offer_band_is_integer() -> None:
    for cents in (1, 4, 5, 99, 12_345_678, 10**12 + 7):
        lo, hi = deals.offer_band(cents)
        assert lo <= cents < hi and isinstance(lo, int) and isinstance(hi, int)


# --- Item 9: the told-or-not draw's key --------------------------------------------------------


def test_told_or_not_is_keyed_by_the_rivals_stable_identity() -> None:
    """Review 11 C06, F24: keyed by storage id, a renumbered rival drew differently."""
    state, pid = _staffed()
    rival = next(c for c in state.companies if not c.is_player and c.rival_key)
    outcomes = []
    for key in (rival.rival_key, (*rival.rival_key[:-1], rival.rival_key[-1] + 1)):
        s = state.evolve(
            companies=tuple(
                replace(c, rival_key=key) if c.id == rival.id else c for c in state.companies
            )
        )
        draws = []
        for n in range(12):
            t = s.evolve(turn=LATE + n)
            t = with_approach(t, PoachApproach(1, rival.id, pid, SALARY * 13 // 10, t.turn))
            done, _ = ap.decide_told(t, RngFactory(11), B)
            note = done.careers.note(1)
            assert note is not None
            draws.append(note.told)
        outcomes.append(draws)
    assert outcomes[0] != outcomes[1]  # the key, not the id, decides


def test_a_stored_negotiation_keeps_its_public_reservation() -> None:
    """The ranges' centre survives the save (a talk read back fell to the true reservation)."""
    from tst.conversations import store

    state, pid = _staffed(B.careers.contract.default_term)
    neg = _opened(_deal(state, "contract", occasion="renewal", person_id=pid).ref, state)
    assert neg.hidden.public_reservation
    assert store.load(store.dump(neg)) == neg


# --- Item 1: an untold approach and the stance ---------------------------------------------------


def test_the_poaching_stance_event_waits_for_disclosure() -> None:
    """Review 11 C01, F03: `relate(..., "poaching")` ran at every approach, told or not, and
    Rival Intelligence listed it. Now: when told; for an untold one, once it is answered."""
    from tst.sim.rivals.poaching import answer_approaches

    state, pid = _staffed()
    rival = next(c for c in state.companies if not c.is_player)
    approach = PoachApproach(1, rival.id, pid, SALARY * 13 // 10, state.turn)
    state = with_approach(state, approach)
    told_seen = untold_seen = False
    for seed in range(40):
        done, untold = ap.decide_told(state, RngFactory(seed), B)
        events = [e for e in done.rival_strategy.events if e.kind == "poaching"]
        if pid in untold:
            untold_seen = True
            assert events == []
            later = done.evolve(turn=done.turn + 1)
            answered, _ = answer_approaches(later, RngFactory(seed), B, D)
            # disclosed only by leaving: declined, it stays unknown and unrecorded
            left = answered.approaches[0].status == "accepted"
            kinds = [e.kind for e in answered.rival_strategy.events]
            assert kinds == (["poaching"] if left else [])
        else:
            told_seen = True
            assert [(e.actor_id, e.other_id) for e in events] == [(rival.id, state.player.id)]
    assert told_seen and untold_seen


# --- Item 5: morale reasons --------------------------------------------------------------------


def test_an_ambition_reason_is_neutral_unless_stated() -> None:
    """Review 11 F02 (ruling 3): `ambition:autonomy` was served with `stated` empty."""
    from tst.sim.people.reasons import REASON_WORDS, WISHES, public_key

    state, pid = _staffed()
    record = state.careers.record(pid)
    assert record is not None
    for stated, key in (((), WISHES), (("money",), "ambition:money")):
        s = put_record(state, replace(record, ambitions=("money",), stated=stated))
        assert public_key(s, pid, "ambition:money") == key
        assert public_key(s, pid, "pay") == "pay"
    assert WISHES in REASON_WORDS


# --- Item 7: a one-to-one's effects in words -----------------------------------------------------


def test_a_one_to_ones_inbox_line_gives_directions_not_amounts() -> None:
    """Review 11 F07: "morale +2.9" against "+3.5", scaled by hidden loyalty."""
    from tst.sim.talks.actions import summary_words
    from tst.sim.talks.models import Effects

    state, pid = _staffed()
    talk = opening_talk(state, pid)
    for effects in (
        Effects(morale=2.9, credibility=1.3, brand_pct=0.7, brand_months=3),
        Effects(morale=3.5, credibility=1.7, brand_pct=0.9, brand_months=3),
    ):
        words = summary_words(replace(talk, effects=effects))
        assert "morale up" in words and "credibility up" in words and "brand up" in words
        assert not any(ch.isdigit() for ch in words.split("brand up")[0].split(":", 1)[-1])
    lines = {summary_words(replace(talk, effects=Effects(morale=m))) for m in (0.6, 2.9, 3.5, 9.0)}
    assert len(lines) == 1


def opening_talk(state: GameState, pid: int) -> object:
    from tst.sim.talks import opening

    return opening.open_one_to_one(
        state, pid, RngFactory(state.save_meta.master_seed), B, D, morale_shown=60
    )
