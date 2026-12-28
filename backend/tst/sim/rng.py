"""Derived, seeded random streams (ADR-0002); since M56 (SC-3) sim-core's, on TST's table.

Each save stores one 64-bit master seed. A generator for a given turn and subsystem is
derived from it on demand, so no generator state is ever persisted, and adding a stream
never changes the draws of an existing one.
"""

from __future__ import annotations

import hashlib
from types import MappingProxyType
from typing import Final

import numpy as np
from simcore.kernel import rng as _core
from simcore.kernel.errors import InvalidSeedError, UnknownStreamError
from simcore.kernel.rng import StreamTable

# TST's own rows (M56, SC-3; sim-core SC-0002). Append-only. Never renumber or reuse an id: that
# would change every save's outcomes. Ids 1-19 and 99 are sim-core's core streams, with TST's
# names and meanings (people_gen 1 ... poach 19, misc 99; TST's `board` is the alias of core
# `governance` 17); 4, 5, 15, 16 and 18 stay TST's through `legacy_reserved`.
# M67r-A (review 11 #35, F42): where a key below names a data list's index (a region, good,
# category, foundry, regulator ...), that part is now the entry's `text_key`; ADR-0013's
# rows give each stream's key as built.
OWN_ROWS: Final = MappingProxyType(
    {
        "market": 4,
        "rivals": 5,
        "product_dev": 15,  # key (product_id,): monthly development noise (M3, ADR-0017)
        "finance": 16,  # key (safe_id,) or (round_id, text_key(firm)): investors' answers (M4)
        "rival_spawn": 18,  # key (text_key(category),): founding rival startups (M5, 15.4)
        "entrants": 20,  # key (text_key(entrant name),): a scheduled entrant's people (M8, 18.7)
        "macro": 21,  # key (text_key(indicator),), downturns (text_key("downturn"),) (M10)
        "rival_region": 22,  # key (startup_id,): a rival startup's founding region (M9, 19.6)
        "supply": 26,  # key (text_key(good),): component indexes and shocks after 2025 (M12a)
        "facility": 27,  # key (facility_id,): data-centre outages (M12a, 22.5)
        "research": 23,  # key (project_id,): breakthroughs and dead ends (M11, 21.3)
        "rival_research": 24,  # key (*rival key,): a researching rival's breakthroughs (M11, 21.6)
        "lead_reveal": 25,  # key (observer, company_id, text_key(domain)): a lead's offset (M11)
        "manufacturing": 30,  # key (facility_id,): assembly-plant yield noise (M12b, 26.2)
        "era_window": 31,  # key (era_index,): a future era's scheduled month, turn 0 (M12b, 26.4)
        "ipo": 33,  # key (company_id,): an IPO's book demand at pricing (M13, 25.2)
        # key (company_id,): a listed company's sentiment shock and analysts' targets (M13, 25.3)
        "market_sentiment": 34,
        # 35: reserved for lane B (M13)
        "pitch": 36,  # key (person_id,): an executive's quarterly pitch and quality draws (M13b)
        "mna": 37,  # key: the target's stable rival key, or (company_id,) for the player (M14)
        "integration": 38,  # key (person_id,): acquired people's monthly flight (M14)
        "rival_mna": 39,  # key: the acquirer's stable rival key (M14)
        # key (company_id,) for the player, the rival's stable key for a rival: press moments'
        # reminders, rival CEOs' statements and jabs (M14b, 29.4); 41-42 reserved for lane B
        "press": 40,
        "scenario": 43,  # key (index,): a historical scenario's staff, start month (M15b, 30.3)
        # key: the company's stable rival key, or (company_id,) for the player's companies:
        # stake purchases' price impact, minority complaints, board reviews (M16, 31)
        "group": 45,
        "founder_life": 46,  # key (company_id,): scandal draws (M24, 32.5)
        # key (0, text_key(good)) for a commodity, (1, text_key(region)) for power: prices after
        # 2025 and shocks; (2, offtake_id) for a supplier's breach draw (M17, 33.1, 33.3, 33.5)
        "commodity": 47,
        # key (text_key(region), block index[, tag]): hidden deposits at game start (M18, 34.1)
        "geology": 48,
        # key (tag, ...): desk studies (0, study), surveys (1, project), sampling (2, project),
        # holes (3, text_key(region), block index, hole), estimates (4, project), studies
        # (5, project, level), permits (6, project), protests (7, project), sales (8, project),
        # minor events (9, project) (M18, 34.2-34.3)
        "exploration": 49,
        # key (tag, facility id): a refinery's capex overrun (0), incident (1), power curb (2)
        # and an incident answer's legal draw (3) (M20, 36.1, 36.4)
        "refining": 51,
        # key (facility id, tag[, ...]): a mine's construction months (0), overrun (1), grade
        # noise (2), accident (3), choices' draws (4) (M19, 35.2-35.4); refining 51 is M20's
        "mining": 50,
        # key (text_key(region),): after 2025, nationalization and export-ban events, one
        # generator a region a month drawing a uniform per commodity, then kind and months
        # (M19, 35.4)
        "region_risk": 52,
        # key: (0, trade_id) an insider trade's investigation, (1, stake_id) a concealed
        # conflict's discovery, (2,) the family office's monthly noise, (3,) its manager
        # (M26, 37.2-37.4)
        "personal": 53,
        # key: (0, facility id) a fab's capex overrun, (1, facility id) its yield noise, and at
        # turn 0 (2, text_key(node)) a future node's price and capital, (3, text_key(foundry),
        # text_key(node)) a rival foundry's lag to it, (4, text_key(foundry)) its yearly capacity
        # growth that year (M21, 38.1-38.3)
        "fab": 54,
        # key (0,): the month's tension draws after 2025 (a normal, then escalation, détente
        # and rule uniforms); (1, licence id): a licence decision; (2, company id): an entity
        # listing (M22, 39.1-39.3)
        "geopolitics": 55,
        "automation": 56,  # M27a (formulas.md 40.3)
        "world": 57,  # M28 (formulas.md 41); 56 is M27a's automation
        # M36 (formulas.md 45; 58 is M31's platforms): (founder_id, member_index) a member's
        # generation; (founder_id, 0, k) life events of kind k; (person_id, 1) a child's
        # development; (founder_id, 2) a health step-back; (founder_id, 3, n) an action's draw
        "family": 59,
        "platforms": 58,  # M31 (formulas.md 44): developers, gatekeepers, rivals, standards
        # M32 (formulas.md 46): (0, text_key(region), tag) grid outages and the carbon, intensity
        # and queue path; (1, facility) a plant's overrun and forced outages; (2, entry) a queued
        # project's connection; (3, text_key(plant type)) the learning and SMR-era draws; (4,
        # text_key(chain company)) a rival producer's December plant decision
        "power": 60,
        # M34 (formulas.md 48): (0, text_key(regulator), *company key) investigations opening; (1,
        # case id, k) a case; (2, order id, k) an appeal; (3, text_key(regulator), year) strictness
        "regulation": 62,
        # M33 (formulas.md 47): (0, text_key(generation)) the quarter's allocation jitter;
        # (1, company id, stage index, attempt) a programme's draws and overrun; (2,
        # text_key(foundry)) a Chinese foundry's own EUV-class tools' month
        "equipment": 61,
        # M38 (formulas.md 49): (0, text_key(region)[, text_key(level)]) a region's EV-share
        # speed and approvals, (0, text_key("learning_rate")) the learning rate; (1, product_id,
        # text_key(region)) autonomy incidents; (2, facility) a cell plant's overrun and yield;
        # (3, rival key) rival refreshes
        "vehicles": 63,
        # M41 (formulas.md 50): (0, study_id) a study's result; (1, submission_id) a review's
        # length and outcome; (2, facility or company) inspections and recalls; (3, product_id)
        # post-market signals; (4, text_key(health regulator)) seeded review drift after 2025
        "medical": 64,
        # M37 (formulas.md 52): (0, series, *key) a data series' seeded continuation past its
        # last entry; (1, *rival key, year) a rival leader's retirement and successor; (2,
        # person_id, year) a founder's or family member's mortality; (3, category, year) entrants
        "dynasty": 65,
        # M39 (formulas.md 53): (0, text_key(region), year) installations' growth after 2025, (0,
        # text_key("home_window")) the home humanoid window; (1, zone_id, text_key(city)) a zone's
        # incidents; (2, text_key(region), zone_id) a permit; (3, text_key(operator)) rival entries
        "robotics": 66,
        # M42 (formulas.md 55): (0, programme_id) a molecule's hidden efficacy and safety; (1,
        # programme_id, stage, attempt) a readout; (2, review_id, k) a review, (2, review_id, 3,
        # text_key(region)) a reliance; (3, ...) reserved; (4, rival, year) rivals' pipelines;
        # (5, year) seeded rules; (6, year, k) assets for licence; (7, kind, id, k) inspections
        # and recalls; (8, id, text_key(region)) an HTA's length
        "pharma": 67,
        # M40 (formulas.md 56): (0, year) rivals' growth and (0, 0) the debris month; (1, product,
        # flight) a flight's failure, (1, 0, constellation, n) a bought launch's; (2,
        # text_key(region), company) a licence decision; (3, ...) a grounding's length and an
        # event's answer
        "space": 68,
        # M44 (formulas.md 57): (0, text_key(government), year) seeded budgets and tenders; (1,
        # tender_id, round) rivals' bids, award tie-breaks and protests; (2, person_id) a staff
        # clearance, (2, 0, facility_id) a facility's; (3, contract_id, month) overruns and task
        # orders; (4, company_id, turn) staff reactions
        "defence": 69,
        # M47 (formulas.md 58.2): (kind index, *deal key) a counterpart's hidden zone, patience,
        # priorities, openness and revealed-range offsets, drawn at the month the talks open
        "negotiation": 70,
        # M48 (formulas.md 59): (text_key(kind), meeting turn) speakers' hidden priorities,
        # receptiveness, askers and an investor day's investors; (text_key("call"), 0, analyst)
        # at the listing month, an analyst's name and focus
        "meetings": 71,
        # M49 (formulas.md 61): (kind index, subject id, turn) a journalist's or person's
        # hidden reactions, the questions drawn and the founder's or delegate's factor, at the
        # month the talk opens; (kind index, subject id, turn, 1) a rival approach's retention
        # draw when a one-to-one ends
        "talks": 72,
        # M53 (formulas.md 62): (0, 0, year, region key) a region's subscription growth after
        # 2025; (0, 1) 6G's first month; (0, 2, area key, n, ...) an area's seeded auctions; (0, 3,
        # area) a seeded ban; (1, auction key, year) an auction's rivals' values when it runs
        # (never stored); keys are text_key()s of data keys (M57r-A)
        "telecom": 73,
        # M54 (formulas.md 64.1-64.3; ADR-0013's table): (0, *bank key, month) a bank's run
        # chance and its withdrawn share; (1, region key, year, month) a region's catastrophe and
        # its losses; (2, *bank key, year) a stress test's shock; (3, ...) reserved (never drawn);
        # (4, region key, year) a region's seeded growth after 2025 (never stored before they
        # happen); a bank key is (*owner's stable key, region key, ordinal) (M57r-A)
        "finserv": 74,
        # M54 (formulas.md 64.4, ADR-0025): (region key, month) a region's rate index step from
        # fx.applies_from (the walk's shock and its jump)
        "fx": 75,
        # M55 (formulas.md 65): (0, title id) a title's audience at release (never stored before
        # it); (1, person id, title id, n) a lead's reaction to the title's n-th overrule, cut or
        # move; (2, text_key(region), year) seeded strikes and divest-or-ban laws after 2025; (3, 0,
        # year) a format era's arrival, (3, 1, year) a console generation's, (3, 2, year, ...)
        # yearly growth; (4, year, n) the n-th creative lead on offer that year (the person, then
        # creative, vision and the hidden ego and loyalty)
        "media": 76,
        # M63 (formulas.md 68): (0, person id) at turn 0, a person's ambitions; (1, person id,
        # month, kind) a reaction or decision draw (0 the stated wish, 1 a raise request, 2
        # reserved: a broken promise's reaction, not drawn); (2, rival company id, person id,
        # month) whether a person tells the player of a rival's approach. 77 is M62's `strategy`
        "careers": 78,
        # M62 (formulas.md 67): (1, *rival key, month, reaction index) a reaction's draw (price
        # war 0, copy 1 then the copy's launch delay, buy a threat 2, research programme 3).
        # Keys are stable rival keys (`stream_key`, review 10 ruling 3)
        "strategy": 77,
        # M62: (0, year, *rival key) the yearly review's switch draw, then its choice of the next
        # strategy (78 is M63's `careers`)
        "strategy_review": 79,
        # M62: (2, year, *rival key) the analysts' guess noise for that rival that year, drawn
        # with January's turn (67.6)
        "strategy_guess": 80,
        # M70 (formulas.md 69): (0, scout id, person id) a report's bias and offsets, drawn once;
        # (1, scout id, month) a scout's finds; (2, text_key(university key), year) a university's
        # class; (3, company id, person id, month) a graduate place's answer; (4, *rival key,
        # month) a rival's scouting. The brief named 80, which M62's `strategy_guess` holds
        "talent": 81,
        # M76 (formulas.md 70.1): (0, company id, area index, month) a delegate's proposal of a
        # deputy for its area, drawn only when the area has none
        "succession": 82,
        # M77 (formulas.md 71): the board's year. (0, company id, year) January's expectations;
        # (1, company id, month) a request. The brief named the stream `board`, which is core
        # id 17 (directors), so it is `board_year`
        "board_year": 83,
    }
)

# The table TST's every generator uses: sim-core's core rows, TST's own, and `board` for core 17.
TABLE: Final = StreamTable.build(OWN_ROWS, aliases={"board": "governance"}, legacy_reserved=True)
# The names TST draws on and their ids (ADR-0013's table): the core names TST uses, under its
# own name for 17, and its own rows. sim-core's `governance` is the same id as `board` and is
# not a TST name.
CORE_NAMES: Final = (
    "people_gen",
    "hiring",
    "morale",
    "events",
    "founder",
    "growth",
    "reveal",
    "tags",
    "resign",
    "retire",
    "actions",
    "delegate",
    "board",
    "poach",
    "misc",
)
STREAM_IDS: Final = MappingProxyType(
    {name: TABLE.id_of(name) for name in sorted((*CORE_NAMES, *OWN_ROWS), key=TABLE.id_of)}
)

# The derivation is sim-core's (`simcore.kernel.rng`, TST's own to the bit; its determinism corpus
# records TST's rows): SeedSequence(master seed, (turn_key(turn), stream id, *key)), with
# ADR-0024's negative-turn mapping. Re-exported for TST's callers.
MAX_SEED: Final = _core.MAX_SEED
NEGATIVE_TURN_BASE: Final = _core.NEGATIVE_TURN_BASE
turn_key = _core.turn_key

# M72 (review 12, R12-32; ADR-0024 amendment): a spawn key with a negative turn or key part is
# packed so that it can meet no other. numpy packs each part into 32-bit words with no length
# marker, so sim-core's NEGATIVE_TURN_BASE + |turn| (words [|turn|, 1]) made stream(-t, X, *k)
# people_gen's stream(t, id(X), *k). Here every part of such a key is SIGNED_PART_BASE plus
# 2|p| (plus 1 when negative): three words [2|p| + sign, high, 1], so its second word is 0 (from
# the turn), which no key from 0 has (its second word is a stream id, from 1), and every part has
# the same length. Keys from 0 at turns from 0 keep sim-core's derivation: a 2010 game is
# unchanged. Raised for sim-core 0.7 (a length-prefixed derivation new starts opt into).
SIGNED_PART_BASE: Final = 2**64  # tunable-exempt: derivation constant, never change it


def signed_part(part: int) -> int:
    """A turn or key part in a spawn key that has a negative one (M72)."""
    return SIGNED_PART_BASE + 2 * abs(part) + (1 if part < 0 else 0)


TEXT_KEY_BYTES: Final = 6  # tunable-exempt: derivation constant (48 bits), never change it


def text_key(text: str) -> int:
    """A stable integer key part for a data key (a region's, a category's, a market's), for
    draws that belong to that entity (ADR-0013 amendment, M57r-A): the first 48 bits of the
    text's BLAKE2b digest, so it never depends on a file's order or a list position."""
    digest = hashlib.blake2b(text.encode("utf-8"), digest_size=TEXT_KEY_BYTES).digest()
    return int.from_bytes(digest, "big")


class RngFactory(_core.RngFactory):
    """sim-core's factory on TST's table: generators keyed by (turn, stream name, *entity keys).

    ADR-0013: every call site uses its own stream name, and draws that belong to one entity
    pass that entity's id as a key, so they do not depend on iteration order.
    """

    __slots__ = ()

    def __init__(self, master_seed: int, table: StreamTable = TABLE) -> None:
        super().__init__(master_seed, table, exact=True)

    def stream(self, turn: int, name: str, *key: int) -> np.random.Generator:
        """sim-core's `stream` (`derive` on the table's id) with its checks inline, as TST's
        own was before M56 (decision 15: about 1,900 streams a late month). The seed was checked
        once by `__init__`; the generator is sim-core's derivation, unchanged.

        M67r-A (decision 19; sim-core 0.6, SC-0020): `exact=True`, so every stream is sim-core's
        `ExactGenerator` on the same `PCG64`: `normal`, `standard_normal` and `poisson` give the
        same bits on Windows and Linux (numpy's call the platform's C maths library on rare
        paths). `tests/unit/test_m35a_dmath.py` bans numpy's other C-library distributions."""
        ids = self._table.ids
        if name not in ids:
            raise UnknownStreamError(f"unknown RNG stream {name!r}; register it")
        if isinstance(turn, bool) or not isinstance(turn, int):
            raise InvalidSeedError(f"turn must be an int, got {type(turn).__name__}")
        if not -NEGATIVE_TURN_BASE < turn < NEGATIVE_TURN_BASE:
            raise InvalidSeedError(f"turn out of range for an RNG stream: {turn}")
        for part in key:
            if isinstance(part, bool) or not isinstance(part, int):
                raise InvalidSeedError(f"stream keys must be ints, got {key!r}")
            if part <= -NEGATIVE_TURN_BASE:
                raise InvalidSeedError(f"stream key out of range: {key!r}")
        if turn >= 0 and (not key or min(key) >= 0):
            spawned = (turn, ids[name], *key)
        else:
            spawned = (signed_part(turn), ids[name], *(signed_part(p) for p in key))
        seq = np.random.SeedSequence(entropy=self._master_seed, spawn_key=spawned)
        return self.generator_type(np.random.PCG64(seq))
