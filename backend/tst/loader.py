"""Read and validate backend/data YAML (ADR-0008). Lives outside tst.sim on purpose.

Callers load once at startup and pass `Balance` and `GameData` into the sim.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from tst.advisor.config import ADVISOR_FILE, DEFAULT_ADVISOR, AdvisorConfig
from tst.history_coverage import coverage_problems
from tst.mods.overlay import canonical_hash, merge
from tst.profile.data import ACHIEVEMENTS_FILE, AchievementDef, AchievementsFile
from tst.sim.calendar import HISTORY_START_TURN, HISTORY_START_YEAR, TURN_ZERO, turn_to_ym
from tst.sim.commodities.config import (
    CommoditiesFile,
    CommoditiesHistoryFile,
    PowerHistoryFile,
    SuppliersFile,
)
from tst.sim.data_models import (
    INSTRUMENTS,
    MENTOR_TAG,
    ORG_TAGS,
    Account,
    BackgroundsFile,
    Balance,
    CategoriesFile,
    CitiesFile,
    ComputeIndexFile,
    EntrantsFile,
    GameData,
    InboxTemplatesFile,
    IncumbentsFile,
    InterestsFile,
    InvestorsFile,
    MacroHistory,
    NamesFile,
    PersonalityFile,
    RegionsFile,
    RolesFile,
    Scenario,
    SkillsFile,
    TagsFile,
)
from tst.sim.dynasty.frontier import with_slowdown
from tst.sim.dynasty.markets import with_maturity
from tst.sim.dynasty.nodes import with_successors
from tst.sim.equipment.config import EquipmentFile
from tst.sim.events.data import EventTemplate, EventTemplatesFile, template_problems
from tst.sim.exploration.config import GeologyFile
from tst.sim.fabs import nodes as nd
from tst.sim.fabs.config import NodesFile
from tst.sim.facilities.config import ComponentsHistoryFile
from tst.sim.finserv.config import BANK_SEGMENTS, INS_SEGMENTS, PAY_SEGMENTS, FinservFile
from tst.sim.founder.models import PERSONAL_ACCOUNTS, PERSONAL_PREFIX
from tst.sim.fx.config import FxFile
from tst.sim.geopolitics.config import (
    BLOCS,
    CountriesFile,
    ExportControlsFile,
    TariffSchedule,
    TariffsFile,
)
from tst.sim.government.config import GovernmentFile
from tst.sim.ledger import ENGINE_ACCOUNTS
from tst.sim.markets.longrun import with_long_run
from tst.sim.markets_public.config import BanksFile
from tst.sim.media.config import MediaFile
from tst.sim.medical.config import MedicalFile
from tst.sim.mining.config import NationalizationHistory
from tst.sim.modes.config import HistoricalScenario
from tst.sim.modes.tutorial_config import TUTORIAL_PREFIX, TutorialFile
from tst.sim.org.voice_data import VoicesFile
from tst.sim.people.careers_config import NoncompeteFile
from tst.sim.pharma.config import PharmaFile
from tst.sim.platforms.config import PlatformsFile
from tst.sim.power.config import PowerFile
from tst.sim.regulation.config import RegulationFile
from tst.sim.research.data import ErasFile, TechFrontierFile
from tst.sim.rivals.strategy.config import RivalsFile
from tst.sim.robotics.config import HUMANOID_SEGMENTS, INDUSTRIAL_SEGMENTS, RoboticsFile
from tst.sim.space.config import BROADBAND_SEGMENTS, EO_SEGMENTS, LAUNCH_SEGMENTS, SpaceFile
from tst.sim.talent.config import UniversitiesFile
from tst.sim.telecom.config import (
    BANDS,
    CARRIER_SEGMENTS,
    FIXED_SEGMENTS,
    MOBILE_SEGMENTS,
    OWN_SUPPLIER,
    TelecomFile,
)
from tst.sim.vehicles.config import LEVELS, VehiclesFile
from tst.sim.world.config import ChainCompaniesFile

POLY_TOLERANCE = 1e-9  # tunable-exempt: float tolerance
SHARE_TOLERANCE = 1e-6  # tunable-exempt: shares that split 1
FIRST_HISTORY_YEAR = HISTORY_START_YEAR  # M50: the data's first year (the earliest start)
LAST_HISTORY_YEAR = 2025  # tunable-exempt: history holds to December 2025
CENTS_PER_DOLLAR = 100  # tunable-exempt: unit conversion
CELL_PRICE_TOLERANCE = (
    0.06  # tunable-exempt: battery_cells history is vehicles.yaml's to 0.1 dollar
)
BALANCE_FILE = "balance.yaml"
SCENARIOS_FILE = "scenarios.yaml"
ACCOUNTS_FILE = "accounts.yaml"
SKILLS_FILE = "skills.yaml"
PERSONALITY_FILE = "personality.yaml"
INTERESTS_FILE = "interests.yaml"
REGIONS_FILE = "regions.yaml"
ROLES_FILE = "roles.yaml"
TAGS_FILE = "tags.yaml"
BACKGROUNDS_FILE = "backgrounds.yaml"
NAMES_FILE = "names.yaml"
INBOX_FILE = "inbox_templates.yaml"
CATEGORIES_FILE = "categories.yaml"
INCUMBENTS_FILE = "incumbents.yaml"
INVESTORS_FILE = "investors.yaml"
MACRO_HISTORY_FILE = "macro_history.yaml"  # M10 (formulas.md 20.1); folds in climate.yaml
COMPUTE_INDEX_FILE = "compute_index.yaml"  # M8 (formulas.md 18.6)
ENTRANTS_FILE = "entrants.yaml"  # M8 (formulas.md 18.7)
CITIES_FILE = "cities.yaml"  # M9 (formulas.md 19.1)
COMPONENTS_FILE = "components_history.yaml"  # M12a (formulas.md 22.4)
TECH_FILE = "tech_frontier.yaml"  # M11 (formulas.md 21.1-21.3)
ERAS_FILE = "eras.yaml"  # M11 (formulas.md 21.4)
BANKS_FILE = "banks.yaml"  # M13 (formulas.md 25.2)
VOICES_FILE = "exec_voices.yaml"  # M13b (formulas.md 27.2)
COMMODITIES_FILE = "commodities.yaml"  # M17 (formulas.md 33.1)
COMMODITY_HISTORY_FILE = "commodities_history.yaml"  # M17 (formulas.md 33.1)
POWER_HISTORY_FILE = "power_history.yaml"  # M17 (formulas.md 33.5)
SUPPLIERS_FILE = "suppliers.yaml"  # M17 (formulas.md 33.4)
GEOLOGY_FILE = "geology.yaml"  # M18 (formulas.md 34.1)
NATIONALIZATION_FILE = "nationalization_history.yaml"  # M19 (formulas.md 35.4)
NODES_FILE = "nodes.yaml"  # M21 (formulas.md 38.1, 38.3)
COUNTRIES_FILE = "countries.yaml"  # M22 (formulas.md 39.1)
CONTROLS_FILE = "export_controls.yaml"  # M22 (39.2)
TARIFFS_FILE = "tariffs.yaml"  # M22 (39.3)
CHAIN_FILE = "chain_companies.yaml"  # M28 (formulas.md 41.1)
PLATFORMS_FILE = "platforms.yaml"  # M31 (formulas.md 44)
POWER_FILE = "power.yaml"  # M32 (formulas.md 46)
REGULATION_FILE = "regulation.yaml"  # M34 (formulas.md 48)
MEDICAL_FILE = "medical.yaml"  # M41 (formulas.md 50)
EQUIPMENT_FILE = "equipment.yaml"  # M33 (formulas.md 47)
VEHICLES_FILE = "vehicles.yaml"  # M38 (formulas.md 49)
ROBOTICS_FILE = "robotics.yaml"  # M39 (formulas.md 53)
GOVERNMENT_FILE = "government.yaml"  # M44 (formulas.md 57)
PHARMA_FILE = "pharma.yaml"  # M42 (formulas.md 55)
SPACE_FILE = "space.yaml"  # M40 (formulas.md 56)
TELECOM_FILE = "telecom.yaml"  # M53 (formulas.md 62)
FINSERV_FILE = "finance_services.yaml"  # M54 (formulas.md 64.1-64.3, 64.5)
FX_FILE = "fx_history.yaml"  # M54 (formulas.md 64.4, ADR-0025)
MEDIA_FILE = "media.yaml"  # M55 (formulas.md 65)
RIVALS_FILE = "rivals.yaml"  # M62 (formulas.md 67)
TUTORIAL_FILE = "tutorial.yaml"  # M65: the tutorial campaign's chapters
UNIVERSITIES_FILE = "universities.yaml"  # M70 (formulas.md 69.5)
NONCOMPETE_FILE = "noncompete.yaml"  # M77 (formulas.md 71.4)
EVENTS_DIR = "events"  # M6: event templates, one file per category (formulas.md 16.4)
DATA_FILES = (
    ACCOUNTS_FILE,
    BANKS_FILE,
    BACKGROUNDS_FILE,
    BALANCE_FILE,
    CATEGORIES_FILE,
    CHAIN_FILE,
    CITIES_FILE,
    COMMODITIES_FILE,
    COMMODITY_HISTORY_FILE,
    COMPONENTS_FILE,
    COMPUTE_INDEX_FILE,
    ENTRANTS_FILE,
    EQUIPMENT_FILE,
    ERAS_FILE,
    VOICES_FILE,
    GEOLOGY_FILE,
    INBOX_FILE,
    INCUMBENTS_FILE,
    INVESTORS_FILE,
    PLATFORMS_FILE,
    POWER_FILE,
    VEHICLES_FILE,
    ROBOTICS_FILE,
    GOVERNMENT_FILE,
    PHARMA_FILE,
    SPACE_FILE,
    TELECOM_FILE,
    FINSERV_FILE,
    FX_FILE,
    MEDIA_FILE,
    RIVALS_FILE,
    REGULATION_FILE,
    MEDICAL_FILE,
    INTERESTS_FILE,
    MACRO_HISTORY_FILE,
    NATIONALIZATION_FILE,
    COUNTRIES_FILE,
    CONTROLS_FILE,
    TARIFFS_FILE,
    NAMES_FILE,
    NODES_FILE,
    PERSONALITY_FILE,
    POWER_HISTORY_FILE,
    REGIONS_FILE,
    ROLES_FILE,
    SCENARIOS_FILE,
    SKILLS_FILE,
    SUPPLIERS_FILE,
    TAGS_FILE,
    TECH_FILE,
    TUTORIAL_FILE,
    UNIVERSITIES_FILE,
    NONCOMPETE_FILE,
)


class DataLoadError(Exception):
    """Seed or balance data is missing or invalid. Raised at startup, never mid-game."""


GLOSSARY_FILE = "glossary.yaml"  # UI definitions (M7b): not game data, so not hashed
GLOSSARY_TEXT_MAX = 320  # characters: one or two sentences in plain words


class GlossaryFile(BaseModel):
    """Term id -> definition for every KPI label and table column header (M7b)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    terms: dict[str, str]

    @model_validator(mode="after")
    def _check(self) -> GlossaryFile:
        for key, text in self.terms.items():
            if not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z0-9_]+)?", key):
                raise ValueError(f"term {key!r}: lower-case words joined by _ (one optional .)")
            if not text.strip() or len(text) > GLOSSARY_TEXT_MAX:
                raise ValueError(f"term {key!r}: 1 to {GLOSSARY_TEXT_MAX} characters")
        return self


@dataclass(frozen=True, slots=True)
class LoadedData:
    balance: Balance
    game_data: GameData
    hashes: dict[str, str]  # file name -> SHA-256 hex digest (line endings normalized)
    glossary: dict[str, str] = field(default_factory=dict)  # M7b tooltips
    advisor: AdvisorConfig = DEFAULT_ADVISOR  # M25: the Explain panel and Ask why (unhashed)
    achievements: tuple[AchievementDef, ...] = ()  # M25: the profile's (unhashed)
    # M25 (section 3): the data-editor mod merged in, the hash of the merged data files and a
    # copy of the overlay; all None for the base data, which then loads exactly as before.
    mod_name: str | None = None
    mod_hash: str | None = None
    mod_overlay: dict[str, Any] | None = None


# libyaml's parser where PyYAML has it (its wheels do on every platform CI runs): the same
# documents as the pure-Python SafeLoader, about 10x faster (tests/unit/test_yaml_loader.py).
# Saving a mod validates every data file, and the pure parser had grown to most of that time.
_SAFE: type[yaml.SafeLoader] = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def safe_load(text: str | bytes) -> Any:
    """yaml.safe_load with the C parser where available (identical results)."""
    return yaml.load(text, Loader=_SAFE)


class _UniqueKeyLoader(_SAFE):
    """SafeLoader that rejects duplicate mapping keys instead of silently keeping the last."""


def _construct_mapping(loader: _UniqueKeyLoader, node: yaml.MappingNode) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        mapping[key] = loader.construct_object(value_node, deep=True)
    return mapping


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def file_hash(raw: bytes) -> str:
    """SHA-256 of a data file with CRLF normalized, so a Windows checkout hashes the same."""
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def _read(path: Path) -> tuple[Any, bytes]:
    if not path.is_file():
        raise DataLoadError(f"{path.name}: file not found at {path}")
    raw = path.read_bytes()
    try:
        return yaml.load(raw, Loader=_UniqueKeyLoader), raw
    except yaml.YAMLError as exc:
        raise DataLoadError(f"{path.name}: invalid YAML: {exc}") from exc


def _tutorial(file: TutorialFile) -> TutorialFile:
    """M65: each chapter keyed "tutorial/<key>", the key its scenario game is played under."""
    chapters = tuple(c.model_copy(update={"key": TUTORIAL_PREFIX + c.key}) for c in file.chapters)
    return file.model_copy(update={"chapters": chapters})


def _validate[M: BaseModel](model: type[M], data: Any, file: str) -> M:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or '<root>'}: {err['msg']}"
            for err in exc.errors()
        )
        raise DataLoadError(f"{file}: {details}") from exc


def _list_of(data: Any, key: str, file: str) -> list[Any]:
    if not isinstance(data, dict) or set(data) != {key}:
        raise DataLoadError(f"{file}: expected a single top-level key {key!r}")
    items = data[key]
    if not isinstance(items, list):
        raise DataLoadError(f"{file}: {key!r} must be a list")
    return items


def _check_against_balance(balance: Balance, data: GameData) -> None:
    """Checks that need both balance.yaml and the seed files."""
    regions = set(data.region_keys)
    if set(balance.people.region_weights) != regions:
        raise DataLoadError(
            f"{BALANCE_FILE}: people.region_weights must cover exactly {sorted(regions)}"
        )
    if balance.founder.default_region not in regions:
        raise DataLoadError(
            f"{BALANCE_FILE}: founder.default_region {balance.founder.default_region!r} "
            "is not in regions.yaml"
        )
    if data.cities and not data.has_city(balance.geo.default_hq_city):
        raise DataLoadError(
            f"{BALANCE_FILE}: geo.default_hq_city {balance.geo.default_hq_city!r} "
            "is not in cities.yaml"
        )
    tag_keys = {t.key for t in data.tags}
    missing_tags = sorted({*ORG_TAGS, MENTOR_TAG, *balance.relationships.tag_push} - tag_keys)
    if missing_tags:
        raise DataLoadError(f"{TAGS_FILE}: org rules need tags {missing_tags} (formulas.md 13)")
    sales = sorted(s.key for s in data.segments if s.reach == "sales")
    if sorted(balance.products.seller_rate) != sales:
        raise DataLoadError(
            f"{BALANCE_FILE}: products.seller_rate must cover exactly the sales segments {sales}"
        )
    missing_product_tags = sorted(set(balance.products.tag) - tag_keys)
    if missing_product_tags:
        raise DataLoadError(f"{TAGS_FILE}: product rules need tags {missing_product_tags} (11.10)")
    segment_keys = {s.key for s in data.segments}
    unknown_segments = sorted(set(balance.macro.confidence_segments) - segment_keys)
    if unknown_segments:  # M10 (20.1)
        raise DataLoadError(
            f"{BALANCE_FILE}: macro.confidence_segments {unknown_segments} are not segments"
        )
    for instrument in INSTRUMENTS:  # M10 (20.3): someone must lend each instrument
        if not any(lender.instrument == instrument for lender in data.lenders):
            raise DataLoadError(f"{INVESTORS_FILE}: no lender offers {instrument}")
    for scenario in data.scenarios:
        total = scenario.cap_table.total
        if total != balance.finance.initial_fd_shares:
            raise DataLoadError(
                f"{SCENARIOS_FILE}: {scenario.id!r} cap_table holds {total} shares, expected "
                f"finance.initial_fd_shares = {balance.finance.initial_fd_shares}"
            )
    if balance.board.director_role not in {r.key for r in data.roles}:
        raise DataLoadError(
            f"{BALANCE_FILE}: board.director_role {balance.board.director_role!r} "
            "is not in roles.yaml"
        )
    skills = set(data.skill_keys)  # M8 (formulas.md 18.3)
    for key, seat in balance.exec_seats.seats.items():
        if bad := sorted(set(seat.weights) - skills):
            raise DataLoadError(f"{BALANCE_FILE}: exec_seats.seats.{key} unknown skills {bad}")
    missing_mix = sorted({c.key for c in data.categories} - set(balance.rivals.function_mix))
    if missing_mix:
        raise DataLoadError(f"{BALANCE_FILE}: rivals.function_mix misses categories {missing_mix}")
    rv = balance.rivals  # M5 (formulas.md 15)
    roles = {r.key for r in data.roles}
    bad_roles = sorted(set(rv.function_roles.values()) - roles)
    if bad_roles:
        raise DataLoadError(f"{BALANCE_FILE}: rivals.function_roles {bad_roles} not in roles.yaml")
    cats = {c.key for c in data.categories}
    if set(rv.function_mix) != cats:
        raise DataLoadError(
            f"{BALANCE_FILE}: rivals.function_mix must cover exactly {sorted(cats)}"
        )
    related = balance.strategy.copy_.related  # M72: copy.related names categories
    if bad_related := sorted({c for k, v in related.items() for c in (k, *v)} - cats):
        raise DataLoadError(f"{BALANCE_FILE}: strategy.copy.related {bad_related} unknown")
    if bad_follow := sorted(set(rv.follow_revenue_categories) - cats):  # M72
        raise DataLoadError(
            f"{BALANCE_FILE}: rivals.follow_revenue_categories {bad_follow} unknown"
        )
    wages = data.macro_history.wages if data.macro_history is not None else None
    if wages is not None:  # M72: every role in exactly one wage family (macro_history.yaml)
        listed = {r for keys in wages.families.values() for r in keys}
        if listed != {r.key for r in data.roles}:
            raise DataLoadError(
                f"macro_history.yaml: wages.families must list every role once: "
                f"{sorted(listed ^ {r.key for r in data.roles})}"
            )
    for inc in data.incumbents:
        if inc.personality not in rv.weights:
            raise DataLoadError(
                f"{INCUMBENTS_FILE}: {inc.name!r} personality {inc.personality!r} is not one of "
                f"{sorted(rv.weights)}"
            )
    _check_facilities(balance, data)
    _check_conglomerate(balance, data)
    _check_family(balance, data)
    founder = balance.founder
    for bg in data.backgrounds:
        spent = sum(bg.default_allocation.values())
        if spent != founder.skill_points:
            raise DataLoadError(
                f"{BACKGROUNDS_FILE}: {bg.key!r} default_allocation spends {spent} points, "
                f"expected founder.skill_points = {founder.skill_points}"
            )
        if any(points < 0 for points in bg.default_allocation.values()):
            raise DataLoadError(f"{BACKGROUNDS_FILE}: {bg.key!r} allocates negative points")
        for skill in data.skill_keys:
            value = (
                founder.skill_base + bg.default_allocation.get(skill, 0) + bg.bonuses.get(skill, 0)
            )
            if value > founder.skill_cap:
                raise DataLoadError(
                    f"{BACKGROUNDS_FILE}: {bg.key!r} puts {skill} at {value}, "
                    f"above founder.skill_cap = {founder.skill_cap}"
                )


def _check_family(balance: Balance, data: GameData) -> None:
    """M36 (45.3, 45.6): estate tax for every region; the education and mentoring skills."""
    regions = set(data.region_keys)
    if set(balance.estate_tax) != regions:
        raise DataLoadError(f"{BALANCE_FILE}: estate_tax must cover exactly {sorted(regions)}")
    fb = balance.family
    named = {*fb.mentor_skills, *fb.education.mba_skills}
    for skills in fb.education.degree_skills.values():
        named.update(skills)
    unknown = sorted(named - set(data.skill_keys))
    if unknown:
        raise DataLoadError(f"{BALANCE_FILE}: family skills {unknown} are not in skills.yaml")


def _check_conglomerate(balance: Balance, data: GameData) -> None:
    """M43: every product category and facility kind is reported in an industry, and every
    account an industry lists is a revenue or expense account."""
    where = f"{BALANCE_FILE}: conglomerate.industries"
    industries = balance.conglomerate.industries
    categories = {c for i in industries for c in i.categories}
    if missing := sorted({c.key for c in data.categories} - categories):
        raise DataLoadError(f"{where}: categories {missing} are in no industry")
    kinds = {k for i in industries for k in i.facility_kinds}
    if missing := sorted(set(balance.facility.kinds) - kinds):
        raise DataLoadError(f"{where}: facility kinds {missing} are in no industry")
    pnl = {a.code for a in data.accounts if a.type in ("revenue", "expense")}
    if bad := sorted({a for i in industries for a in i.accounts} - pnl):
        raise DataLoadError(f"{where}: accounts {bad} are not revenue or expense accounts")


def _check_facilities(balance: Balance, data: GameData) -> None:
    """M12a (formulas.md 22): facility kinds name known goods, roles and skills; the
    capacity market exists and is marked as one."""
    goods = {g.key for g in data.components.goods} if data.components else set()
    roles = {r.key for r in data.roles}
    for key, kind in balance.facility.kinds.items():
        where = f"{BALANCE_FILE}: facility.kinds.{key}"
        if kind.input_good not in goods:
            raise DataLoadError(
                f"{where}: input_good {kind.input_good!r} is not in {COMPONENTS_FILE}"
            )
        refined = {r.output_good for r in balance.refining.recipes.values() if r.kind == key}
        if (
            kind.generic
            and kind.output_good not in balance.compute.goods
            and kind.output_good != balance.hardware.output_good
            and kind.output_good not in refined  # M20: a refinery makes its recipe's good
            and key not in vehicle_kinds(balance)  # M38: cells and charging are 49's
            and key != balance.robotics.depot_kind  # M39: a depot serves robotaxis (53.3)
            and key != balance.space.plant_kind  # M40: satellites are tst.sim.space's (56.2)
            and key not in balance.telecom.kinds  # M53: networks are tst.sim.telecom's (62.1)
            and key != balance.talent.training.centre_kind  # M70: a centre teaches (69.7)
        ):
            raise DataLoadError(
                f"{where}: output_good {kind.output_good!r} is not in compute.goods"
            )
        if bad := sorted(set(kind.staff_roles) - roles):
            raise DataLoadError(f"{where}: staff_roles {bad} are not in {ROLES_FILE}")
        if kind.staff_skill not in data.skill_keys:
            raise DataLoadError(f"{where}: staff_skill {kind.staff_skill!r} is not a skill")
    _check_hardware(balance, data, goods)
    _check_commodities(balance, data)
    if problems := refining_problems(balance, data, goods, roles):
        raise DataLoadError(f"{BALANCE_FILE}: refining: " + "; ".join(problems))
    key = balance.compute.capacity_category
    capacity = [c.key for c in data.categories if c.capacity_market]
    if capacity != [key]:
        raise DataLoadError(
            f"{CATEGORIES_FILE}: the one capacity_market category must be compute.capacity_category"
            f" {key!r}, found {capacity}"
        )


def refining_problems(
    balance: Balance, data: GameData, components: set[str], roles: set[str]
) -> list[str]:
    """M20 (formulas.md 36): recipes run known refinery kinds on known goods; derived goods
    are priced off commodities; curbs name regions; the process domain exists."""
    rb = balance.refining
    problems: list[str] = []
    commodities = {g.key for g in data.commodities.goods} if data.commodities else set()
    known = commodities | set(rb.goods)
    for key, spec in rb.goods.items():
        if spec.source not in commodities:
            problems.append(f"goods.{key}: source {spec.source!r} is not a commodity")
        if spec.allocation_from is not None and spec.allocation_from not in components:
            problems.append(f"goods.{key}: allocation_from {spec.allocation_from!r} is unknown")
        poly = spec.priced_by == "divisor" and spec.source == "polysilicon"
        if poly and abs(spec.value - balance.commodity.semi_poly_multiple) > POLY_TOLERANCE:
            problems.append(f"goods.{key}: the divisor must be commodity.semi_poly_multiple")
    for key, r in rb.recipes.items():
        if r.kind not in balance.facility.kinds:
            problems.append(f"recipes.{key}: kind {r.kind!r} is not in facility.kinds")
        if r.output_good not in known:
            problems.append(f"recipes.{key}: output_good {r.output_good!r} is unknown")
        if r.input_good is not None and r.input_good not in known:
            problems.append(f"recipes.{key}: input_good {r.input_good!r} is unknown")
    for kind in rb.kinds:
        if (
            kind in balance.facility.kinds
            and not set(balance.facility.kinds[kind].staff_roles) <= roles
        ):
            problems.append(f"facility.kinds.{kind}: staff roles are unknown")
    regions = set(data.region_keys)
    if bad := sorted(set(rb.curb.monthly) - regions):
        problems.append(f"curb.monthly: unknown regions {bad}")
    if bad := sorted({c.region for c in rb.curb.history} - regions):
        problems.append(f"curb.history: unknown regions {bad}")
    if data.tech is not None and rb.domain not in {d.key for d in data.tech.domains}:
        problems.append(f"domain {rb.domain!r} is not in tech_frontier.yaml")
    return problems


def _check_commodities(balance: Balance, data: GameData) -> None:
    """M17 (formulas.md 33): the commodity files agree on the goods, in the same order; the
    mixes, volatilities and suppliers name known goods; power covers every region, in
    regions.yaml order; power is paid by known facility kinds."""
    if data.commodities is None or data.commodity_history is None:
        return
    keys = [g.key for g in data.commodities.goods]
    if [g.key for g in data.commodity_history.goods] != keys:
        raise DataLoadError(
            f"{COMMODITY_HISTORY_FILE}: goods must be {COMMODITIES_FILE}'s, in the same order"
        )
    cb = balance.commodity
    if sorted(cb.vol) != sorted(keys):
        raise DataLoadError(f"{BALANCE_FILE}: commodity.vol must cover exactly {keys}")
    components = {g.key for g in data.components.goods} if data.components else set()
    for good, mix in cb.mixes.items():
        if good not in components:
            raise DataLoadError(
                f"{BALANCE_FILE}: commodity.mixes.{good} is not in {COMPONENTS_FILE}"
            )
        if bad := sorted(set(mix.weights) - set(keys)):
            raise DataLoadError(f"{BALANCE_FILE}: commodity.mixes.{good} names {bad}")
    if data.power_history is not None:
        if [r.key for r in data.power_history.regions] != list(data.region_keys):
            raise DataLoadError(
                f"{POWER_HISTORY_FILE}: regions must be {REGIONS_FILE}'s, in the same order"
            )
        base = data.power_history.region(balance.power.base_region)
        if any(v != 1.0 for v, _ in base.years.values()):
            raise DataLoadError(f"{POWER_HISTORY_FILE}: the base region must be 1.0 every year")
    if bad := sorted(set(balance.power.paid_by) - set(balance.facility.kinds)):
        raise DataLoadError(f"{BALANCE_FILE}: power.paid_by names unknown kinds {bad}")
    if data.suppliers is not None:
        regions = set(data.region_keys)
        for s in data.suppliers.suppliers:
            if s.region not in regions:
                raise DataLoadError(f"{SUPPLIERS_FILE}: {s.key!r} region {s.region!r}")
            if bad := sorted(set(s.goods) - set(keys)):
                raise DataLoadError(f"{SUPPLIERS_FILE}: {s.key!r} sells unknown goods {bad}")
        for good in keys:
            if not any(good in s.goods for s in data.suppliers.suppliers):
                raise DataLoadError(f"{SUPPLIERS_FILE}: no supplier sells {good!r}")


def _check_hardware(balance: Balance, data: GameData, goods: set[str]) -> None:
    """M12b (formulas.md 26): hardware and chips name known goods, categories, chip types,
    cities and segments."""
    hw, ch = balance.hardware, balance.chips
    categories = {c.key: c for c in data.categories}
    where = f"{BALANCE_FILE}: hardware"
    if hw.plant_kind not in balance.facility.kinds:
        raise DataLoadError(f"{where}.plant_kind {hw.plant_kind!r} is not a facility kind")
    if balance.facility.kinds[hw.plant_kind].output_good != hw.output_good:
        raise DataLoadError(f"{where}.plant_kind must make hardware.output_good")
    market = categories.get(hw.capacity_category)
    if market is None or not market.assembly_market:
        raise DataLoadError(f"{where}.capacity_category must be an assembly_market category")
    if [c.key for c in data.categories if c.assembly_market] != [hw.capacity_category]:
        raise DataLoadError(f"{CATEGORIES_FILE}: one assembly_market category, {where}'s")
    for key, bom in hw.bom.items():
        cat = categories.get(key)
        if cat is None or not cat.sells_units or cat.family == "chips":
            raise DataLoadError(f"{where}.bom.{key}: not a unit-sale category (chips excluded)")
        if bom.good not in goods:
            raise DataLoadError(f"{where}.bom.{key}: good {bom.good!r} not in {COMPONENTS_FILE}")
        if bom.chip_type not in ch.types:
            raise DataLoadError(
                f"{where}.bom.{key}: chip_type {bom.chip_type!r} not in chips.types"
            )
    for cat in data.categories:
        if cat.sells_units and cat.family != "chips" and cat.key not in hw.bom:
            raise DataLoadError(f"{where}.bom: no bill of materials for {cat.key!r}")
        if cat.chip_type is not None and cat.chip_type not in ch.types:
            raise DataLoadError(f"{CATEGORIES_FILE}: {cat.key!r} chip_type not in chips.types")
        for seg, follows in (cat.growth_follows or {}).items():
            if bad := sorted(set(follows) - set(categories)):
                raise DataLoadError(f"{CATEGORIES_FILE}: {cat.key}.growth_follows.{seg} {bad}")
    if data.cities and hw.contract.cheap_city not in {c.key for c in data.cities}:
        raise DataLoadError(f"{where}.contract.cheap_city is not in {CITIES_FILE}")
    if ch.good not in goods:
        raise DataLoadError(f"{BALANCE_FILE}: chips.good {ch.good!r} not in {COMPONENTS_FILE}")
    chip_types = {c.chip_type for c in data.categories if c.chip_type is not None}
    if chip_types != set(ch.types):
        raise DataLoadError(f"{BALANCE_FILE}: chips.types must each have one chip category")
    for c in data.categories:
        if c.family == "chips" and ch.price_segment not in c.segment_keys:
            raise DataLoadError(f"{CATEGORIES_FILE}: {c.key!r} lacks chips.price_segment")


def geology_problems(balance: Balance, data: GameData) -> list[str]:
    """M18 (34.1): geology.yaml's regions are regions.yaml's, and the geologist role exists."""
    problems: list[str] = []
    if data.geology is None:
        return problems
    regions = set(data.region_keys)
    if set(data.geology.regions) != regions:
        problems.append(
            f"regions must be exactly regions.yaml's: missing "
            f"{sorted(regions - set(data.geology.regions))}, unknown "
            f"{sorted(set(data.geology.regions) - regions)}"
        )
    if balance.exploration.geologist_role not in {r.key for r in data.roles}:
        problems.append(
            f"exploration.geologist_role {balance.exploration.geologist_role!r} not in roles.yaml"
        )
    return problems


SPECIAL_DESTINATIONS: Final = ("all", "affiliates")  # export_controls.yaml `to` words (39.2)


def power_problems(balance: Balance, data: GameData) -> list[str]:
    """M32 (46): power.yaml covers every region in regions.yaml's order, names known countries
    and facility kinds, and balance power.* covers every plant type and region."""
    pf = data.power
    if pf is None:
        return []
    problems: list[str] = []
    if [r.key for r in pf.regions] != list(data.region_keys):
        problems.append(f"regions must be {REGIONS_FILE}'s, in the same order")
    if set(pf.others) != set(data.region_keys):
        problems.append("others must name every region")
    if bad := sorted(set(pf.draws) - set(balance.facility.kinds)):
        problems.append(f"draws name unknown facility kinds {bad}")
    if bad := sorted(set(balance.power.paid_by) - set(pf.draws)):
        problems.append(f"power.paid_by kinds {bad} need a draw")
    countries = {c.key for c in data.countries.countries} if data.countries else None
    if countries is not None:
        for p in pf.producers:
            if p.country not in countries:
                problems.append(f"producer {p.key}: unknown country {p.country!r}")
        for key, o in pf.others.items():
            if o.country not in countries:
                problems.append(f"others.{key}: unknown country {o.country!r}")
    if data.chain_companies is not None:
        taken = {c.key for c in data.chain_companies.companies}
        if clash := sorted(taken & {p.key for p in pf.producers}):
            problems.append(f"producer keys clash with {CHAIN_FILE}: {clash}")
    pb = balance.power
    types = {t.key for t in pf.plant_types}
    for name, table in (
        ("plants.overrun", pb.plants.overrun),
        ("plants.overrun_delay", pb.plants.overrun_delay),
        ("plants.learning", pb.plants.learning),
        ("plants.outages_a_year", pb.plants.outages_a_year),
        ("plants.outage_months", pb.plants.outage_months),
        ("plants.firm_share", pb.plants.firm_share),
        ("plants.load_share", pb.plants.load_share),
    ):
        if set(table) != types:
            problems.append(f"power.{name} must cover exactly {sorted(types)}")
    regions = set(data.region_keys)
    for name, rtable in (
        ("carbon.drift", pb.carbon.drift),
        ("carbon.start_rate", pb.carbon.start_rate),
        ("carbon.decarbonise", pb.carbon.decarbonise),
    ):
        if set(rtable) != regions:
            problems.append(f"power.{name} must cover exactly the regions")
    if pb.ppa.years.lo < 1:
        problems.append("power.ppa.years must be at least 1")
    return problems


def equipment_problems(balance: Balance, data: GameData) -> list[str]:
    """M33 (47): equipment.yaml's nodes, countries and suppliers are known; the programme's
    domain is a tech_frontier.yaml domain; `equipment.start` is the month after the history."""
    ef = data.equipment
    if ef is None:
        return []
    problems: list[str] = []
    if data.nodes is not None:
        known = set(data.nodes.node_keys())
        for g in ef.generations:
            if bad := sorted(set(g.nodes) - known):
                problems.append(f"generation {g.key}: unknown nodes {bad}")
    if data.countries is not None:
        countries = {c.key for c in data.countries.countries}
        named = {*ef.buyer_countries.values(), *(s.country for s in ef.suppliers)}
        named |= {c for rule in ef.controls for c in rule.to}
        if bad := sorted(named - countries):
            problems.append(f"unknown countries {bad}")
    if data.chain_companies is not None:
        makers = {s.key for s in ef.suppliers}
        if bad := sorted({m.key for m in data.chain_companies.equipment_makers} - makers):
            problems.append(f"chain_companies.yaml equipment_makers: not suppliers {bad}")
    if data.tech is not None and balance.equipment.programme.domain not in {
        d.key for d in data.tech.domains
    }:
        problems.append(f"programme domain {balance.equipment.programme.domain!r} is not a domain")
    if balance.equipment.start_turn != nd.HISTORY_END + 1:
        problems.append("equipment.start must be the month after the history (2026-01)")
    return problems


def platforms_problems(balance: Balance, data: GameData) -> list[str]:
    """M31 (44): platforms.yaml names known regions, categories and owners; every region has a
    share row for every year of the history; balance's app categories and segments exist."""
    pf = data.platforms
    if pf is None:
        return []
    problems: list[str] = []
    regions = set(data.region_keys)
    categories = {c.key: c for c in (*data.categories, *data.pseudo_categories)}
    owners = {c.name for c in data.incumbents}
    first, last = HISTORY_START_YEAR, turn_to_ym(pf.history_end_turn)[0]  # M50: from 2008
    for p in pf.platforms:
        if p.owner is not None and p.owner not in owners:
            problems.append(f"platform {p.key}: owner {p.owner!r} is not in incumbents.yaml")
        if p.regions and set(p.regions) - regions:
            problems.append(f"platform {p.key}: unknown regions")
        if set(p.first_party) - set(categories):
            problems.append(f"platform {p.key}: first_party names unknown categories")
    if set(pf.user_shares) != regions:
        problems.append(f"user_shares must list exactly the regions {sorted(regions)}")
    for region, years in pf.user_shares.items():
        if missing := sorted(set(range(first, last + 1)) - set(years)):
            problems.append(f"user_shares {region}: missing years {missing}")
    for rule in pf.fee_rules:
        if rule.region is not None and rule.region not in regions:
            problems.append(f"fee rule {rule.platform} {rule.from_}: unknown region")
    if set(pf.region_parts) - regions:
        problems.append("region_parts names unknown regions")
    for s in pf.standards:
        if s.category not in categories:
            problems.append(f"standard {s.key}: unknown category")
    pb = balance.platforms
    for key, app in pb.app_categories.items():
        if key not in categories:
            problems.append(f"platforms.app_categories: unknown category {key!r}")
        elif set(app.segments) - set(categories[key].segment_keys):
            problems.append(f"platforms.app_categories.{key}: unknown segments")
    if "os" not in categories or not categories["os"].pseudo:
        problems.append("categories.yaml needs the `os` pseudo-category")
    if pb.start_turn != pf.history_end_turn + 1:
        problems.append("platforms.start must be the month after platforms.yaml's history_end")
    return problems


def regulation_problems(balance: Balance, data: GameData) -> list[str]:
    """M34 (48): regulation.yaml names known regions, parts, companies, platforms and
    currencies; its history ends with platforms.yaml's; `regulation.start` is the month after."""
    rf = data.regulation
    if rf is None:
        return []
    problems: list[str] = []
    regions = set(data.region_keys)
    owners = {c.name for c in data.incumbents}
    parts = data.platforms.region_parts if data.platforms is not None else {}
    keys = {p.key for p in data.platforms.platforms} if data.platforms is not None else set()
    for r in rf.regulators:
        if r.region not in regions:
            problems.append(f"regulator {r.key}: unknown region {r.region!r}")
        elif r.part is not None and r.part not in parts.get(r.region, {}):
            problems.append(f"regulator {r.key}: unknown part {r.part!r} of {r.region}")
    for g in rf.regimes:
        if g.currency not in balance.regulation.fx:
            problems.append(f"regime {g.key}: currency {g.currency} has no regulation.fx rate")
    for d in rf.designations:
        if d.company is not None and d.company not in owners:
            problems.append(f"designation of {d.label}: {d.company!r} is not in incumbents.yaml")
        if d.platform is not None and d.platform not in keys:
            problems.append(f"designation of {d.label}: unknown platform {d.platform!r}")
    for c in rf.cases:
        if c.company is not None and c.company not in owners:
            problems.append(f"case {c.key}: {c.company!r} is not in incumbents.yaml")
        if c.currency not in balance.regulation.fx:
            problems.append(f"case {c.key}: currency {c.currency} has no regulation.fx rate")
    if data.platforms is not None and rf.history_end_turn != data.platforms.history_end_turn:
        problems.append("history_end must be platforms.yaml's")
    if balance.regulation.start_turn != rf.history_end_turn + 1:
        problems.append("regulation.start must be the month after regulation.yaml's history_end")
    return problems


def medical_problems(balance: Balance, data: GameData) -> list[str]:
    """M41 (50): medical.yaml's sub-categories are categories.yaml's family medical; routes,
    reliance and coverage name known health regulators and regions; history ends with the
    regulators' (regulation.yaml)."""
    mf = data.medical
    if mf is None:
        return []
    problems: list[str] = []
    rf = data.regulation
    health = {r.key: r for r in rf.health_regulators} if rf is not None else {}
    regions = set(data.region_keys)
    parts = data.platforms.region_parts if data.platforms is not None else {}
    for r in health.values():
        if r.region not in regions:
            problems.append(f"health regulator {r.key}: unknown region {r.region}")
        if r.part is not None and r.part not in parts.get(r.region, {}):
            problems.append(f"health regulator {r.key}: unknown part {r.part} of {r.region}")
    medical = {c.key for c in data.categories if c.medical}
    if missing := sorted(medical - {s.key for s in mf.subcategories}):
        problems.append(f"no sub-category for medical categories {missing}")
    for s in mf.subcategories:
        if s.key not in medical:
            problems.append(f"sub-category {s.key} is not a family medical category")
    for route in mf.routes:
        if route.regulator not in health:
            problems.append(f"route {route.key}: unknown health regulator {route.regulator}")
    for rel in mf.reliance:
        if rel.region not in regions:
            problems.append(f"reliance: unknown region {rel.region}")
        if bad := sorted(set(rel.relies_on) - set(health)):
            problems.append(f"reliance {rel.region}: unknown regulators {bad}")
    for cov in mf.coverage:
        if cov.region != "other" and cov.region not in regions:
            problems.append(f"coverage: unknown region {cov.region}")
    if rf is not None and mf.history_end != rf.history_end:
        problems.append("medical.yaml history_end must be regulation.yaml's")
    return problems


def world_problems(balance: Balance, data: GameData) -> list[str]:
    """M28 (41.1): every chain company is a supplier selling a commodity in December 2025 or a
    foundry, sits in a known country, and no good's named shares exceed 1 in any month."""
    from tst.sim.world.config import FOUNDRY_GOOD
    from tst.sim.world.data import named_shares

    chain = data.chain_companies
    if chain is None:
        return []
    problems: list[str] = []
    if data.suppliers is None or data.nodes is None or data.commodities is None:
        return ["needs suppliers.yaml, nodes.yaml and commodities.yaml"]
    if data.countries is None:
        return ["needs countries.yaml"]
    goods = {g.key for g in data.commodities.goods}
    foundries = {f.key for f in data.nodes.foundries}
    suppliers = {s.key for s in data.suppliers.suppliers}
    countries = {c.key for c in data.countries.countries}
    if bad := sorted(set(chain.world_supply) ^ goods):
        problems.append(f"world_supply must name exactly the commodities: {bad}")
    every = goods | {FOUNDRY_GOOD}
    for name, table in (
        ("demand_growth", chain.demand_growth),
        ("build_months", chain.build_months),
        ("others", chain.others),
    ):
        if bad := sorted(set(table) ^ every):
            problems.append(f"{name} must name every commodity and {FOUNDRY_GOOD}: {bad}")
    if bad := sorted(c.key for c in chain.companies if c.key not in suppliers | foundries):
        problems.append(f"companies that are neither suppliers nor foundries: {bad}")
    if bad := sorted(foundries - {c.key for c in chain.companies}):
        problems.append(f"foundries without an entry: {bad}")
    for c in chain.companies:
        country = c.country or data.countries.sites.get(c.key)
        if country is None or country not in countries:
            problems.append(f"{c.key}: no known country")
    if bad := sorted({o.country for o in chain.others.values()} - countries):
        problems.append(f"others in unknown countries: {bad}")
    from tst.sim.world.data import specs

    rivals = {c.name for c in data.incumbents} | {e.name for e in data.entrants}
    if bad := sorted(s.name for s in specs(data) if s.name in rivals):
        problems.append(f"chain companies named as rivals: {bad} (give them a name)")
    if bad := sorted(set(balance.world.groups.security_goods) - goods):
        problems.append(f"world.groups.security_goods not commodities: {bad}")
    for good in sorted(goods):
        for turn in range(HISTORY_START_TURN, balance.world.start_turn):  # M50: from 2008
            if sum(named_shares(data, good, turn).values()) > 1.0 + 1e-9:
                problems.append(f"{good}: named shares above 1 in turn {turn}")
                break
    return problems


def geopolitics_problems(balance: Balance, data: GameData) -> list[str]:
    """M22 (formulas.md 39): countries cover every region and city; rules and tariffs name
    known actors, goods and destinations; controlled commodities exist."""
    if data.countries is None or data.controls is None or data.tariffs is None:
        return []
    gb = balance.geopolitics
    problems: list[str] = []
    countries = data.countries
    keys = {c.key for c in countries.countries}
    regions = set(data.region_keys)
    if bad := sorted({c.region for c in countries.countries} - regions):
        problems.append(f"countries in unknown regions {bad}")
    if missing := sorted(regions - {c.region for c in countries.countries}):
        problems.append(f"regions without countries {missing}")
    for city in data.cities:
        if city.country is None:
            problems.append(f"city {city.key}: no country")
        elif city.country not in keys:
            problems.append(f"city {city.key}: unknown country {city.country!r}")
        elif countries.country(city.country).region != city.region:
            problems.append(f"city {city.key}: {city.country} is not in {city.region}")
    sites = set(balance.hardware.contract.manufacturers) | set(balance.chips.contract.foundries)
    if data.suppliers is not None:
        sites |= {s.key for s in data.suppliers.suppliers}
    if bad := sorted(set(countries.sites) - sites):
        problems.append(f"sites: unknown suppliers {bad}")
    actors = keys | set(BLOCS)
    destinations = actors | set(SPECIAL_DESTINATIONS)
    commodities = {g.key for g in data.commodities.goods} if data.commodities else set()
    for key, good in gb.goods.items():
        if good.kind == "commodity" and good.commodity not in commodities:
            problems.append(f"goods.{key}: commodity {good.commodity!r} is unknown")
        if bad := sorted(set(good.chip_types) - set(balance.chips.types)):
            problems.append(f"goods.{key}: unknown chip types {bad}")
    for rule in (*data.controls.rules, *data.controls.seeded):
        if rule.actor not in actors:
            problems.append(f"rule {rule.key}: unknown actor {rule.actor!r}")
        if bad := sorted(set(rule.goods) - set(gb.goods)):
            problems.append(f"rule {rule.key}: unknown goods {bad}")
        if bad := sorted(set(rule.countries) - destinations):
            problems.append(f"rule {rule.key}: unknown destinations {bad}")
    categories = {c.key for c in data.categories}
    for tariff_good, cats in gb.tariff_goods.items():
        if bad := sorted(set(cats) - categories):
            problems.append(f"tariff_goods.{tariff_good}: unknown categories {bad}")
    for t in data.tariffs.schedules:
        if t.origin not in actors or t.market not in actors:
            problems.append(f"tariff {t.key}: unknown origin or market")
        if bad := sorted(set(t.goods) - set(gb.tariff_goods)):
            problems.append(f"tariff {t.key}: unknown goods {bad}")
    if bad := sorted(set(gb.local_partner.categories) - categories):
        problems.append(f"local_partner: unknown categories {bad}")
    if bad := sorted(set(gb.local_partner.countries) - keys):
        problems.append(f"local_partner: unknown countries {bad}")
    if bad := sorted(set(gb.actor_regions) - set(BLOCS)) + sorted(
        set(gb.actor_regions.values()) - regions
    ):
        problems.append(f"actor_regions: unknown {bad}")
    if data.commodities is not None:
        for g in data.commodities.goods:
            if countries.by_name(g.top_country) is None:
                problems.append(f"commodity {g.key}: top_country {g.top_country!r} is unknown")
    return problems


def mining_problems(balance: Balance, data: GameData) -> list[str]:
    """M19 (35): mining's commodities, skills and roles exist, and every history event names
    a region and an explorable commodity."""
    problems: list[str] = []
    mb = balance.mining
    if data.geology is not None:
        known = {c.key for c in data.geology.commodities}
        if bad := sorted(set(mb.strategic) ^ known):
            problems.append(f"mining.strategic must name geology.yaml's commodities: {bad}")
        for e in data.nationalization.events if data.nationalization else ():
            if e.commodity is not None and e.commodity not in known:
                problems.append(f"{e.title}: unknown commodity {e.commodity!r}")
    regions = set(data.region_keys)
    for e in data.nationalization.events if data.nationalization else ():
        if e.region not in regions:
            problems.append(f"{e.title}: unknown region {e.region!r}")
    if bad := sorted(set(mb.staff_skills) - set(data.skill_keys)):
        problems.append(f"mining.staff_skills {bad} are not skills")
    if "mine" in balance.facility.kinds:
        roles = {r.key for r in data.roles}
        if bad := sorted(set(balance.facility.kinds["mine"].staff_roles) - roles):
            problems.append(f"facility.kinds.mine staff_roles {bad} are not roles")
    return problems


def fab_problems(balance: Balance, data: GameData) -> list[str]:
    """M21 (38): rival foundries sit in known regions and back known contract foundries; the
    fab kind's roles exist; the materials name known goods; the EUV tools good exists."""
    problems: list[str] = []
    if data.nodes is None:
        return problems
    regions = set(data.region_keys)
    foundries = set(balance.chips.contract.foundries)
    for f in data.nodes.foundries:
        if f.region not in regions:
            problems.append(f"foundry {f.key!r}: unknown region {f.region!r}")
        if f.contract not in foundries:
            problems.append(f"foundry {f.key!r}: {f.contract!r} is not in chips.contract.foundries")
    fm = balance.fab.materials
    if fm.substrate_good not in balance.refining.goods:
        problems.append(
            f"fab.materials.substrate_good {fm.substrate_good!r} is not a refining good"
        )
    if data.commodities is not None:
        known = {c.key for c in data.commodities.goods}
        if bad := sorted(set(fm.mix) - known):
            problems.append(f"fab.materials.mix: unknown commodities {bad}")
    if "fab" in balance.facility.kinds:
        roles = {r.key for r in data.roles}
        if bad := sorted(set(balance.facility.kinds["fab"].staff_roles) - roles):
            problems.append(f"facility.kinds.fab staff_roles {bad} are not roles")
    if data.components is not None and EUV_GOOD not in {g.key for g in data.components.goods}:
        problems.append(f"{COMPONENTS_FILE} has no {EUV_GOOD!r} good")
    return problems


EUV_GOOD = "euv_tools"  # M21 (38.2): components_history.yaml key of EUV tools


def research_problems(balance: Balance, data: GameData) -> list[str]:
    """M11 (21): domains' skills, categories, eras' domains and boosts, and personalities
    all name things the other files define."""
    problems: list[str] = []
    if data.tech is None:
        return problems
    skills = set(data.skill_keys)
    domains = {d.key for d in data.tech.domains}
    categories = {c.key for c in data.categories}
    for d in data.tech.domains:
        if bad := sorted(set(d.research_skill) - skills):
            problems.append(f"domain {d.key!r}: unknown skills {bad}")
    if bad := sorted(set(data.tech.tech_weights) - categories):
        problems.append(f"tech_weights: unknown categories {bad}")
    for era in data.eras.eras:
        if era.domain not in domains:
            problems.append(f"era {era.key!r}: unknown domain {era.domain!r}")
        for b in era.boosts:
            if b.category not in categories:
                problems.append(f"era {era.key!r}: unknown category {b.category!r}")
            elif b.segments and (
                bad := sorted(set(b.segments) - set(data.category(b.category).segment_keys))
            ):
                problems.append(f"era {era.key!r}: {b.category} has no segments {bad}")
    if bad := sorted(set(data.eras.base_growth) - categories):
        problems.append(f"base_growth: unknown categories {bad}")
    opened: list[str] = []
    for era in data.eras.history_eras:  # M50b (60.5)
        if era.domain not in domains:
            problems.append(f"history era {era.key!r}: unknown domain {era.domain!r}")
        if bad := sorted(set(era.opens) - categories):
            problems.append(f"history era {era.key!r}: unknown categories {bad}")
        opened += era.opens
    if twice := sorted({c for c in opened if opened.count(c) > 1}):
        problems.append(f"history eras: categories opened twice {twice}")
    opening = {c: e for e in data.eras.history_eras for c in e.opens}
    for inc in data.incumbents:  # M50b: no product on sale before its category opens
        for p in inc.products:
            opener = opening.get(p.category)
            if opener and opener.historical and (p.launched or (0, 0)) < opener.historical:
                problems.append(
                    f"{inc.name} {p.name}: launched before {opener.key} opens {p.category}"
                )
    names = {c.name for c in data.incumbents}
    for inc in data.incumbents:  # M50b (60.6): an exit merges into a named company
        if inc.exit_into is not None and inc.exit_into not in names:
            problems.append(f"{inc.name}: exit_into {inc.exit_into!r} is not an incumbent")
    if bad := sorted(set(balance.rivals.weights) - set(balance.rnd.rival.weights)):
        problems.append(f"rnd.rival.weights: no weight for {bad}")
    return problems


def automation_problems(balance: Balance, data: GameData) -> list[str]:
    """M27a (40): every area names known roles, skills, KPIs and a rule the engine has."""
    from tst.sim.automation.config import KPIS, RULES

    problems: list[str] = []
    roles = {r.key for r in data.roles}
    skills = set(data.skill_keys)
    for key, area in balance.automation.areas.items():
        if bad := sorted(set(area.roles) - roles):
            problems.append(f"automation area {key!r}: unknown roles {bad}")
        if bad := sorted(set(area.weights) - skills):
            problems.append(f"automation area {key!r}: unknown skills {bad}")
        if bad := sorted(set(area.kpis) - KPIS):
            problems.append(f"automation area {key!r}: unknown KPIs {bad}")
        if area.rule not in RULES:
            problems.append(f"automation area {key!r}: no rule {area.rule!r}")
    return problems


def load_all(
    path: Path, overlay: dict[str, Any] | None = None, mod_name: str | None = None
) -> LoadedData:
    """Load and cross-check every data file in `path`. Raises DataLoadError on any problem.

    `overlay` (M25, a mod's `files`): changed values merged into the named data files before
    any validation, so a mod is checked exactly as the base files are. Without one the
    files load as before; `hashes` are always the base files' own."""
    parsed: dict[str, Any] = {}
    hashes: dict[str, str] = {}
    for name in DATA_FILES:
        data, raw = _read(path / name)
        parsed[name] = data
        hashes[name] = file_hash(raw)
    mod_hash = None
    if overlay is not None:
        if unknown := sorted(set(overlay) - set(DATA_FILES)):
            raise DataLoadError(f"mod {mod_name!r}: unknown data files {unknown}")
        for name, changes in overlay.items():
            parsed[name] = merge(parsed[name], changes)
        mod_hash = canonical_hash({name: parsed[name] for name in DATA_FILES})

    # M50 (ADR-0024 decision 4): every series covering 2010 reaches back to the earliest start
    gaps = [g for name in DATA_FILES for g in coverage_problems(parsed[name], name)]
    if gaps:
        raise DataLoadError("history before 2010: " + "; ".join(gaps))

    event_templates: list[EventTemplate] = []
    for file in sorted((path / EVENTS_DIR).glob("*.yaml")):
        name = f"{EVENTS_DIR}/{file.name}"
        data, raw = _read(file)
        hashes[name] = file_hash(raw)
        event_templates += _validate(EventTemplatesFile, data, name).templates
    if problems := template_problems(tuple(event_templates)):
        raise DataLoadError(f"{EVENTS_DIR}/*.yaml: " + "; ".join(problems))

    balance = _validate(Balance, parsed[BALANCE_FILE], BALANCE_FILE)
    chart = dict(parsed[ACCOUNTS_FILE] or {})
    personal_chart = chart.pop("personal_accounts", None) or []  # M24 (32.2)
    accounts = [
        _validate(Account, item, ACCOUNTS_FILE)
        for item in _list_of(chart, "accounts", ACCOUNTS_FILE)
    ]
    personal_accounts = [  # M24 (32.2): the founder's own chart, apart from the companies'
        _validate(Account, item, ACCOUNTS_FILE) for item in personal_chart
    ]
    if extra := set(parsed[SCENARIOS_FILE] or {}) - {"scenarios", "historical"}:
        raise DataLoadError(
            f"{SCENARIOS_FILE}: expected a single top-level key 'scenarios' (with 'historical' "
            f"beside it, M15b); unknown keys {sorted(extra)}"
        )
    scenarios = [
        _validate(Scenario, item, SCENARIOS_FILE)
        for item in _list_of(
            {"scenarios": (parsed[SCENARIOS_FILE] or {}).get("scenarios")},  # beside `historical`
            "scenarios",
            SCENARIOS_FILE,
        )
    ]
    historical = [  # M15b (30.3)
        _validate(HistoricalScenario, item, SCENARIOS_FILE)
        for item in (parsed[SCENARIOS_FILE] or {}).get("historical", [])
    ]
    skills = _validate(SkillsFile, parsed[SKILLS_FILE], SKILLS_FILE)
    personality = _validate(PersonalityFile, parsed[PERSONALITY_FILE], PERSONALITY_FILE)
    interests = _validate(InterestsFile, parsed[INTERESTS_FILE], INTERESTS_FILE)
    regions = _validate(RegionsFile, parsed[REGIONS_FILE], REGIONS_FILE)
    roles = _validate(RolesFile, parsed[ROLES_FILE], ROLES_FILE)
    tags = _validate(TagsFile, parsed[TAGS_FILE], TAGS_FILE)
    backgrounds = _validate(BackgroundsFile, parsed[BACKGROUNDS_FILE], BACKGROUNDS_FILE)
    names = _validate(NamesFile, parsed[NAMES_FILE], NAMES_FILE)
    inbox = _validate(InboxTemplatesFile, parsed[INBOX_FILE], INBOX_FILE)
    categories = _validate(CategoriesFile, parsed[CATEGORIES_FILE], CATEGORIES_FILE)
    early = list(range(HISTORY_START_YEAR, TURN_ZERO[0]))  # M50 (ADR-0024): growth before 2010
    if short := [c.key for c in categories.categories if sorted(c.early_growth) != early]:
        raise DataLoadError(f"{CATEGORIES_FILE}: early_growth must list exactly {early}: {short}")
    incumbents = _validate(IncumbentsFile, parsed[INCUMBENTS_FILE], INCUMBENTS_FILE)
    investors = _validate(InvestorsFile, parsed[INVESTORS_FILE], INVESTORS_FILE)
    macro_history = _validate(MacroHistory, parsed[MACRO_HISTORY_FILE], MACRO_HISTORY_FILE)
    compute_index = _validate(ComputeIndexFile, parsed[COMPUTE_INDEX_FILE], COMPUTE_INDEX_FILE)
    entrants = _validate(EntrantsFile, parsed[ENTRANTS_FILE], ENTRANTS_FILE)
    cities = _validate(CitiesFile, parsed[CITIES_FILE], CITIES_FILE)
    components = _validate(ComponentsHistoryFile, parsed[COMPONENTS_FILE], COMPONENTS_FILE)
    tech = _validate(TechFrontierFile, parsed[TECH_FILE], TECH_FILE)
    tech = with_slowdown(tech, balance.dynasty)  # M37 (52.2): the 2040s on
    eras = _validate(ErasFile, parsed[ERAS_FILE], ERAS_FILE)
    # M52 (66.3): the third wave after every other era (no earlier era's index moves)
    eras = eras.model_copy(update={"eras": (*eras.eras, *eras.beyond_2069), "beyond_2069": ()})
    # M43a (54.1): growth after 2030 decays toward the economy's plus a premium
    grown, eras = with_long_run(
        categories.categories, eras, balance.markets, balance.dynasty.start_year - 1
    )
    categories = categories.model_copy(update={"categories": grown})
    # M37 (52.2): category growth decays toward a mature rate from 2040
    grown, eras = with_maturity(categories.categories, eras, balance.dynasty)
    categories = categories.model_copy(update={"categories": grown})
    banks = _validate(BanksFile, parsed[BANKS_FILE], BANKS_FILE)
    voices = _validate(VoicesFile, parsed[VOICES_FILE], VOICES_FILE)
    commodities = _validate(CommoditiesFile, parsed[COMMODITIES_FILE], COMMODITIES_FILE)
    commodity_history = _validate(
        CommoditiesHistoryFile, parsed[COMMODITY_HISTORY_FILE], COMMODITY_HISTORY_FILE
    )
    power_history = _validate(PowerHistoryFile, parsed[POWER_HISTORY_FILE], POWER_HISTORY_FILE)
    suppliers = _validate(SuppliersFile, parsed[SUPPLIERS_FILE], SUPPLIERS_FILE)
    geology = _validate(GeologyFile, parsed[GEOLOGY_FILE], GEOLOGY_FILE)
    nationalization = _validate(
        NationalizationHistory, parsed[NATIONALIZATION_FILE], NATIONALIZATION_FILE
    )
    nodes = _validate(NodesFile, parsed[NODES_FILE], NODES_FILE)
    nodes = with_successors(nodes, balance.dynasty)  # M37 (52.2): successors' windows
    countries = _validate(CountriesFile, parsed[COUNTRIES_FILE], COUNTRIES_FILE)
    controls = _validate(ExportControlsFile, parsed[CONTROLS_FILE], CONTROLS_FILE)
    tariffs = _validate(TariffsFile, parsed[TARIFFS_FILE], TARIFFS_FILE)
    chain = _validate(ChainCompaniesFile, parsed[CHAIN_FILE], CHAIN_FILE)
    platforms = _validate(PlatformsFile, parsed[PLATFORMS_FILE], PLATFORMS_FILE)
    power = _validate(PowerFile, parsed[POWER_FILE], POWER_FILE)
    regulation = _validate(RegulationFile, parsed[REGULATION_FILE], REGULATION_FILE)
    equipment = _validate(EquipmentFile, parsed[EQUIPMENT_FILE], EQUIPMENT_FILE)
    vehicles = _validate(VehiclesFile, parsed[VEHICLES_FILE], VEHICLES_FILE)
    robotics = _validate(RoboticsFile, parsed[ROBOTICS_FILE], ROBOTICS_FILE)
    government = _validate(GovernmentFile, parsed[GOVERNMENT_FILE], GOVERNMENT_FILE)
    pharma = _validate(PharmaFile, parsed[PHARMA_FILE], PHARMA_FILE)
    space = _validate(SpaceFile, parsed[SPACE_FILE], SPACE_FILE)
    telecom = _validate(TelecomFile, parsed[TELECOM_FILE], TELECOM_FILE)
    finserv = _validate(FinservFile, parsed[FINSERV_FILE], FINSERV_FILE)
    fx = _validate(FxFile, parsed[FX_FILE], FX_FILE)
    media = _validate(MediaFile, parsed[MEDIA_FILE], MEDIA_FILE)
    rivals = _validate(RivalsFile, parsed[RIVALS_FILE], RIVALS_FILE)
    universities = _validate(UniversitiesFile, parsed[UNIVERSITIES_FILE], UNIVERSITIES_FILE)
    noncompete = _validate(NoncompeteFile, parsed[NONCOMPETE_FILE], NONCOMPETE_FILE)
    tariffs = with_vehicle_tariffs(tariffs, vehicles)  # M38 (49.5): cars join 39.3's schedules
    medical = _validate(MedicalFile, parsed[MEDICAL_FILE], MEDICAL_FILE)
    tutorial = _tutorial(_validate(TutorialFile, parsed[TUTORIAL_FILE], TUTORIAL_FILE))
    game_data = _validate(
        GameData,
        {
            "accounts": accounts,
            "personal_accounts": personal_accounts,
            "scenarios": scenarios,
            "historical": historical,
            "tutorial": tutorial.chapters,  # M65
            "tutorial_graduate": tutorial.graduate,
            "skills": skills.skills,
            "personality": personality.personality,
            "hidden": personality.hidden,
            "work_styles": personality.work_styles,
            "interests": interests.interests,
            "regions": regions.regions,
            "roles": roles.roles,
            "tags": tags.tags,
            "backgrounds": backgrounds.backgrounds,
            "personality_presets": backgrounds.personality_presets,
            "names": names.names,
            "startup_names": names.companies,
            "inbox_templates": inbox.templates,
            "segments": categories.segments,
            "categories": tuple(c for c in categories.categories if not c.pseudo),
            "pseudo_categories": tuple(c for c in categories.categories if c.pseudo),
            "incumbents": incumbents.companies,
            "investors": investors.firms,
            "lenders": investors.lenders,
            "macro_history": macro_history,
            "compute_index": compute_index,
            "entrants": entrants.entrants,
            "cities": cities.cities,
            "region_growth": cities.region_growth,
            "home_city_region": cities.home_city_region,
            "region_markets": categories.regions,
            "components": components,
            "event_templates": tuple(event_templates),
            "tech": tech,
            "eras": eras,
            "banks": banks.banks,
            "voices": voices.voices,
            "commodities": commodities,
            "commodity_history": commodity_history,
            "power_history": power_history,
            "suppliers": suppliers,
            "geology": geology,
            "nationalization": nationalization,
            "nodes": nodes,
            "countries": countries,
            "places": countries.plain(),
            "controls": controls,
            "tariffs": tariffs,
            "chain_companies": chain,
            "platforms": platforms,
            "power": power,
            "regulation": regulation,
            "equipment": equipment,
            "vehicles": vehicles,
            "medical": medical,
            "robotics": robotics,
            "government": government,
            "pharma": pharma,
            "space": space,
            "telecom": telecom,
            "finserv": finserv,
            "fx": fx,
            "media": media,
            "rivals": rivals,
            "universities": universities,
            "noncompete": noncompete,
        },
        "seed data cross-check",
    )
    _check_against_balance(balance, game_data)
    traits = {t.key for t in game_data.personality}
    if bad := sorted({v.rule.trait for v in game_data.voices if v.rule} - traits):
        raise DataLoadError(f"{VOICES_FILE}: rules name unknown personality traits {bad}")
    if problems := geology_problems(balance, game_data):
        raise DataLoadError(f"{GEOLOGY_FILE}: " + "; ".join(problems))
    if problems := mining_problems(balance, game_data):
        raise DataLoadError(
            f"{NATIONALIZATION_FILE}, {BALANCE_FILE} mining: " + "; ".join(problems)
        )
    if problems := fab_problems(balance, game_data):
        raise DataLoadError(f"{NODES_FILE}, {BALANCE_FILE} fab: " + "; ".join(problems))
    if problems := power_problems(balance, game_data):
        raise DataLoadError(f"{POWER_FILE}, {BALANCE_FILE} power: " + "; ".join(problems))
    if problems := world_problems(balance, game_data):
        raise DataLoadError(f"{CHAIN_FILE}, {BALANCE_FILE} world: " + "; ".join(problems))
    if problems := platforms_problems(balance, game_data):
        raise DataLoadError(f"{PLATFORMS_FILE}, {BALANCE_FILE} platforms: " + "; ".join(problems))
    if problems := regulation_problems(balance, game_data):
        raise DataLoadError(f"{REGULATION_FILE}, {BALANCE_FILE} regulation: " + "; ".join(problems))
    if problems := medical_problems(balance, game_data):
        raise DataLoadError(f"{MEDICAL_FILE}, {REGULATION_FILE} health: " + "; ".join(problems))
    if problems := equipment_problems(balance, game_data):
        raise DataLoadError(f"{EQUIPMENT_FILE}, {BALANCE_FILE} equipment: " + "; ".join(problems))
    if problems := vehicles_problems(balance, game_data):
        raise DataLoadError(f"{VEHICLES_FILE}, {BALANCE_FILE} vehicles: " + "; ".join(problems))
    if problems := robotics_problems(balance, game_data):
        raise DataLoadError(f"{ROBOTICS_FILE}, {BALANCE_FILE} robotics: " + "; ".join(problems))
    if problems := government_problems(balance, game_data):
        raise DataLoadError(f"{GOVERNMENT_FILE}, {BALANCE_FILE} government: " + "; ".join(problems))
    if problems := pharma_problems(balance, game_data):
        raise DataLoadError(
            f"{PHARMA_FILE}, {REGULATION_FILE}, {BALANCE_FILE} pharma: " + "; ".join(problems)
        )
    if problems := space_problems(balance, game_data):
        raise DataLoadError(f"{SPACE_FILE}, {BALANCE_FILE} space: " + "; ".join(problems))
    if problems := talent_problems(balance, game_data):
        raise DataLoadError(f"{UNIVERSITIES_FILE}, {BALANCE_FILE} talent: " + "; ".join(problems))
    if problems := noncompete_problems(game_data):
        raise DataLoadError(f"{NONCOMPETE_FILE}: " + "; ".join(problems))
    if problems := telecom_problems(balance, game_data):
        raise DataLoadError(f"{TELECOM_FILE}, {BALANCE_FILE} telecom: " + "; ".join(problems))
    if problems := finserv_problems(balance, game_data):
        raise DataLoadError(
            f"{FINSERV_FILE}, {FX_FILE}, {BALANCE_FILE} finserv, fx: " + "; ".join(problems)
        )
    if problems := media_problems(balance, game_data):
        raise DataLoadError(f"{MEDIA_FILE}, {BALANCE_FILE} media: " + "; ".join(problems))
    if problems := rivals_problems(game_data):
        raise DataLoadError(f"{RIVALS_FILE}: " + "; ".join(problems))
    if problems := geopolitics_problems(balance, game_data):
        raise DataLoadError(
            f"{COUNTRIES_FILE}, {CONTROLS_FILE}, {TARIFFS_FILE}, {BALANCE_FILE} geopolitics: "
            + "; ".join(problems)
        )
    if problems := automation_problems(balance, game_data):
        raise DataLoadError("balance.yaml automation: " + "; ".join(problems))
    if problems := research_problems(balance, game_data):
        raise DataLoadError(f"{TECH_FILE}, {ERAS_FILE}: " + "; ".join(problems))

    scenario_ids = {s.id for s in game_data.scenarios}
    missing = sorted(scenario_ids - set(balance.scenario))
    if missing:
        raise DataLoadError(f"{BALANCE_FILE}: no scenario.<id> block for {missing}")
    orphans = sorted(set(balance.scenario) - scenario_ids)
    if orphans:
        raise DataLoadError(f"{BALANCE_FILE}: scenario blocks {orphans} are not in scenarios.yaml")
    personal = {a.code for a in game_data.personal_accounts}
    if personal != set(PERSONAL_ACCOUNTS):
        raise DataLoadError(f"{ACCOUNTS_FILE}: personal_accounts must be {list(PERSONAL_ACCOUNTS)}")
    if mixed := sorted(c for c in game_data.account_codes() if c.startswith(PERSONAL_PREFIX)):
        raise DataLoadError(f"{ACCOUNTS_FILE}: company accounts may not use 9xxx codes: {mixed}")
    unknown_accounts = sorted(set(ENGINE_ACCOUNTS) - game_data.account_codes())
    if unknown_accounts:
        raise DataLoadError(f"{ACCOUNTS_FILE}: engine accounts missing: {unknown_accounts}")

    glossary = _validate(GlossaryFile, _read(path / GLOSSARY_FILE)[0], GLOSSARY_FILE).terms
    advisor = _validate(AdvisorConfig, _read(path / ADVISOR_FILE)[0], ADVISOR_FILE)  # M25
    achievements = _validate(
        AchievementsFile, _read(path / ACHIEVEMENTS_FILE)[0], ACHIEVEMENTS_FILE
    ).achievements
    return LoadedData(
        balance=balance,
        game_data=game_data,
        hashes=dict(sorted(hashes.items())),
        glossary=dict(glossary),
        advisor=advisor,
        achievements=achievements,
        mod_name=mod_name if overlay is not None else None,
        mod_hash=mod_hash,
        mod_overlay=overlay,
    )


def with_vehicle_tariffs(tariffs: TariffsFile, vehicles: VehiclesFile) -> TariffsFile:
    """M38 (49.5): vehicles.yaml's tariffs on imported cars, appended to tariffs.yaml's schedules
    for the `vehicles` good (39.3), so one file cites every vehicles figure."""
    extra = tuple(
        TariffSchedule(
            key=t.key,
            title=t.title,
            origin=t.origin,
            market=t.market,
            goods=("vehicles",),
            steps=t.steps,
            tag=t.tag,
        )
        for t in vehicles.tariffs
    )
    return TariffsFile(schedules=(*tariffs.schedules, *extra))


def vehicles_problems(balance: Balance, data: GameData) -> list[str]:
    """M38 (49): vehicles.yaml covers every region, names known incumbents, countries, cell makers,
    commodities and levels; its cell prices agree with commodities_history.yaml's battery_cells."""
    v = data.vehicles
    vb = balance.vehicles
    out: list[str] = []
    if v is None:
        return ["vehicles.yaml is required"]
    if [r.key for r in v.regions] != list(data.region_keys):
        out.append("regions must list every regions.yaml region in its order")
    category = next((c for c in data.categories if c.key == vb.category), None)
    if category is None or not category.sells_units:
        out.append(f"vehicles.category {vb.category!r} must be a unit-sale category")
    else:
        for m in category.markets:
            if vb.replacement_months.get(m.segment) != m.replacement_months:
                out.append(f"replacement_months for {m.segment} differ from categories.yaml")
    segs = set(category.segment_keys) if category is not None else set()
    for r in v.regions:
        if set(r.segments) != segs or abs(sum(r.segments.values()) - 1) > 1e-6:
            out.append(f"{r.key}: segments must split 1 over {sorted(segs)}")
        if any(not 0 <= x <= 1 for x in r.ev_share.values()):
            out.append(f"{r.key}: ev_share must be in 0-1")
        if max(r.ev_share) < LAST_HISTORY_YEAR:
            out.append(f"{r.key}: ev_share must reach {LAST_HISTORY_YEAR}")
    names = {c.name for c in data.incumbents}
    makers = {m.key for m in v.cell_makers}
    countries = {c.key for c in data.countries.countries} if data.countries is not None else set()
    for rival in v.rivals:
        if rival.company not in names:
            out.append(f"rival {rival.company!r} is not in incumbents.yaml")
        if rival.cells not in makers:
            out.append(f"rival {rival.company!r}: unknown cell maker {rival.cells!r}")
        if countries and rival.origin not in countries:
            out.append(f"rival {rival.company!r}: unknown country {rival.origin!r}")
        if bad := set(rival.share_points) - set(data.region_keys):
            out.append(f"rival {rival.company!r}: unknown regions {sorted(bad)}")
    for region in data.region_keys:
        for year in range(FIRST_HISTORY_YEAR, LAST_HISTORY_YEAR + 1):
            total = sum(r.share_at(region, year) for r in v.rivals)
            if total > 1 + 1e-9:
                out.append(f"{region} {year}: rivals' shares sum to {total:.3f} > 1")
    vehicle_incumbents = {
        c.name for c in data.incumbents for p in c.products if p.category == vb.category
    }
    if missing := sorted(vehicle_incumbents - {r.company for r in v.rivals}):
        out.append(f"vehicle incumbents without vehicles.yaml history: {missing}")
    goods = {g.key for g in data.commodities.goods} if data.commodities is not None else set()
    for chem in v.battery.chemistries.values():
        if bad := set(chem.inputs) - goods:
            out.append(f"chemistry {chem.label!r}: unknown commodities {sorted(bad)}")
    if vb.cell_good not in goods:
        out.append(f"vehicles.cell_good {vb.cell_good!r} is not a commodity")
    elif data.commodity_history is not None:
        hist = next((g for g in data.commodity_history.goods if g.key == vb.cell_good), None)
        if hist is None:
            out.append(f"commodities_history.yaml has no {vb.cell_good}")
        else:
            for year, (value, _tag) in hist.years.items():
                want = v.battery.pack_at(year) * v.battery.cell_share_at(year) / CENTS_PER_DOLLAR
                if abs(value - want) > CELL_PRICE_TOLERANCE:
                    out.append(f"{vb.cell_good} {year}: {value} != vehicles.yaml's {want:.1f}")
    for subsidy in v.subsidies:
        if subsidy.region not in data.region_keys:
            out.append(f"subsidy {subsidy.key!r}: unknown region {subsidy.region!r}")
        if countries and subsidy.country not in countries:
            out.append(f"subsidy {subsidy.key!r}: unknown country {subsidy.country!r}")
    for g in v.regulators:
        if g.region not in data.region_keys:
            out.append(f"regulator {g.key!r}: unknown region {g.region!r}")
    if [k for k in LEVELS if k in vb.levels] != list(vb.levels):
        out.append(f"vehicles.levels must be {list(LEVELS)} in order")
    if vb.plant.kind not in balance.facility.kinds or vb.cell_plant.kind not in (
        balance.facility.kinds
    ):
        out.append("vehicles.plant and cell_plant kinds must be facility.kinds")
    if vb.charging.kind not in balance.facility.kinds:
        out.append("vehicles.charging.kind must be a facility kind")
    if data.tech is not None and vb.domain not in {d.key for d in data.tech.domains}:
        out.append(f"vehicles.domain {vb.domain!r} is not a tech_frontier.yaml domain")
    if vb.category not in balance.hardware.bom:
        out.append("hardware.bom needs the vehicles category")
    return out


def vehicle_kinds(balance: Balance) -> tuple[str, ...]:
    """M38 (49.2, 49.5): the facility kinds whose output tst.sim.vehicles runs on the generic
    lifecycle (cell plants and charging networks)."""
    return (balance.vehicles.cell_plant.kind, balance.vehicles.charging.kind)


def pharma_problems(balance: Balance, data: GameData) -> list[str]:
    """M42 (55): pharma.yaml's areas are categories.yaml's family pharma; its rivals are
    incumbents.yaml companies (with no products: their business is pharma.yaml's); its reviews
    are regulation.yaml's drug regulators; the IRA's selected drugs are rivals' drugs; the
    research roles exist; the regions are regions.yaml's."""
    pf = data.pharma
    if pf is None:
        return ["pharma.yaml is required"]
    out: list[str] = []
    pharma = {c.key for c in (*data.categories, *data.pseudo_categories) if c.pharma}
    if any(c.pharma for c in data.categories):
        out.append("family pharma categories must be pseudo-categories (no market segments)")
    areas = {a.category for a in pf.areas}
    if pharma != areas:
        out.append(f"family pharma categories {sorted(pharma)} must be the areas' {sorted(areas)}")
    names = {i.name for i in data.incumbents}
    for r in pf.rivals:
        if r.company not in names:
            out.append(f"rival {r.company!r} is not in incumbents.yaml")
    for inc in data.incumbents:
        if not inc.products and pf.rival(inc.name) is None:
            out.append(f"incumbent {inc.name!r} has no products and is not a pharma rival")
    rf = data.regulation
    drug_regs = {r.key for r in rf.drug_regulators} if rf is not None else set()
    reviewed = {r.regulator for r in pf.approval.reviews}
    if drug_regs != reviewed:
        out.append(
            f"approval reviews {sorted(reviewed)} must be the drug regulators {sorted(drug_regs)}"
        )
    drugs = {d.name for r in pf.rivals for d in r.drugs}
    if missing := sorted(set(pf.ira.selected) - drugs):
        out.append(f"ira.selected names no rival drug: {missing}")
    regions = set(data.region_keys)
    for a in pf.areas:
        if set(a.region_share) != regions:
            out.append(f"area {a.key}: region_share must cover every region")
    if {p.region for p in pf.pricing.regions} != regions:
        out.append("pricing.regions must cover every region")
    if bad := sorted({c.region for c in pf.cmos} - regions):
        out.append(f"cmos in unknown regions {bad}")
    roles = {r.key for r in data.roles}
    if bad := sorted(set(balance.pharma.discovery.roles) - roles):
        out.append(f"pharma.discovery.roles {bad} are not roles.yaml keys")
    return out


def government_problems(balance: Balance, data: GameData) -> list[str]:
    """M44 (57): government.yaml's governments, areas' categories, named tenders' winners, rules
    and bidders name things the game knows; balance.yaml's government keys agree with it.
    Categories a later milestone adds (M40's space) may be absent until it merges."""
    g = data.government
    gb = balance.government
    if g is None:
        return ["government.yaml is required"]
    out: list[str] = []
    countries = {c.key for c in data.countries.countries} if data.countries is not None else set()
    blocs = {"us_aligned", "china", "non_aligned"}
    keys = {x.key for x in g.governments}
    for gov in g.governments:
        if gov.country not in countries:
            out.append(f"{gov.key}: unknown country {gov.country!r}")
        if bad := sorted((set(gov.open_to) | set(gov.refuses)) - blocs):
            out.append(f"{gov.key}: unknown blocs {bad}")
        if max(gov.defence_cents) < LAST_HISTORY_YEAR - 1:
            out.append(f"{gov.key}: defence budgets must reach {LAST_HISTORY_YEAR - 1}")
    if set(gb.tenders.per_year) != keys:
        out.append("government.tenders.per_year must list every government")
    known = {c.key for c in data.categories}
    if not any(c in known for a in g.areas.values() for c in a.categories):
        out.append("no area names a known category")
    for area in ("cloud", "ai", "chips", "devices", "cyber"):
        if bad := [c for c in g.areas[area].categories if c not in known]:
            out.append(f"area {area}: unknown categories {bad}")
    bidders = {p.name for p in g.primes} | {c.name for c in g.company_bidders}
    names = {c.name for c in data.incumbents} | {e.name for e in data.entrants}
    for c in g.company_bidders:
        if c.name not in names:
            out.append(f"company bidder {c.name!r} is not in incumbents.yaml or entrants.yaml")
    for p in g.primes:
        if p.country not in countries:
            out.append(f"prime {p.name}: unknown country {p.country!r}")
    for t in g.tenders:
        if bad := [w for w in t.winners if w not in bidders]:
            out.append(f"tender {t.key}: winners {bad} are not bidders")
        if len(t.winners) != t.awards:
            out.append(f"tender {t.key}: {t.awards} awards but {len(t.winners)} winners")
    for rule in g.bans:
        if bad := sorted((set(rule.governments) - keys) | (set(rule.countries) - countries)):
            out.append(f"ban {rule.key}: unknown {bad}")
    for cat in gb.reputation.consumer_categories:
        if cat not in known:
            out.append(f"reputation.consumer_categories: unknown {cat!r}")
    interests = {i.key for i in data.interests}
    if bad := sorted(set(gb.reputation.objector_interests) - interests):
        out.append(f"reputation.objector_interests: unknown {bad}")
    skills = {s.key for s in data.skills}
    if bad := sorted(set(gb.bids.capture_skills) - skills):
        out.append(f"bids.capture_skills: unknown {bad}")
    if set(gb.itar_keep) != blocs:
        out.append(f"itar_keep needs {sorted(blocs)}")
    return out


def robotics_problems(balance: Balance, data: GameData) -> list[str]:
    """M39 (53): robotics.yaml covers every region in order, splits installations over the
    industrial segments, reaches 2025, names known incumbents, countries, eras, cities and
    operators; balance.yaml's robotics keys agree with categories.yaml."""
    r = data.robotics
    rb = balance.robotics
    out: list[str] = []
    if r is None:
        return ["robotics.yaml is required"]
    if [x.key for x in r.regions] != list(data.region_keys):
        out.append("regions must list every regions.yaml region in its order")
    cats = {c.key: c for c in (*data.categories, *data.pseudo_categories)}
    ind, hum, mob = cats.get(rb.industrial), cats.get(rb.humanoid), cats.get(rb.mobility)
    if ind is None or not ind.sells_units:
        out.append(f"robotics.industrial {rb.industrial!r} must be a unit-sale category")
    elif tuple(ind.segment_keys) != INDUSTRIAL_SEGMENTS:
        out.append(f"{rb.industrial} must sell to {list(INDUSTRIAL_SEGMENTS)}")
    else:
        for m in ind.markets:
            if rb.replacement_months.get(m.segment) != m.replacement_months:
                out.append(f"replacement_months for {m.segment} differ from categories.yaml")
            if rb.units_per_customer.get(m.segment) != m.units_per_customer:
                out.append(f"units_per_customer for {m.segment} differ from categories.yaml")
    if hum is None or not hum.sells_units or tuple(hum.segment_keys) != HUMANOID_SEGMENTS:
        out.append(
            f"robotics.humanoid {rb.humanoid!r} must sell units to {list(HUMANOID_SEGMENTS)}"
        )
    if mob is None or not mob.pseudo:
        out.append(f"robotics.mobility {rb.mobility!r} must be a pseudo-category")
    for key in (rb.industrial, rb.humanoid):
        if key not in balance.hardware.bom:
            out.append(f"hardware.bom needs {key}")
    if rb.depot_kind not in balance.facility.kinds:
        out.append(f"robotics.depot_kind {rb.depot_kind!r} is not a facility kind")
    for kind in rb.automation.plant_kinds:
        if kind not in balance.facility.kinds:
            out.append(f"automation.plant_kinds: unknown facility kind {kind!r}")
        if kind not in rb.automation.workers_per_unit or kind not in rb.automation.labour_share:
            out.append(f"automation: {kind} needs workers_per_unit and labour_share")
    for row in r.regions:
        if set(row.segments) != set(INDUSTRIAL_SEGMENTS) or (
            abs(sum(row.segments.values()) - 1) > SHARE_TOLERANCE
        ):
            out.append(f"{row.key}: segments must split 1 over {list(INDUSTRIAL_SEGMENTS)}")
        if max(row.installations) < LAST_HISTORY_YEAR:
            out.append(f"{row.key}: installations must reach {LAST_HISTORY_YEAR}")
    names = {c.name for c in data.incumbents}
    countries = {c.key for c in data.countries.countries} if data.countries is not None else set()
    for maker in r.makers:
        if maker.company not in names:
            out.append(f"maker {maker.company!r} is not in incumbents.yaml")
        if countries and maker.origin not in countries:
            out.append(f"maker {maker.company!r}: unknown country {maker.origin!r}")
        if bad := set(maker.share_points) - set(data.region_keys):
            out.append(f"maker {maker.company!r}: unknown regions {sorted(bad)}")
    for key in data.region_keys:
        for year in range(FIRST_HISTORY_YEAR, LAST_HISTORY_YEAR + 1):
            total = sum(maker.share_at(key, year) for maker in r.makers)
            if total > 1 + POLY_TOLERANCE:
                out.append(f"makers' shares in {key} {year} sum over 1 ({total:.3f})")
    for hm in r.humanoids.makers:
        if hm.company not in names:
            out.append(f"humanoid maker {hm.company!r} is not in incumbents.yaml")
    for a in r.humanoids.announcements:
        if r.humanoid_maker(a.company) is None:
            out.append(f"announcement by unknown humanoid maker {a.company!r}")
    if r.humanoids.era not in {e.key for e in data.eras.eras}:
        out.append(f"humanoids.era {r.humanoids.era!r} is not in eras.yaml")
    if set(r.humanoids.workers) != set(data.region_keys):
        out.append("humanoids.workers must cover every region")
    city_keys = {c.key for c in r.robotaxi.cities}
    for c in r.robotaxi.cities:
        if c.region not in data.region_keys:
            out.append(f"city {c.key}: unknown region {c.region!r}")
        if countries and c.country not in countries:
            out.append(f"city {c.key}: unknown country {c.country!r}")
    for op in r.robotaxi.operators:
        if op.company is not None and op.company not in names:
            out.append(f"operator {op.key}: {op.company!r} is not in incumbents.yaml")
        for svc in op.services:
            if svc.city not in city_keys:
                out.append(f"operator {op.key}: unknown city {svc.city!r}")
    ops = {op.key for op in r.robotaxi.operators}
    for inc in r.robotaxi.incidents:
        if inc.operator not in ops or inc.city not in city_keys:
            out.append(f"incident {inc.label!r}: unknown operator or city")
    for size in rb.robotaxi.zone_sizes:
        if size not in ("small", "medium", "large"):
            out.append(f"robotaxi.zone_sizes: unknown size {size!r}")
    return out


def finserv_problems(balance: Balance, data: GameData) -> list[str]:
    """M54 (64): finance_services.yaml and fx_history.yaml cover the game's regions and reach 2025;
    finserv.* names categories of the right segments; fx.* covers every region; rivals are
    incumbents; loan mixes sum to 1."""
    out: list[str] = []
    f, x = data.finserv, data.fx
    fb, xb = balance.finserv, balance.fx
    if f is None or x is None:
        return ["finance_services.yaml and fx_history.yaml are required"]
    regions = set(data.region_keys)
    if set(x.regions) != regions:
        out.append("fx_history.yaml regions must be exactly the game's")
    if x.last_year < 2025:  # tunable-exempt: the history's last year
        out.append("fx_history.yaml must reach 2025")
    if xb.home not in regions:
        out.append(f"fx.home {xb.home!r} is not a region")
    for name, table in (("sigma", xb.sigma), ("drift", xb.drift), ("spread_bp", xb.spread_bp)):
        if set(table) != regions:
            out.append(f"fx.{name} must list every region")
    segs = {
        fb.banking_category: BANK_SEGMENTS,
        fb.payments_category: PAY_SEGMENTS,
        fb.insurance_category: INS_SEGMENTS,
    }
    for key, want in segs.items():
        try:
            cat = data.category(key)
        except KeyError:
            out.append(f"finserv category {key!r} is not in categories.yaml")
            continue
        if cat.family != "finance":
            out.append(f"{key} must be family finance")
        if tuple(m.segment for m in cat.markets) != want:
            out.append(f"{key}'s segments must be {list(want)}")
    tables: tuple[tuple[str, Mapping[str, object]], ...] = (
        ("accounts", f.banking.accounts),
        ("deposit_index", f.banking.deposit_index),
        ("payments volume_bn", f.payments.volume_bn),
        ("interchange_bp", f.payments.interchange_bp),
        ("insurance region_share", f.insurance.region_share),
        ("regulators bank", f.regulators.bank),
        ("regulators insurance", f.regulators.insurance),
        ("stress_from", f.banking.stress_from),
    )
    for table_name, rows in tables:
        if set(rows) != regions:
            out.append(f"finance_services.yaml {table_name} must list every region")
    if set(fb.payments.growth_after) != regions:
        out.append("finserv.payments.growth_after must list every region")
    kinds = {k.key for k in f.banking.loan_kinds}
    if set(fb.bank.loan_mix) != kinds or abs(sum(fb.bank.loan_mix.values()) - 1.0) > 1e-9:
        out.append("finserv.bank.loan_mix must cover every loan kind and sum to 1")
    names = {c.name for c in data.incumbents}
    for r in f.rivals:
        if r.name not in names:
            out.append(f"finance rival {r.name!r} is not in incumbents.yaml")
        if r.region not in regions:
            out.append(f"finance rival {r.name!r}: unknown region {r.region!r}")
    for n in f.payments.networks:
        if n.name not in names:
            out.append(f"network {n.name!r} is not in incumbents.yaml")
    return out


MEDIA_SEGMENTS: Final = {  # M55 (65): each media category's one segment
    "streaming": ("viewers",),
    "music": ("viewers",),
    "games": ("players",),
    "social": ("users",),
}


def rivals_problems(data: GameData) -> list[str]:
    """M62 (67.1): rivals.yaml names only known incumbents and entrants."""
    if data.rivals is None:
        return []
    known = {c.name for c in data.incumbents} | {e.name for e in data.entrants}
    return [
        f"{name!r} is not an incumbent or entrant"
        for name in data.rivals.companies
        if name not in known
    ]


def media_problems(balance: Balance, data: GameData) -> list[str]:
    """M55 (65): media.yaml names known incumbents, regions, categories and formats and reaches
    2025; balance.yaml's media keys agree with categories.yaml and roles.yaml."""
    f = data.media
    mb = balance.media
    out: list[str] = []
    if f is None:
        return ["media.yaml is required"]
    regions = set(data.region_keys)
    cats = {c.key: c for c in data.categories}
    for name, key in (
        ("streaming", mb.streaming),
        ("music", mb.music),
        ("games", mb.games),
        ("social", mb.social),
    ):
        cat = cats.get(key)
        if cat is None:
            out.append(f"media category {key!r} is not in categories.yaml")
        elif tuple(cat.segment_keys) != MEDIA_SEGMENTS[name]:
            out.append(f"{key} must sell to {list(MEDIA_SEGMENTS[name])}")
        elif not cat.media:
            out.append(f"{key} must be family media")
    if mb.consumer_apps not in cats:
        out.append(f"{mb.consumer_apps!r} is not in categories.yaml")
    if set(mb.growth_after) != set(mb.categories):
        out.append("growth_after must list every media category")
    if mb.lead_role not in {r.key for r in data.roles}:
        out.append(f"lead_role {mb.lead_role!r} is not in roles.yaml")
    if set(mb.ads.hours) != {"social", "streaming", "consumer_apps"}:
        out.append("ads.hours lists social, streaming and consumer_apps")
    if set(mb.ads.ad_load) != set(mb.ads.hours):
        out.append("ads.ad_load lists what ads.hours lists")
    for name, table in (
        ("internet_users", f.internet_users),
        ("arpu_usd", f.arpu_cents),
        ("streaming_market", f.streaming_market),
        ("music_market", f.music_market),
    ):
        if set(table) != regions:
            out.append(f"{name} must list exactly the game's regions")
        for region, series in table.items():
            if max(series) < LAST_HISTORY_YEAR or min(series) > HISTORY_START_YEAR:
                out.append(f"{name} {region} must run from {HISTORY_START_YEAR} to 2025")
    for name, split in (
        ("ads.region_share", f.ads.region_share),
        ("games_region_share", f.games_region_share),
    ):
        for year, row in split.items():
            if set(row) - regions:
                out.append(f"{name} {year}: unknown regions")
            if abs(sum(row.values()) - 1.0) > SHARE_TOLERANCE:
                out.append(f"{name} {year} must sum to 1")
    if set(f.ads.ios_share) != regions:
        out.append("ads.ios_share must list every region")
    names = {c.name for c in data.incumbents}
    formats = set(f.format_keys())
    pairs = [(x.company, x.line) for x in f.lines]
    if len(set(pairs)) != len(pairs):
        out.append("a media line is listed once")
    for x in f.lines:
        spec = next((c for c in data.incumbents if c.name == x.company), None)
        if spec is None:
            out.append(f"line {x.line!r}: {x.company!r} is not in incumbents.yaml")
            continue
        product = next((p for p in spec.products if p.name == x.line), None)
        if product is None:
            out.append(f"line {x.line!r} is not a product of {x.company!r} in incumbents.yaml")
        elif product.category != x.category:
            out.append(f"line {x.line!r}: category {x.category!r} is not incumbents.yaml's")
        elif set(x.regions()) != set(product.regions or ()):
            out.append(f"line {x.line!r}: its split's regions must be incumbents.yaml's regions")
        if x.category not in mb.categories:
            out.append(f"line {x.line!r}: {x.category!r} is not a media category")
        if (x.category == mb.games) != bool(x.revenue_cents):
            out.append(f"line {x.line!r}: games lines give revenue_usd, others customers")
        if x.category == mb.social and x.format not in formats:
            out.append(f"line {x.line!r}: a social line needs a known format")
        series = x.customers or x.revenue_cents
        if x.last is None and max(series) < LAST_HISTORY_YEAR:
            out.append(f"line {x.line!r} must run to 2025")
        for row in x.split.values():
            if set(row) - regions:
                out.append(f"line {x.line!r}: unknown regions in its split")
    for law in f.divest_laws:
        if law.company not in names or law.region not in regions:
            out.append(f"divest law {law.company!r}: unknown company or region")
    for key, region in (
        *((x.key, x.region) for x in f.loot_box_rules),
        *((x.key, x.region) for x in f.strikes),
    ):
        if region not in regions:
            out.append(f"{key}: unknown region {region!r}")
    for p in f.ads.privacy:
        if set(p.regions) - regions:
            out.append(f"privacy {p.key}: unknown regions")
    return out


def talent_problems(balance: Balance, data: GameData) -> list[str]:
    """M70 (69): universities and talent keys name known regions, levels, skill groups and the
    training centre's facility kind."""
    t = balance.talent
    out: list[str] = []
    regions = set(data.region_keys)
    if data.universities is not None:
        for u in data.universities.universities:
            if u.region not in regions:
                out.append(f"university {u.key!r}: unknown region {u.region!r}")
    if sorted(t.scout.travel_cents) != sorted(regions):
        out.append("talent.scout.travel_cents needs every region")
    levels = set(balance.people.level_ca)
    if bad := sorted(set(t.find.levels) - levels):
        out.append(f"talent.find.levels names unknown levels {bad}")
    groups = {s.group for s in data.skills}
    from tst.sim.talent.config import FAMILIES

    if sorted(groups) != sorted(FAMILIES):
        out.append(f"skills.yaml's groups {sorted(groups)} are not the families {list(FAMILIES)}")
    if t.training.centre_kind not in balance.facility.kinds:
        out.append(f"talent.training.centre_kind {t.training.centre_kind!r} is not a facility kind")
    return out


def noncompete_problems(data: GameData) -> list[str]:
    """M77 (71.4): every row names a city or a country, and every city has a rule (its own or
    its country's)."""
    if data.noncompete is None:
        return []
    places = {r.place for r in data.noncompete.noncompete}
    countries = data.countries.countries if data.countries is not None else ()
    known = {c.key for c in data.cities} | {c.key for c in countries}
    out = [f"unknown place {p!r}" for p in sorted(places - known)]
    out += [
        f"city {c.key!r} has no rule"
        for c in data.cities
        if c.key not in places and c.country not in places
    ]
    return out


def telecom_problems(balance: Balance, data: GameData) -> list[str]:
    """M53 (62): telecom.yaml names known incumbents, regions, areas, vendors and countries,
    reaches 2025; balance.yaml's telecom keys agree with categories.yaml and facility kinds."""
    f = data.telecom
    tb = balance.telecom
    out: list[str] = []
    if f is None:
        return ["telecom.yaml is required"]
    regions = set(data.region_keys)
    cats = {c.key: c for c in data.categories}
    # M78 (72.3, 72.4): every region has a wholesale rate; cities are cities.yaml's, in an area
    if set(f.wholesale_share) != regions:
        out.append("wholesale_share must list every region")
    for town in f.cities:
        if not data.has_city(town.key):
            out.append(f"cities: unknown city {town.key!r}")
        elif f.region(data.city(town.key).region).area(town.area) is None:
            out.append(f"cities: {town.key} lies in no area {town.area!r} of its region")
    want = {
        tb.mobile: MOBILE_SEGMENTS,
        tb.fixed: FIXED_SEGMENTS,
        tb.wholesale: CARRIER_SEGMENTS,
        tb.equipment: CARRIER_SEGMENTS,
    }
    for key, segs in want.items():
        cat = cats.get(key)
        if cat is None:
            out.append(f"telecom category {key!r} is not in categories.yaml")
        elif tuple(cat.segment_keys) != segs:
            out.append(f"{key} must sell to {list(segs)}")
        elif not cat.telecom:
            out.append(f"{key} must be family telecom")
    if tb.equipment in cats and not cats[tb.equipment].sells_units:
        out.append(f"{tb.equipment} must be a unit-sale category")
    if tb.equipment not in balance.hardware.bom:
        out.append(f"hardware.bom needs {tb.equipment}")
    for kind in tb.kinds:
        if kind not in balance.facility.kinds:
            out.append(f"{kind!r} is not a facility kind")
    if set(tb.mobile_split) != set(MOBILE_SEGMENTS) or set(tb.fixed_split) != set(FIXED_SEGMENTS):
        out.append("mobile_split and fixed_split list the categories' segments")
    if set(tb.growth_after) != regions:
        out.append("growth_after must list every region")
    if set(tb.auction.seeded_mhz) != set(BANDS) or set(
        tb.auction.seeded_reserve_cents_mhz_pop
    ) != set(BANDS):
        out.append(f"auction.seeded_mhz and seeded_reserve_cents_mhz_pop list {list(BANDS)}")
    if {r.key for r in f.regions} != regions:
        out.append("telecom.yaml regions must be exactly the game's")
    for r in f.regions:
        for name, series in (("mobile", r.mobile), ("fixed", r.fixed)):
            if max(series) < LAST_HISTORY_YEAR or min(series) > HISTORY_START_YEAR:
                out.append(
                    f"{r.key} {name} must run from {HISTORY_START_YEAR} to {LAST_HISTORY_YEAR}"
                )
    names = {c.name for c in data.incumbents}
    countries = {c.key for c in data.countries.countries} if data.countries is not None else set()
    vendors = {v.key for v in f.vendors}
    gens = [g.key for g in f.generations]
    if len(set(gens)) != len(gens) or not gens:
        out.append("generations must be unique")
    for o in f.operators:
        if o.company not in names:
            out.append(f"operator {o.company!r} is not in incumbents.yaml")
        if o.region not in regions:
            out.append(f"operator {o.company!r}: unknown region {o.region!r}")
        if o.supplier and o.supplier not in vendors:
            out.append(f"operator {o.company!r}: unknown vendor {o.supplier!r}")
    pairs = [(o.company, o.region) for o in f.operators]
    if len(set(pairs)) != len(pairs):
        out.append("an operator is listed once a region")
    for v in f.vendors:
        if v.key == OWN_SUPPLIER:
            out.append(f"vendor key {OWN_SUPPLIER!r} is reserved for the player's own line")
        if v.company not in names:
            out.append(f"vendor {v.company!r} is not in incumbents.yaml")
        if countries and v.origin not in countries:
            out.append(f"vendor {v.key!r}: unknown country {v.origin!r}")
        if bad := set(v.region_mult) - regions:
            out.append(f"vendor {v.key!r}: unknown regions {sorted(bad)}")

    def area_ok(where: str, region: str, area: str) -> None:
        if region not in regions:
            out.append(f"{where}: unknown region {region!r}")
            return
        if f.region(region).area(area) is None:
            out.append(f"{where}: unknown area {area!r} in {region}")

    keys = [a.key for a in f.auctions]
    if len(set(keys)) != len(keys):
        out.append("auction keys must be unique")
    for a in f.auctions:
        area_ok(f"auction {a.key}", a.region, a.area)
        for company in a.winners:
            if company not in names:
                out.append(f"auction {a.key}: winner {company!r} is not in incumbents.yaml")
    for b in f.bans:
        area_ok(f"ban {b.key}", b.region, b.area)
        if b.vendor not in vendors:
            out.append(f"ban {b.key}: unknown vendor {b.vendor!r}")
    for n in f.neutrality:
        area_ok(f"neutrality {n.key}", n.region, n.area)
    for c in f.cables:
        if bad := set(c.regions) - regions:
            out.append(f"cable {c.key}: unknown regions {sorted(bad)}")
    for m in f.mergers:
        if m.region not in regions:
            out.append(f"merger {m.key}: unknown region {m.region!r}")
    for cat in data.categories:
        if cat.price_index is not None and set(cat.price_index) != regions:
            out.append(f"{cat.key}: price_index must list every region")
    return out


def space_problems(balance: Balance, data: GameData) -> list[str]:
    """M40 (56): space.yaml names known incumbents, countries and regions, reaches 2025;
    balance.yaml's space keys agree with categories.yaml, facility kinds, regions and
    tech_frontier.yaml."""
    f = data.space
    sb = balance.space
    out: list[str] = []
    if f is None:
        return ["space.yaml is required"]
    cats = {c.key: c for c in data.categories}
    want = {sb.launch: LAUNCH_SEGMENTS, sb.broadband: BROADBAND_SEGMENTS, sb.eo: EO_SEGMENTS}
    for key, segs in want.items():
        cat = cats.get(key)
        if cat is None:
            out.append(f"space category {key!r} is not in categories.yaml")
        elif tuple(cat.segment_keys) != segs:
            out.append(f"{key} must sell to {list(segs)}")
    if sb.launch in cats and not cats[sb.launch].sells_units:
        out.append(f"{sb.launch} must be a unit-sale category")
    if sb.launch not in balance.hardware.bom:
        out.append(f"hardware.bom needs {sb.launch}")
    for kind in (sb.site_kind, sb.plant_kind):
        if kind not in balance.facility.kinds:
            out.append(f"{kind!r} is not a facility kind")
    if bad := set(sb.site_regions) - set(data.region_keys):
        out.append(f"site_regions: unknown regions {sorted(bad)}")
    for shell in sb.constellation.shells:
        if bad := set(shell.regions) - set(data.region_keys):
            out.append(f"shell {shell.label!r}: unknown regions {sorted(bad)}")
    for table in (sb.licence.review_months, sb.licence.approval):
        if set(table) != set(data.region_keys):
            out.append("licence tables must list every region")
    if data.tech is not None and sb.domain not in {d.key for d in data.tech.domains}:
        out.append(f"space.domain {sb.domain!r} is not a tech_frontier.yaml domain")
    names = {c.name for c in data.incumbents}
    countries = {c.key for c in data.countries.countries} if data.countries is not None else set()
    for p in f.launch.providers:
        if p.company not in names:
            out.append(f"provider {p.company!r} is not in incumbents.yaml")
        if countries and p.origin not in countries:
            out.append(f"provider {p.company!r}: unknown country {p.origin!r}")
    for c in f.constellations:
        if c.company not in names:
            out.append(f"constellation {c.key!r}: {c.company!r} is not in incumbents.yaml")
    for company in sb.history_share:
        if company not in names:
            out.append(f"history_share: {company!r} is not in incumbents.yaml")
    if f.launch.vehicle(f.launch.bought_vehicle) is None:
        out.append(f"bought_vehicle {f.launch.bought_vehicle!r} is not a vehicle")
    if max(f.launch.world) < LAST_HISTORY_YEAR:
        out.append(f"launch.world must reach {LAST_HISTORY_YEAR}")
    if set(sb.history_split) != set(BROADBAND_SEGMENTS):
        out.append(f"history_split must list {list(BROADBAND_SEGMENTS)}")
    return out
