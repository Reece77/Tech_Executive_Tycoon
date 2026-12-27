"""Headless commands: new-game, advance, inspect, list, hiring (M1b), the org (M2a), and
products and markets (M3a).

Hiring commands call the same action functions as the API, with the founder as actor.
They show what the company knows (ranges), never true values; only `inspect --person`
prints true values, as a debug view.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal

import typer
from simcore.kernel.money import cents, format_money

from tst import holiday as hol
from tst.api import capital_views, finance_views, org_views, product_views, views
from tst.config import Settings
from tst.db import inbox as inbox_db
from tst.db import repository
from tst.db import saves as saves_db
from tst.db.models import InboxItemRow
from tst.loader import DataLoadError, LoadedData, load_all
from tst.sim.actions import (
    AcceptBridge,
    AcceptTermSheet,
    Action,
    ActionResult,
    AddSegment,
    AssignUnit,
    CancelProduct,
    ClosePlan,
    CloseSearch,
    CreatePlan,
    CreateProduct,
    CreateUnit,
    DissolveUnit,
    Fire,
    GiveRaise,
    Interview,
    LaunchProduct,
    MakeOffer,
    MovePerson,
    MoveUnit,
    OpenSearch,
    Promote,
    RaiseSafe,
    ReferenceCheck,
    RenameUnit,
    RepayLoan,
    ScoutSearch,
    SetLeader,
    SetMarketing,
    SetPolicy,
    SetPrice,
    StartRound,
    SunsetProduct,
    TakeLoan,
    UnassignUnit,
    UpdatePlan,
)
from tst.sim.actions.products import assignment_of, own_product
from tst.sim.calendar import START_YEARS, format_turn, ym_to_turn
from tst.sim.data_models import DEFAULT_DIFFICULTY
from tst.sim.errors import CriticalEventOpenError, SimError
from tst.sim.finance import statements as fs
from tst.sim.hiring.phases import monthly_costs
from tst.sim.hiring.rules import offer_preview
from tst.sim.people.approaches import visible_moves
from tst.sim.people.founder import FounderSpec
from tst.sim.people.models import current_ability, growth_role
from tst.sim.setup import DEFAULT_FOUNDER
from tst.sim.state import GameState, company_cash

if TYPE_CHECKING:
    from tst.api.schemas.family import FamilyOut

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Tech Startup Tycoon")


def _fail(message: str) -> typer.Exit:
    typer.echo(f"error: {message}", err=True)
    return typer.Exit(code=1)


def _save_data(settings: Settings, path: Path, data: LoadedData) -> LoadedData:
    """The data a save plays with: the base data, or its mod's (M25)."""
    from tst.mods.store import data_for_save

    try:
        return data_for_save(path, settings.data_dir, data)
    except DataLoadError as exc:
        raise _fail(str(exc)) from exc


def _context() -> tuple[Settings, LoadedData]:
    settings = Settings()
    try:
        return settings, load_all(settings.data_dir)
    except DataLoadError as exc:
        raise _fail(str(exc)) from exc


@app.command("new-game")
def new_game(
    seed: Annotated[int, typer.Option(help="Master seed (0..2**63-1)")],
    name: Annotated[str, typer.Option(help="Save slug, e.g. dev")],
    company_name: Annotated[str, typer.Option(help="Company name")],
    scenario: Annotated[
        str,
        typer.Option(
            help="Background id, or a historical scenario's key (M15b): ai_lab, "
            "mobile_first, survive_2022, chip_startup, turnaround"
        ),
    ] = "garage_bootstrap",
    difficulty: Annotated[str, typer.Option(help="easy|standard|hard|ironman")] = (
        DEFAULT_DIFFICULTY
    ),
    founder_background: Annotated[
        str, typer.Option(help="engineer|salesperson|academic|ex_big_tech")
    ] = DEFAULT_FOUNDER.background,
    founder_preset: Annotated[
        str | None,
        typer.Option(help="visionary|operator|hustler|scientist; omit for a random personality"),
    ] = None,
    mission: Annotated[
        str | None,
        typer.Option(
            help="Two interests, comma-separated (e.g. ai,enterprise); default: the "
            "founder's first two"
        ),
    ] = None,
    hq: Annotated[
        str | None, typer.Option(help="HQ city key (tst cities); default: San Francisco")
    ] = None,
    sandbox: Annotated[bool, typer.Option(help="A Sandbox start (M15b, 30.2)")] = False,
    year: Annotated[int | None, typer.Option(help="Sandbox: the start year")] = None,
    cash: Annotated[
        int | None, typer.Option(help="Sandbox: starting cash in dollars; default the background's")
    ] = None,
    rivals: Annotated[str, typer.Option(help="Sandbox: all|half|none")] = "all",
    eras: Annotated[str, typer.Option(help="Sandbox: historical|seeded")] = "historical",
    mod: Annotated[
        str | None, typer.Option("--mod", help="A data-editor mod in saves/mods (M25; tst mods)")
    ] = None,
    family: Annotated[str, typer.Option(help="Family (M36, 45.1): none|partner|children")] = "none",
    children: Annotated[
        str | None, typer.Option(help="With --family children: ages, comma-separated (e.g. 4,7)")
    ] = None,
    age: Annotated[int | None, typer.Option(help="The founder's age; default 28")] = None,
    length: Annotated[
        str, typer.Option(help="Campaign length (M37, 52.1): standard (to 2039) | dynasty (2069)")
    ] = "standard",
    start_year: Annotated[
        int,
        typer.Option(
            help="M50 (ADR-0024): the campaign's first January, one of "
            + ", ".join(str(y) for y in START_YEARS)
        ),
    ] = 2010,
    challenges: Annotated[
        str | None,
        typer.Option(help="M51 (63.2): challenge rules, comma-separated (e.g. bootstrapped)"),
    ] = None,
) -> None:
    """Create a new save file at schema head, with a founder built from a background. A
    historical scenario's key as --scenario starts that scenario (30.3); --sandbox starts a
    Sandbox game in --year (30.2)."""
    from tst.sim.modes.scenarios import scenario_spec
    from tst.sim.modes.world import ModeSpec

    settings, data = _context()
    if mod is not None:
        from tst.mods.store import read_mod, validate

        try:
            data = validate(settings.data_dir, read_mod(settings.resolved_save_dir(), mod))
        except SimError as exc:
            raise _fail(exc.message) from exc
    mode: ModeSpec | None = None
    if start_year != 2010 and (sandbox or data.game_data.historical_scenario(scenario)):
        raise _fail("--start-year is a campaign's; a Sandbox takes --year, a scenario its own")
    if data.game_data.historical_scenario(scenario) is not None:
        if sandbox:
            raise _fail("choose a Sandbox or a historical scenario, not both")
        mode = scenario_spec(scenario, data.game_data)
    elif sandbox:
        if year is None:
            raise _fail("a Sandbox start needs --year")
        if rivals not in ("all", "half", "none") or eras not in ("historical", "seeded"):
            raise _fail("--rivals is all|half|none and --eras historical|seeded")
        mode = ModeSpec(
            "sandbox",
            year,
            None if cash is None else cash * 100,  # tunable-exempt: cents in a dollar
            rivals,  # type: ignore[arg-type]
            eras,  # type: ignore[arg-type]
        )
    founder = FounderSpec(background=founder_background, personality_preset=founder_preset, age=age)
    chosen = None if mission is None else tuple(k.strip() for k in mission.split(",") if k.strip())
    from tst.sim.family.setup import FamilySpec

    try:
        ages = tuple(int(a) for a in (children or "").split(",") if a.strip())
    except ValueError as exc:
        raise _fail("--children takes ages, e.g. 4,7") from exc
    family_spec = FamilySpec(family, ages)
    if length not in ("standard", "dynasty"):
        raise _fail("--length is standard|dynasty")
    rules = tuple(r.strip() for r in (challenges or "").split(",") if r.strip())
    if mode is not None and rules:
        from dataclasses import replace as _replace

        mode = _replace(mode, challenges=rules)
    try:
        path = repository.create_save(
            name,
            seed,
            scenario,
            company_name=company_name,
            difficulty=difficulty,
            founder=founder,
            mission=chosen,
            hq_city=hq,
            data=data,
            save_dir=settings.resolved_save_dir(),
            mode=mode,
            family=family_spec,
            length=length,  # type: ignore[arg-type]
            start_year=start_year,
            challenges=rules if mode is None else (),
        )
    except SimError as exc:
        raise _fail(exc.message) from exc
    start = ym_to_turn(start_year if mode is None else mode.start_year, 1)
    note = f" with mod {mod!r} (earns no achievements)" if mod else ""
    typer.echo(f"Created {path.name}: {company_name}, {format_turn(start)}{note}")


@app.command()
def advance(
    save: Annotated[str, typer.Option(help="Save slug")],
    turns: Annotated[int, typer.Option(min=1, help="Turns to play")] = 1,
    until_needed: Annotated[
        bool, typer.Option(help="M15b (30.5): continue until something needs you, up to a year")
    ] = False,
    until: Annotated[
        str | None,
        typer.Option(help="M37: play every month through this one (YYYY-MM), e.g. 2069-12"),
    ] = None,
) -> None:
    """Play N monthly turns, each in its own transaction (or every month through --until)."""
    settings, data = _context()
    if until is not None:
        try:
            year, month = (int(x) for x in until.split("-"))
            last = ym_to_turn(year, month)
        except (ValueError, SimError) as exc:
            raise _fail("--until takes YYYY-MM, e.g. 2069-12") from exc
        try:
            path = repository.existing_save_path(settings.resolved_save_dir(), save)
            data = _save_data(settings, path, data)  # M25: its mod, if any
            with repository.read_session(path) as session:
                now = repository.read_state(session).turn
            played = 0
            while now <= last:
                now = repository.run_turn(path, data).new_state.turn
                played += 1
        except CriticalEventOpenError as exc:
            raise _fail(f"{exc.message} (tst events --save {save}; tst choose)") from exc
        except SimError as exc:
            raise _fail(exc.message) from exc
        typer.echo(f"Advanced {played} turn(s); now {format_turn(now)}")
        return
    if until_needed:
        from tst.sim.modes.continue_until import LABELS

        try:
            path = repository.existing_save_path(settings.resolved_save_dir(), save)
            data = _save_data(settings, path, data)  # M25: its mod, if any
            out = repository.continue_until_detail(path, data)
        except SimError as exc:
            raise _fail(exc.message) from exc
        with repository.read_session(path) as session:
            now = repository.read_state(session).turn
        why = (out.detail or LABELS[out.reason]).rstrip(".")
        typer.echo(f"Played {out.months_played} month(s); now {format_turn(now)}. Stopped: {why}.")
        return
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        data = _save_data(settings, path, data)  # M25: its mod, if any
        result = None
        for _ in range(turns):
            result = repository.run_turn(path, data)
    except CriticalEventOpenError as exc:
        raise _fail(f"{exc.message} (tst events --save {save}; tst choose)") from exc
    except SimError as exc:
        raise _fail(exc.message) from exc
    assert result is not None
    typer.echo(f"Advanced {turns} turn(s); now {format_turn(result.new_state.turn)}")


@app.command()
def holiday(
    save: Annotated[str, typer.Option(help="Save slug")],
    months: Annotated[int | None, typer.Option(help="Months (1 to holiday.max_months)")] = None,
    stop: Annotated[
        str | None, typer.Option(help="minor|major|critical: stop after an event this severe")
    ] = None,
) -> None:
    """Continue month after month until a stop reason (formulas.md 17.1), then summarise."""
    settings, data = _context()
    keys = data.balance.holiday
    level = stop or keys.default_stop
    if level not in hol.STOP_LEVELS:
        raise _fail(f"--stop takes {', '.join(hol.STOP_LEVELS)}")
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        data = _save_data(settings, path, data)  # M25: its mod, if any
        token = repository.reserve(path)
        try:
            with repository.holding(token):
                result = hol.run_holiday(
                    path,
                    data,
                    months if months is not None else keys.default_months,
                    level,
                )
        finally:
            repository.release(path, token)
    except CriticalEventOpenError as exc:
        raise _fail(f"{exc.message} (tst events --save {save}; tst choose)") from exc
    except SimError as exc:
        raise _fail(exc.message) from exc
    typer.echo(
        f"Holiday: {result.months_played} month(s), now {format_turn(result.end.turn)};"
        f" stopped because {hol.reason_text(result.reason, result.detail)}"
    )
    with repository.open_session(path) as session:
        item = session.get(InboxItemRow, result.summary_item_id)
        typer.echo(item.body if item else "")


@app.command()
def campaign(
    save: Annotated[str, typer.Option(help="Save slug")],
    choice: Annotated[
        str | None,
        typer.Option(
            help="continue (dynasty mode, to 2069) | end (at December 2039); omit to show"
        ),
    ] = None,
) -> None:
    """M37 (52.1): the campaign's length, and the choice at a standard campaign's end."""
    from tst.sim.dynasty.mode import ContinueDynasty, EndCampaign, length, outcome

    settings, data = _context()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        data = _save_data(settings, path, data)
        with repository.read_session(path) as session:
            state = repository.read_state(session)
        if choice is not None:
            if choice not in ("continue", "end"):
                raise _fail("--choice is continue|end")
            founder = state.founder_of(state.player.id)
            actor = founder.id if founder is not None else 0
            action = ContinueDynasty(actor) if choice == "continue" else EndCampaign(actor)
            state = repository.run_action(path, data, action).new_state
    except SimError as exc:
        raise _fail(exc.message) from exc
    end = data.balance.dynasty.end_year if length(state) == "dynasty" else 2039
    typer.echo(
        f"{length(state).capitalize()} campaign to December {end}; "
        f"{format_turn(state.turn)}; {outcome(state, data.balance).replace('_', ' ')}"
    )


@app.command()
def inspect(
    save: Annotated[str, typer.Option(help="Save slug")],
    person: Annotated[
        str | None,
        typer.Option(help="'founder' or a person id: print TRUE values (debug only, not the API)"),
    ] = None,
) -> None:
    """Print the company summary (date, cash, burn, runway), or one person's true values."""
    settings, data = _context()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        with repository.open_session(path) as session:
            if person is not None:
                state = repository.load_state(session)
                _print_person(state, person, data)
                return
            ov = repository.player_overview(session, history=1, data=data)
    except SimError as exc:
        raise _fail(exc.message) from exc
    if ov.runway_months is None:
        runway = "n/a (not burning cash)"
    else:
        runway = f"{ov.runway_months} month{'' if ov.runway_months == 1 else 's'}"
    typer.echo(f"{ov.company_name} ({ov.slug}, {ov.scenario_id})")
    typer.echo(f"Date:    {ov.date_label} (turn {ov.turn})")
    typer.echo(f"Cash:    {format_money(ov.cash_cents)}")
    typer.echo(f"Burn:    {format_money(ov.monthly_burn_cents)} / month")
    typer.echo(f"Runway:  {runway} at this month's projected costs")
    mrr = ov.history[-1][1].mrr_cents if ov.history else 0
    typer.echo(f"MRR:     {format_money(mrr)} (ARR {format_money(12 * mrr)})")


def _print_person(state: GameState, which: str, data: LoadedData) -> None:
    """Debug view of TRUE values. Never expose this through the API (ADR-0007)."""
    if which == "founder":
        found = next((p for p in state.people if p.is_founder), None)
    elif which.isdigit():
        found = next((p for p in state.people if p.id == int(which)), None)
    else:
        raise _fail("--person takes 'founder' or a person id")
    if found is None:
        raise _fail(f"no person {which!r} in this save")
    game = data.game_data
    role = growth_role(found, game)
    typer.echo(f"{found.first_name} {found.last_name} (person {found.id}, {found.region})")
    typer.echo(f"Date:        {format_turn(state.turn)}; age {found.age(state.turn)}")
    kind = "best-fit role" if found.role is None else "role"
    employment = state.employment_of(found.id)
    level = employment.level if employment else found.level
    typer.echo(f"Role:        {role.key} ({kind}); level {level or 'n/a'}")
    typer.echo(
        f"Ability:     CA {current_ability(found, game):.1f} / PA {found.potential_ability:.1f}"
    )
    typer.echo(f"Interests:   {', '.join(found.interests)}; work style {found.work_style}")
    typer.echo(f"Tags:        {', '.join(found.tags) or '(none)'}")
    typer.echo("Skills:")
    for key, value in found.skills.items:
        marker = "*" if key in role.primary else ("+" if key in role.secondary else " ")
        typer.echo(f"  {marker} {key:<22} {value:5.2f}")
    typer.echo("Personality:")
    for key, value in found.personality.items:
        typer.echo(f"    {key:<22} {value:5.2f}")
    typer.echo("Hidden:")
    for key, value in found.hidden.items:
        typer.echo(f"    {key:<22} {value:5.2f}")


@app.command()
def score(save: Annotated[str, typer.Option(help="Save slug")]) -> None:
    """Print the company score now and its parts (30.1): public inputs only."""
    from tst.api.modes_views import score_out

    settings, data = _context()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        with repository.open_session(path) as session:
            state = repository.load_state(session)
            balances = repository.ledger_balances(session)
    except SimError as exc:
        raise _fail(exc.message) from exc
    out = score_out(state, state.player.id, balances, data)
    sandbox = state.mode is not None and state.mode.kind == "sandbox"
    note = " (Sandbox: kept out of the Hall of Fame and the Saves list)" if sandbox else ""
    typer.echo(f"{state.player.name}: {out.score} / 1,000{note}")
    for label, points in (
        ("Value", out.value_points),
        ("Growth", out.growth_points),
        ("Profit", out.profit_points),
        ("Leadership", out.leadership_points),
        ("Reputation", out.reputation_points),
    ):
        typer.echo(f"  {label:<11} {points:6.1f}")
    typer.echo(f"  Estimate    {format_money(out.estimate_cents)}")
    if out.last_december is not None:
        typer.echo(f"  Last December: {out.last_december}")


@app.command()
def rankings(
    save: Annotated[str, typer.Option(help="Save slug")],
    year: Annotated[int | None, typer.Option(help="The year; default the latest")] = None,
) -> None:
    """Print a January's industry rankings (30.4)."""
    from tst.api.modes_views import rankings_out

    settings, _ = _context()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        with repository.open_session(path) as session:
            state = repository.load_state(session)
    except SimError as exc:
        raise _fail(exc.message) from exc
    out = rankings_out(state, year)
    if out.year is None:
        typer.echo("No rankings yet: the first lists come out in January.")
        return
    typer.echo(f"Industry rankings {out.year}")
    for ranked in out.lists:
        typer.echo(f"\n{ranked.label}")
        for e in ranked.entries[:10]:  # tunable-exempt: lines printed per list
            you = " (you)" if e.is_you else ""
            typer.echo(f"  {e.place:>3}. {e.name}{you}  {e.value_label}")


@app.command("list")
def list_saves() -> None:
    """List saves in TST_SAVE_DIR."""
    settings = Settings()
    saves = repository.list_saves(settings.resolved_save_dir())
    if not saves:
        typer.echo("No saves.")
        return
    for s in saves:
        typer.echo(
            f"{s.slug:<24} {s.company_name:<30} {format_turn(s.current_turn):<9} {s.scenario_id}"
        )


# --- Saves manager (M7b) -------------------------------------------------------------------

saves_app = typer.Typer(no_args_is_help=True, help="Rename, duplicate, delete and restore saves")
app.add_typer(saves_app, name="saves")


def _save_file(save: str) -> Path:
    settings = Settings()
    try:
        return repository.existing_save_path(settings.resolved_save_dir(), save)
    except SimError as exc:
        raise _fail(exc.message) from exc


def _show_save(s: saves_db.SaveFile) -> str:
    size = f"{s.size_bytes / 1_000_000:.1f} MB"
    return (
        f"{s.slug:<28} {s.display_name:<32} {s.company_name:<24} {s.scenario_id:<22}"
        f" {s.difficulty:<9} {format_turn(s.current_turn):<9} turn {s.current_turn:<4}"
        f" {s.game_state:<16} {s.last_played:%Y-%m-%d %H:%M} {size}"
    )


@saves_app.command("list")
def saves_list() -> None:
    """Every save, most recently played first, with its state, last play and size."""
    found = saves_db.list_files(Settings().resolved_save_dir())
    if not found:
        typer.echo("No saves.")
    for s in found:
        typer.echo(_show_save(s))


@saves_app.command("rename")
def saves_rename(
    save: Annotated[str, typer.Option(help="Save slug")],
    name: Annotated[str, typer.Option(help="New display name (the company keeps its name)")],
) -> None:
    """Change a save's display name."""
    try:
        typer.echo(_show_save(saves_db.rename(_save_file(save), name)))
    except SimError as exc:
        raise _fail(exc.message) from exc


@saves_app.command("duplicate")
def saves_duplicate(
    save: Annotated[str, typer.Option(help="Save slug")],
    name: Annotated[str, typer.Option(help="The copy's display name")],
) -> None:
    """Save as: copy a save under a new name (not for Ironman saves)."""
    try:
        typer.echo(_show_save(saves_db.duplicate(_save_file(save), name)))
    except SimError as exc:
        raise _fail(exc.message) from exc


@saves_app.command("delete")
def saves_delete(
    save: Annotated[str, typer.Option(help="Save slug")],
    confirm: Annotated[str, typer.Option(help="Type the save slug again to confirm")],
) -> None:
    """Delete a save and its backups."""
    if confirm != save:
        raise _fail("--confirm must repeat the save slug")
    try:
        saves_db.delete(_save_file(save))
    except SimError as exc:
        raise _fail(exc.message) from exc
    typer.echo(f"Deleted {save}")


@saves_app.command("restore")
def saves_restore(
    save: Annotated[str, typer.Option(help="Save slug")],
    backup: Annotated[
        str | None, typer.Option(help="Backup file name; omit to list the backups")
    ] = None,
) -> None:
    """List a save's backups, or restore one as a new save (not for Ironman saves)."""
    path = _save_file(save)
    try:
        if backup is None:
            found = saves_db.backups(path)
            if not found:
                typer.echo("No backups.")
            for b in found:
                typer.echo(
                    f"{b.backup_id:<56} {b.kind:<12} {format_turn(b.turn):<9}"
                    f" {b.created:%Y-%m-%d %H:%M}"
                )
            return
        typer.echo(_show_save(saves_db.restore(path, backup)))
    except SimError as exc:
        raise _fail(exc.message) from exc


# --- Hiring (M1b) ---------------------------------------------------------------------------

search_app = typer.Typer(no_args_is_help=True, help="Open, close and list searches")
app.add_typer(search_app, name="search")

SaveOpt = Annotated[str, typer.Option("--save", help="Save slug")]


def _game(save: str) -> tuple[Path, LoadedData, GameState]:
    settings, data = _context()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        data = _save_data(settings, path, data)  # M25: its mod, if any
        with repository.open_session(path) as session:
            return path, data, repository.load_state(session)
    except SimError as exc:
        raise _fail(exc.message) from exc


def _actor(state: GameState) -> int:
    founder = state.founder_of(state.player.id)
    if founder is None:
        raise _fail("this save has no founder to act")
    return founder.id


def _run(path: Path, data: LoadedData, action: Action) -> ActionResult:
    try:
        return repository.run_action(path, data, action)
    except SimError as exc:
        raise _fail(exc.message) from exc


def _energy(state: GameState, data: LoadedData) -> str:
    e = views.energy(state, data)
    return f"energy {e.energy}/{e.max}"


def _ranges(attrs: list[Any], keys: Iterable[str]) -> str:
    by_key = {a.key: a for a in attrs}
    parts = []
    for key in keys:
        r = by_key[key].range
        shown = f"{r.min}" if r.min == r.max else f"{r.min}-{r.max}"
        parts.append(f"{by_key[key].label} {shown}")
    return ", ".join(parts)


@search_app.command("open")
def search_open(
    save: SaveOpt,
    role: Annotated[str, typer.Option(help="Role key, e.g. software_engineer")],
    channel: Annotated[str, typer.Option(help="network|job_post|recruiter")],
) -> None:
    """Open a search; candidates arrive at the end of this month."""
    path, data, state = _game(save)
    result = _run(path, data, OpenSearch(_actor(state), role, channel))  # type: ignore[arg-type]
    search = max(result.new_state.searches, key=lambda s: s.id)
    typer.echo(
        f"Opened search {search.id}: {search.role} via {search.channel}; "
        f"{_energy(result.new_state, data)}"
    )


@search_app.command("close")
def search_close(
    save: SaveOpt, search: Annotated[int, typer.Option("--search", help="Search id")]
) -> None:
    """Close a search (a job post stops costing money; its candidates stay until they expire)."""
    path, data, state = _game(save)
    _run(path, data, CloseSearch(_actor(state), search))
    typer.echo(f"Closed search {search}")


@search_app.command("list")
def search_list(save: SaveOpt) -> None:
    """List open searches."""
    _, data, state = _game(save)
    searches = state.open_searches(state.player.id)
    if not searches:
        typer.echo("No open searches.")
    for s in searches:
        out = views.search_out(state, s, data)
        cost = f", {format_money(out.monthly_cost_cents)}/month" if out.monthly_cost_cents else ""
        typer.echo(
            f"{out.search_id:>3}  {out.role_label:<22} {out.channel:<10} "
            f"opened {format_turn(out.opened_turn)}, {out.open_candidates} candidates{cost}"
        )


@app.command()
def candidates(save: SaveOpt) -> None:
    """List open candidates with what you know about them."""
    _, data, state = _game(save)
    company = state.player.id
    found = state.open_candidates(company)
    if not found:
        typer.echo("No candidates. Open a search and advance a turn.")
    for c in found:
        p = views.person_summary(state, company, c.person_id, data)
        assert p.candidacy is not None and p.role is not None
        role = data.game_data.role(p.role)
        made = p.candidacy.pending_offer
        pending = f"; offer {format_money(made.salary_cents)} pending" if made else ""
        if p.candidacy.offer_blocked_reason == views.INTERVIEW_REQUIRED:
            pending += "; interview first"
        typer.echo(
            f"{p.person_id:>4}  {p.name:<24} {p.level:<7} {p.role_label:<20} age {p.age:<3} "
            f"ask {format_money(p.candidacy.salary_expectation_cents)}  "
            f"until {format_turn(p.candidacy.expires_turn)}  potential {p.potential_phrase}"
            f"{pending}"
        )
        typer.echo(f"        {_ranges(p.skills, role.primary)}")


def _show_profile(path: Path, data: LoadedData, person_id: int) -> None:
    with repository.open_session(path) as session:
        state = repository.load_state(session)
        p = views.person_profile(session, state, state.player.id, person_id, data)
    typer.echo(f"{p.name} ({p.role_label}, {p.level}, age {p.age}); potential {p.potential_phrase}")
    if p.interests is not None:
        typer.echo(f"  interests {', '.join(p.interests)}; work style {p.work_style}")
    typer.echo(f"  skills: {_ranges(p.skills, [s.key for s in p.skills])}")
    typer.echo(f"  personality: {_ranges(p.personality, [t.key for t in p.personality])}")
    for tag in p.noticed_tags:
        typer.echo(f"  noticed: {p.name.split()[0]} {tag.text}")
    typer.echo(f"  {_energy(state, data)}")


@app.command()
def interview(
    save: SaveOpt, candidate: Annotated[int, typer.Option("--candidate", help="Candidate id")]
) -> None:
    """Interview a candidate (6 energy): narrows skills, personality and potential."""
    path, data, state = _game(save)
    _run(path, data, Interview(_actor(state), candidate))
    _show_profile(path, data, candidate)


@app.command()
def references(
    save: SaveOpt, candidate: Annotated[int, typer.Option("--candidate", help="Candidate id")]
) -> None:
    """Check a candidate's references (3 energy): narrows personality and potential."""
    path, data, state = _game(save)
    _run(path, data, ReferenceCheck(_actor(state), candidate))
    _show_profile(path, data, candidate)


@app.command()
def offer(
    save: SaveOpt,
    candidate: Annotated[int | None, typer.Option("--candidate", help="Candidate id")] = None,
    salary: Annotated[str, typer.Option(help="Annual salary in dollars, e.g. 92000")] = "",
    equity_bp: Annotated[int, typer.Option("--equity-bp", help="Equity in basis points")] = 0,
    preview: Annotated[bool, typer.Option(help="Show the hint without sending")] = False,
    company: Annotated[str | None, typer.Option(help="M14: bid for this company")] = None,
    price: Annotated[int, typer.Option(help="M14: the bid in cents")] = 0,
    cash_share: Annotated[float, typer.Option(help="M14: share paid in cash, 0-1")] = 1.0,
    hostile: Annotated[bool, typer.Option(help="M14: a hostile tender")] = False,
    brand: Annotated[bool, typer.Option(help="M14: keep it as a brand")] = False,
) -> None:
    """Make a job offer to --candidate (resolved at the next Continue; --preview shows the
    hint), or with --company and --price a bid for a company (M14, 28.3)."""
    if company is not None:
        _company_bid(save, company, price, cash_share, hostile, brand)
        return
    if candidate is None or not salary:
        raise _fail("give --candidate and --salary for a job offer, or --company and --price")
    path, data, state = _game(save)
    try:
        salary_cents = cents(salary)
    except SimError as exc:
        raise _fail(exc.message) from exc
    c = state.candidate(candidate)
    if c is None or c.status != "open":
        raise _fail(f"no open candidate {candidate}")
    if preview:
        pv = offer_preview(
            state, c, salary_cents, equity_bp, data.balance, data.game_data, _actor(state)
        )
        typer.echo(
            f"Hint: {pv.hint}. Offer is {pv.ratio:.2f}x the ask of "
            f"{format_money(pv.expectation_cents)}; below {format_money(pv.floor_cents)} "
            "is always declined."
        )
        for problem in pv.problems:
            typer.echo(f"  would break: {problem}")
        return
    result = _run(path, data, MakeOffer(_actor(state), candidate, salary_cents, equity_bp))
    made = result.new_state.pending_offer_for(candidate)
    assert made is not None
    typer.echo(
        f"Offer {made.id} sent: {format_money(salary_cents)} and {equity_bp} bp. "
        "The answer comes at the next Continue."
    )


@app.command()
def fire(save: SaveOpt, person: Annotated[int, typer.Option("--person", help="Person id")]) -> None:
    """Fire an employee: severance is paid now and everyone else loses morale."""
    path, data, state = _game(save)
    result = _run(path, data, Fire(_actor(state), person))
    severance = sum(ln.amount for e in result.ledger_entries for ln in e.lines if ln.amount > 0)
    typer.echo(f"Fired person {person}; severance {format_money(severance)}")


@app.command()
def people(save: SaveOpt) -> None:
    """List your staff."""
    _, data, state = _game(save)
    company = state.player.id
    for e in sorted(state.staff(company), key=lambda e: e.person_id):
        p = views.person_summary(state, company, e.person_id, data)
        assert p.employment is not None
        morale = "" if p.morale is None else f"  morale {p.morale:.0f}"
        notice = "  (on notice)" if p.employment.status == "notice" else ""
        typer.echo(
            f"{p.person_id:>4}  {p.name:<24} {p.employment.level:<9} {p.role_label:<22} "
            f"{format_money(p.employment.salary_cents):>13}/yr{morale}{notice}"
        )


@app.command()
def inbox(
    save: SaveOpt,
    all_items: Annotated[bool, typer.Option("--all", help="Show read items too")] = False,
    mark_read: Annotated[bool, typer.Option(help="Mark the shown items read")] = False,
) -> None:
    """Show inbox messages, newest first (unread only unless --all)."""
    path, _, state = _game(save)
    with repository.write_session(path) as session:
        items = inbox_db.list_inbox(session, state.player.id, unread_only=not all_items)
        if not items:
            typer.echo("No messages.")
        for m in items:
            flag = " " if m.read else "*"
            typer.echo(f"{flag} {format_turn(m.turn)}  {m.title}")
            typer.echo(f"    {m.body}")
            if mark_read and not m.read:
                inbox_db.mark_read(session, state.player.id, m.id)


# --- Organization (M2a) ---------------------------------------------------------------------

unit_app = typer.Typer(no_args_is_help=True, help="Create, dissolve, lead and staff org units")
app.add_typer(unit_app, name="unit")
plan_app = typer.Typer(no_args_is_help=True, help="Hiring plans run by delegates")
app.add_typer(plan_app, name="plan")

PreviewOpt = Annotated[bool, typer.Option(help="Show the effect without doing it")]
ROOT_UNIT = "root"  # --unit value for the company root
BP_PER_RATIO = 10_000
FOCUS_LABELS = {"current": "best now", "potential": "spotting potential"}


def _unit_arg(value: str | None) -> int | None:
    """A unit id, or None for the company root ('root' or omitted)."""
    if value is None or value == ROOT_UNIT:
        return None
    if not value.isdigit():
        raise _fail(f"--unit takes a unit id or '{ROOT_UNIT}'")
    return int(value)


def _org_preview(state: GameState, data: LoadedData, action: Action) -> None:
    pv = org_views.change_preview(state, action, data)
    if not pv.allowed:
        typer.echo(f"Not allowed: {pv.problem}")
        return
    typer.echo(f"Costs {pv.energy_cost} energy.")
    if not pv.morale_changes:
        typer.echo("No one's morale changes.")
    for change in pv.morale_changes:
        typer.echo(f"  {change.name:<24} morale {change.change:+.0f}")


def _org_run(save: str, action: Action, preview: bool = False) -> None:
    path, data, state = _game(save)
    if preview:
        _org_preview(state, data, action)
        return
    _run(path, data, action)
    typer.echo(f"Done; {_energy(_game(save)[2], data)}")


@app.command("org")
def org_tree(save: SaveOpt) -> None:
    """Show the org chart: units, leaders, members, and each manager's span."""
    _, data, state = _game(save)
    org = org_views.org_out(state, state.player.id, data)
    units = {u.unit_id: u for u in org.units}
    managers = {m.person_id: m for m in org.managers}

    def show(unit_id: int | None, depth: int) -> None:
        unit = units[unit_id]
        pad = "  " * depth
        own = unit.policy or f"inherits {unit.effective_policy}"
        label = unit.kind if unit_id is None else f"{unit.kind} {unit_id}"
        typer.echo(f"{pad}{unit.name} ({label}; {own}); leader {unit.leader_name or 'none'}")
        for m in unit.members:
            span = ""
            if m.person_id in managers:
                mgr = managers[m.person_id]
                over = "  OVER SPAN" if mgr.over_span else ""
                span = (
                    f"  manages {len(mgr.reports)} (limit {mgr.span_limit}, "
                    f"S {mgr.span_factor:.2f}){over}"
                )
            lead = " *" if m.is_leader else "  "
            typer.echo(f"{pad} {lead}{m.person_id:>4}  {m.name:<24} {m.role_label:<20}{span}")
        for child in unit.child_unit_ids:
            show(child, depth + 1)

    show(None, 0)
    if not org.departments_unlocked:
        typer.echo(
            f"Departments unlock at {data.balance.org.department_unlock_headcount} staff "
            f"(you have {org.headcount})."
        )


@unit_app.command("create")
def unit_create(
    save: SaveOpt,
    kind: Annotated[str, typer.Option(help="team|department")],
    name: Annotated[str, typer.Option(help="Unit name")],
    parent: Annotated[int | None, typer.Option(help="Parent department id (teams only)")] = None,
) -> None:
    """Create a team (under the company or a department) or a department."""
    path, data, state = _game(save)
    result = _run(path, data, CreateUnit(_actor(state), kind, name, parent))  # type: ignore[arg-type]
    unit = max(result.new_state.units, key=lambda u: u.id)
    typer.echo(f"Created {unit.kind} {unit.id}: {unit.name}; {_energy(result.new_state, data)}")


@unit_app.command("dissolve")
def unit_dissolve(
    save: SaveOpt, unit: Annotated[int, typer.Option(help="Unit id")], preview: PreviewOpt = False
) -> None:
    """Dissolve a unit: its members and teams move to its parent (members lose 2 morale)."""
    _org_run(save, DissolveUnit(_actor(_game(save)[2]), unit), preview)


@unit_app.command("rename")
def unit_rename(
    save: SaveOpt,
    unit: Annotated[int, typer.Option(help="Unit id")],
    name: Annotated[str, typer.Option(help="New name")],
) -> None:
    """Rename a department or team (free)."""
    _org_run(save, RenameUnit(_actor(_game(save)[2]), unit, name))


@unit_app.command("reparent")
def unit_reparent(
    save: SaveOpt,
    unit: Annotated[int, typer.Option(help="Team id")],
    parent: Annotated[str, typer.Option(help="Department id, or 'root'")],
    preview: PreviewOpt = False,
) -> None:
    """Move a team under a department or the company; its members go with it."""
    _org_run(save, MoveUnit(_actor(_game(save)[2]), unit, _unit_arg(parent)), preview)


@unit_app.command("lead")
def unit_lead(
    save: SaveOpt,
    unit: Annotated[int, typer.Option(help="Unit id")],
    person: Annotated[int | None, typer.Option(help="New leader (a member of the unit)")] = None,
    remove: Annotated[bool, typer.Option(help="Remove the current leader")] = False,
    preview: PreviewOpt = False,
) -> None:
    """Set, replace or remove a unit's leader."""
    if (person is None) == (not remove):
        raise _fail("give --person or --remove")
    _org_run(save, SetLeader(_actor(_game(save)[2]), unit, None if remove else person), preview)


@unit_app.command("move")
def unit_move(
    save: SaveOpt,
    person: Annotated[int, typer.Option(help="Person id")],
    unit: Annotated[str | None, typer.Option(help="Unit id, or 'root'")] = None,
    preview: PreviewOpt = False,
) -> None:
    """Move someone to another unit (they lose 2 morale)."""
    _org_run(save, MovePerson(_actor(_game(save)[2]), person, _unit_arg(unit)), preview)


@unit_app.command("policy")
def unit_policy(
    save: SaveOpt,
    policy: Annotated[str, typer.Option(help="office|remote|inherit")],
    unit: Annotated[str | None, typer.Option(help="Unit id, or 'root' for the company")] = None,
) -> None:
    """Set a unit's (or the company's) work-location policy."""
    chosen = None if policy == "inherit" else policy
    _org_run(save, SetPolicy(_actor(_game(save)[2]), _unit_arg(unit), chosen))  # type: ignore[arg-type]


def _pay_preview(state: GameState, data: LoadedData, action: GiveRaise | Promote) -> None:
    pv = org_views.pay_preview(state, action, data)
    if not pv.allowed:
        typer.echo(f"Not allowed: {pv.problem}")
    typer.echo(
        f"Level {pv.level} -> {pv.new_level}; salary {format_money(pv.salary_cents)} -> "
        f"{format_money(pv.new_salary_cents)}; market rate {format_money(pv.market_rate_cents)}"
        f" -> {format_money(pv.new_market_rate_cents)}"
    )
    typer.echo(
        f"Pay term {pv.pay_term:+.1f} -> {pv.new_pay_term:+.1f}; one-off morale "
        f"{pv.morale_change:+.0f}; costs {pv.energy_cost} energy"
    )


@app.command("raise")
def give_raise(
    save: SaveOpt,
    person: Annotated[int, typer.Option(help="Person id")],
    salary: Annotated[str, typer.Option(help="New annual salary in dollars, e.g. 98000")],
    preview: PreviewOpt = False,
) -> None:
    """Change someone's salary from the next payroll (5%+ raises lift morale once a year)."""
    path, data, state = _game(save)
    try:
        salary_cents = cents(salary)
    except SimError as exc:
        raise _fail(exc.message) from exc
    action = GiveRaise(_actor(state), person, salary_cents)
    if preview:
        _pay_preview(state, data, action)
        return
    result = _run(path, data, action)
    typer.echo(
        f"Salary of person {person} is now {format_money(salary_cents)}; "
        f"{_energy(result.new_state, data)}"
    )


@app.command()
def promote(
    save: SaveOpt,
    person: Annotated[int, typer.Option(help="Person id")],
    preview: PreviewOpt = False,
) -> None:
    """Promote someone one level (+5 morale; the new level's market rate applies)."""
    path, data, state = _game(save)
    action = Promote(_actor(state), person)
    if preview:
        _pay_preview(state, data, action)
        return
    result = _run(path, data, action)
    employment = result.new_state.employment_of(person)
    assert employment is not None
    typer.echo(f"Person {person} is now {employment.level}; {_energy(result.new_state, data)}")


def _ratio_bp(ratio: float) -> int:
    return round(ratio * BP_PER_RATIO)


def _plan_line(plan: Any) -> str:
    activity = plan.last_activity
    last = f"; {activity.date_label}: {activity.summary}" if activity else ""
    return (
        f"{plan.plan_id:>3}  {plan.role_label:<20} {plan.hired}/{plan.target} hired, "
        f"{plan.pending_offers} pending  owner {plan.owner_name} ({plan.owner_energy} energy)  "
        f"unit {plan.unit_name}  {plan.channel} at {plan.ratio_bp / BP_PER_RATIO:.2f}x  "
        f"{FOCUS_LABELS.get(plan.focus, plan.focus)}  "
        f"[{plan.status}]{last}"
    )


@plan_app.command("create")
def plan_create(
    save: SaveOpt,
    owner: Annotated[int, typer.Option(help="Delegate's person id (not the founder)")],
    role: Annotated[str, typer.Option(help="Role key, e.g. software_engineer")],
    target: Annotated[int, typer.Option(help="Hires wanted")],
    channel: Annotated[str, typer.Option(help="any|job_post|recruiter|network")] = "any",
    ratio: Annotated[float, typer.Option(help="Salary offered as a multiple of the ask")] = 1.0,
    equity_bp: Annotated[int, typer.Option("--equity-bp", help="Equity per offer, bp")] = 0,
    unit: Annotated[str | None, typer.Option(help="Unit the hires join, or 'root'")] = None,
    focus: Annotated[
        str, typer.Option(help="current (best now) or potential (juniors and mids)")
    ] = "current",
) -> None:
    """Create a hiring plan; the delegate works it each month on their own energy."""
    path, data, state = _game(save)
    action = CreatePlan(
        _actor(state),
        owner,
        role,
        target,
        channel,  # type: ignore[arg-type]
        _ratio_bp(ratio),
        equity_bp,
        _unit_arg(unit),
        focus,  # type: ignore[arg-type]
    )
    result = _run(path, data, action)
    plan = max(result.new_state.plans, key=lambda p: p.id)
    typer.echo(_plan_line(org_views.plan_out(result.new_state, plan, data)))


@plan_app.command("list")
def plan_list(save: SaveOpt) -> None:
    """List hiring plans that are not closed."""
    _, data, state = _game(save)
    plans = state.live_plans(state.player.id)
    if not plans:
        typer.echo("No hiring plans.")
    for plan in plans:
        typer.echo(_plan_line(org_views.plan_out(state, plan, data)))


@plan_app.command("update")
def plan_update(
    save: SaveOpt,
    plan: Annotated[int, typer.Option(help="Plan id")],
    owner: Annotated[int | None, typer.Option(help="New delegate")] = None,
    target: Annotated[int | None, typer.Option(help="Hires wanted")] = None,
    channel: Annotated[str | None, typer.Option(help="any|job_post|recruiter|network")] = None,
    ratio: Annotated[float | None, typer.Option(help="Salary multiple of the ask")] = None,
    equity_bp: Annotated[int | None, typer.Option("--equity-bp", help="Equity, bp")] = None,
    unit: Annotated[str | None, typer.Option(help="Unit id, or 'root'")] = None,
    focus: Annotated[str | None, typer.Option(help="current or potential")] = None,
) -> None:
    """Change a plan; a paused plan restarts once its owner is on staff."""
    path, data, state = _game(save)
    current = state.plan(plan)
    if current is None or current.status == "closed":
        raise _fail(f"no hiring plan {plan}")
    action = UpdatePlan(
        _actor(state),
        plan,
        owner_id=current.owner_id if owner is None else owner,
        role=current.role,
        target=current.target if target is None else target,
        channel=current.channel if channel is None else channel,  # type: ignore[arg-type]
        ratio_bp=current.ratio_bp if ratio is None else _ratio_bp(ratio),
        equity_bp=current.equity_bp if equity_bp is None else equity_bp,
        unit_id=current.unit_id if unit is None else _unit_arg(unit),
        focus=current.focus if focus is None else focus,  # type: ignore[arg-type]
    )
    result = _run(path, data, action)
    updated = result.new_state.plan(plan)
    assert updated is not None
    typer.echo(_plan_line(org_views.plan_out(result.new_state, updated, data)))


@plan_app.command("close")
def plan_close(save: SaveOpt, plan: Annotated[int, typer.Option(help="Plan id")]) -> None:
    """Close a plan (free). Offers it already made still get their answer."""
    path, data, state = _game(save)
    _run(path, data, ClosePlan(_actor(state), plan))
    typer.echo(f"Closed hiring plan {plan}")


@app.command()
def morale(save: SaveOpt, person: Annotated[int, typer.Option(help="Person id")]) -> None:
    """Why someone's morale is moving: this month's target, term by term (what you know)."""
    path, data, _ = _game(save)
    with repository.open_session(path) as session:
        state = repository.load_state(session)
        cash = company_cash(repository.ledger_balances(session), state.player.id)
    projected = sum(
        a for _, _, a in monthly_costs(state, state.player.id, data.balance, data.game_data)
    )
    try:
        b = org_views.morale_breakdown(state, state.player.id, person, data, cash, projected)
    except SimError as exc:
        raise _fail(exc.message) from exc
    name = views.person_name(state.person(person))
    manager = f"; manager {b.manager_name}" if b.manager_name else ""
    typer.echo(f"{name}: morale {b.morale:.1f}, heading for {b.target:.1f}{manager}")
    for t in b.terms:
        typer.echo(f"  {t.label:<34} {t.value:+7.2f}")


# --- Products and markets (M3a) -------------------------------------------------------------

product_app = typer.Typer(no_args_is_help=True, help="Create, price, staff and launch products")
app.add_typer(product_app, name="product")
ProductOpt = Annotated[int, typer.Option("--product", help="Product id")]
HISTORY_MONTHS = 12


def _dollars(value: str) -> int:
    try:
        return cents(value)
    except SimError as exc:
        raise _fail(exc.message) from exc


def _product_out(path: Path, state: GameState, data: LoadedData, product_id: int) -> Any:
    try:
        product = own_product(state, state.player.id, product_id)
    except SimError as exc:
        raise _fail(exc.message) from exc
    with repository.open_session(path) as session:
        history = repository.product_history(session, product.id, state.turn - HISTORY_MONTHS)
    return product_views.product_out(state, product, history, data)


def _product_line(p: Any) -> str:
    return (
        f"{p.product_id:>3}  {p.name:<24} {p.category_label:<16} {p.lifecycle_label:<15} "
        f"Q {p.quality:5.1f}  F {p.feature_score:5.1f}  brand {p.brand:5.1f}  "
        f"MRR {format_money(p.mrr_cents)}"
    )


def _product_done(save: str, product_id: int, action: Action) -> None:
    path, data, _ = _game(save)
    result = _run(path, data, action)
    out = _product_out(path, result.new_state, data, product_id)
    typer.echo(_product_line(out))
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command()
def products(save: SaveOpt) -> None:
    """List your products."""
    path, data, state = _game(save)
    found = state.company_products(state.player.id)
    if not found:
        typer.echo("No products. Create one with `tst product create`.")
    for product in found:
        typer.echo(_product_line(_product_out(path, state, data, product.id)))


@product_app.command("create")
def product_create(
    save: SaveOpt,
    name: Annotated[str, typer.Option(help="Product name")],
    category: Annotated[str, typer.Option(help="b2b_saas|dev_tools|consumer_apps|cybersecurity")],
    segments: Annotated[str, typer.Option(help="Comma-separated, e.g. smb,mid_market")],
) -> None:
    """Create a product in development (quality 10, no features yet)."""
    _, _, state = _game(save)
    chosen = tuple(s.strip() for s in segments.split(",") if s.strip())
    action = CreateProduct(_actor(state), name, category, chosen)
    _product_done(save, state.next_ids.product, action)


@product_app.command("show")
def product_show(save: SaveOpt, product: ProductOpt) -> None:
    """Scores, segments, team, launch readiness and recent history of one product."""
    path, data, state = _game(save)
    p = _product_out(path, state, data, product)
    typer.echo(_product_line(p))
    rot = "; nobody works on it, so quality is falling" if p.rotting else ""
    typer.echo(f"  pace {p.pace}{rot}; marketing {format_money(p.marketing_budget_cents)}/month")
    typer.echo(f"  units: {', '.join(u.name for u in p.assigned_units) or 'none'}")
    for label, people in (
        ("builders", p.builders),
        ("sellers", p.sellers),
        ("marketers", p.marketers),
    ):
        typer.echo(f"  {label}: {', '.join(x.name for x in people) or 'none'}")
    for seg in p.segments:
        price = "no price" if seg.price_cents is None else f"{format_money(seg.price_cents)}/mo"
        appeal = "" if seg.appeal is None else f"  appeal {seg.appeal:.1f}"
        churn = "" if seg.churn_rate is None else f"  churn {seg.churn_rate:.1%}"
        typer.echo(
            f"  {seg.label:<11} {price:<14} customers {seg.customers:,.0f}  "
            f"share {seg.share_of_served:.1%}{appeal}{churn}  MRR {format_money(seg.mrr_cents)}"
        )
        if seg.note:
            typer.echo(f"    {seg.note}")
    if p.status == "in_development":
        if p.launch.ready:
            typer.echo("  Ready to launch: tst product launch")
        else:
            typer.echo(f"  Launch needs: {'; '.join(p.launch.missing)}")
    for m in p.history[-6:]:
        typer.echo(
            f"    {m.date_label}  {m.segment:<11} Q {m.quality:5.1f}  F {m.feature_score:5.1f}  "
            f"customers {m.customers:,.0f} (+{m.new:,.1f} / -{m.churned:,.1f})  "
            f"revenue {format_money(m.revenue_cents)}"
        )


@product_app.command("price")
def product_price(
    save: SaveOpt,
    product: ProductOpt,
    segment: Annotated[str, typer.Option(help="Segment key, e.g. smb")],
    price: Annotated[str, typer.Option(help="Monthly price in dollars, e.g. 40 or 0.35")],
    preview: Annotated[bool, typer.Option(help="Show appeal and share* without saving")] = False,
) -> None:
    """Set a segment's monthly price, or preview it against today's competitors."""
    _, data, state = _game(save)
    price_cents = _dollars(price)
    if preview:
        try:
            pv = product_views.price_preview(
                state, own_product(state, state.player.id, product), segment, price_cents, data
            )
        except SimError as exc:
            raise _fail(exc.message) from exc
        now = ""
        if pv.current_appeal is not None and pv.current_choice_share is not None:
            now = f" (now {pv.current_appeal:.1f}, {pv.current_choice_share:.1%})"
        typer.echo(
            f"At {format_money(price_cents)}: price score {pv.price_score:.1f}, "
            f"appeal {pv.appeal:.1f}, share* {pv.choice_share:.1%}{now}"
        )
        return
    _product_done(save, product, SetPrice(_actor(state), product, segment, price_cents))


@product_app.command("segment")
def product_segment(
    save: SaveOpt,
    product: ProductOpt,
    segment: Annotated[str, typer.Option(help="Segment key to add")],
) -> None:
    """Sell into another segment of the category (it needs a price before it sells)."""
    _, _, state = _game(save)
    _product_done(save, product, AddSegment(_actor(state), product, segment))


@product_app.command("assign")
def product_assign(
    save: SaveOpt,
    product: ProductOpt,
    unit: Annotated[str | None, typer.Option(help="Unit id, or root for the company")] = None,
) -> None:
    """Put a unit (default: the company root, with the founder) on the product."""
    _, _, state = _game(save)
    _product_done(save, product, AssignUnit(_actor(state), product, _unit_arg(unit)))


@product_app.command("unassign")
def product_unassign(
    save: SaveOpt,
    product: ProductOpt,
    unit: Annotated[str | None, typer.Option(help="Unit id, or root for the company")] = None,
) -> None:
    """Take a unit (default: the company root) off the product."""
    _, _, state = _game(save)
    unit_id = _unit_arg(unit)
    if assignment_of(state, state.player.id, unit_id) != product:
        raise _fail(f"that unit does not work on product {product}")
    _product_done(save, product, UnassignUnit(_actor(state), unit_id))


@product_app.command("marketing")
def product_marketing(
    save: SaveOpt,
    product: ProductOpt,
    budget: Annotated[str, typer.Option(help="Monthly budget in dollars, e.g. 10000")],
) -> None:
    """Set the monthly marketing budget (paid each month; builds brand)."""
    _, _, state = _game(save)
    _product_done(save, product, SetMarketing(_actor(state), product, _dollars(budget)))


@product_app.command("launch")
def product_launch(save: SaveOpt, product: ProductOpt) -> None:
    """Launch (quality 25 and feature score 30 needed, and a price in every segment)."""
    _, _, state = _game(save)
    _product_done(save, product, LaunchProduct(_actor(state), product))


@product_app.command("sunset")
def product_sunset(save: SaveOpt, product: ProductOpt) -> None:
    """Sunset a live product: no new customers, faster churn, retired when none remain."""
    _, _, state = _game(save)
    _product_done(save, product, SunsetProduct(_actor(state), product))


@product_app.command("cancel")
def product_cancel(save: SaveOpt, product: ProductOpt) -> None:
    """Cancel a product in development: it retires at once and its units are freed."""
    path, data, state = _game(save)
    result = _run(path, data, CancelProduct(_actor(state), product))
    cancelled = result.new_state.product(product)
    name = cancelled.name if cancelled is not None else f"product {product}"
    typer.echo(f"Cancelled {name}; {_energy(result.new_state, data)}")


@app.command()
def market(
    save: SaveOpt,
    category: Annotated[str, typer.Option(help="b2b_saas|dev_tools|consumer_apps|cybersecurity")],
) -> None:
    """Every product in a category's market, segment by segment (* marks yours)."""
    _, data, state = _game(save)
    try:
        out = product_views.market_out(state, category, data)
    except SimError as exc:
        raise _fail(exc.message) from exc
    typer.echo(out.label)
    for seg in out.segments:
        typer.echo(
            f"  {seg.label}: {seg.addressable:,} addressable, "
            f"{seg.served:,.0f} served ({seg.reach})"
        )
        for p in seg.products:
            mine = "*" if p.is_player else " "
            typer.echo(
                f"   {mine} {p.name:<24} {p.company_name:<14} "
                f"{format_money(p.price_cents):>11}/mo  "
                f"Q {p.quality:3.0f} F {p.feature_score:3.0f} B {p.brand:3.0f}  "
                f"appeal {p.appeal:5.1f}  customers {p.customers:>11,.0f} "
                f"({p.share_of_served:5.1%})  churn {p.churn_rate:.1%}"
            )


@app.command()
def scout(save: SaveOpt, search: Annotated[int, typer.Option(help="Search id")]) -> None:
    """Scout every open candidate of a search yourself (20 energy)."""
    path, data, state = _game(save)
    result = _run(path, data, ScoutSearch(_actor(state), search))
    company = state.player.id
    scouted = sum(1 for c in result.new_state.open_candidates(company) if c.search_id == search)
    typer.echo(f"Scouted {scouted} candidates; {_energy(result.new_state, data)}")


# --- Finance (M4a) --------------------------------------------------------------------------

round_app = typer.Typer(no_args_is_help=True, help="Priced rounds: start, term sheets, accept")
app.add_typer(round_app, name="round")
bridge_app = typer.Typer(no_args_is_help=True, help="Bridge SAFEs from existing investors")
app.add_typer(bridge_app, name="bridge")


def _pct(fraction: float) -> str:
    return f"{fraction * 100:.2f}%"


@app.command()
def statements(
    save: SaveOpt,
    period: Annotated[str, typer.Option(help="month|quarter|year")] = "month",
) -> None:
    """Profit and loss, cash flow and the balance sheet by closed period (formulas.md 14.1)."""
    path, data, state = _game(save)
    if period not in fs.PERIODS:
        raise _fail(f"period must be one of {', '.join(fs.PERIODS)}")
    with repository.open_session(path) as session:
        lines = repository.ledger_lines(session, state.player.id)
    out = finance_views.statements_out(state, lines, period, data)
    if not out.periods:
        typer.echo("No month has closed yet.")
    for p in out.periods:
        pnl, flow, sheet = p.profit_and_loss, p.cash_flow, p.balance_sheet
        partial = "" if p.complete else " (so far)"
        typer.echo(f"{p.label}{partial}")
        typer.echo(
            f"  revenue {format_money(pnl.total_revenue_cents)}  gross margin "
            f"{format_money(pnl.gross_margin_cents)}  operating result "
            f"{format_money(pnl.operating_result_cents)}  net {format_money(pnl.net_result_cents)}"
        )
        typer.echo(
            f"  cash flow: operating {format_money(flow.operating_cents)}  financing "
            f"{format_money(flow.financing_cents)}  "
            f"change {format_money(flow.change_in_cash_cents)}"
        )
        typer.echo(
            f"  balance sheet: assets {format_money(sheet.total_assets_cents)} = liabilities "
            f"and equity {format_money(sheet.total_liabilities_and_equity_cents)} "
            f"(accumulated result {format_money(sheet.accumulated_result_cents)})"
        )


@app.command()
def captable(save: SaveOpt) -> None:
    """Holders, classes, shares and percentages, and every option grant (14.2)."""
    path, data, state = _game(save)
    with repository.open_session(path) as session:
        names = repository.person_names(session, [g.person_id for g in state.grants])
    out = finance_views.captable_out(state, names, data)
    typer.echo(f"Fully diluted: {out.fd_shares:,} shares at ${out.share_price_dollars} a share")
    for h in out.holders:
        typer.echo(f"  {h.holder:<28} {h.share_class:<16} {h.shares:>12,}  {_pct(h.fraction):>7}")
    typer.echo(
        f"Options: {out.granted_options:,} granted ({out.vested_options:,} vested), "
        f"{out.unallocated_options:,} unallocated ({out.pool_left_bp} bp left for offers)"
    )
    for g in out.grants:
        staff = "" if g.on_staff else " (left)"
        typer.echo(
            f"  {g.name}{staff}: {g.granted:,} from {g.start_label}, {g.vested:,} vested, "
            f"{g.unvested:,} unvested"
        )


@app.command()
def safe(
    save: SaveOpt,
    amount: Annotated[str, typer.Option(help="Dollars, e.g. 300000")],
    cap: Annotated[str, typer.Option(help="Post-money valuation cap in dollars")],
    preview: Annotated[bool, typer.Option(help="Show the hint band without raising")] = False,
) -> None:
    """Raise money on a SAFE; investors answer at the next advance (14.4)."""
    path, data, state = _game(save)
    amount_cents, cap_cents = _dollars(amount), _dollars(cap)
    hint = finance_views.safe_hint_out(state, amount_cents, cap_cents, data)
    typer.echo(f"Hint: {hint.hint}; the holders would get {_pct(hint.fraction)} at the next round")
    if preview:
        for problem in hint.problems:
            typer.echo(f"  cannot: {problem}")
        return
    result = _run(path, data, RaiseSafe(_actor(state), amount_cents, cap_cents))
    typer.echo(f"SAFE raised for {format_money(amount_cents)}; {_energy(result.new_state, data)}")


@round_app.command("start")
def round_start(
    save: SaveOpt,
    series: Annotated[str, typer.Option(help="seed|a|b")],
    target: Annotated[str, typer.Option(help="Target amount in dollars")],
) -> None:
    """Start a priced round; term sheets arrive at the next advance (14.5)."""
    path, data, state = _game(save)
    result = _run(path, data, StartRound(_actor(state), series, _dollars(target)))
    typer.echo(f"Round started; {_energy(result.new_state, data)}")


@round_app.command("sheets")
def round_sheets(save: SaveOpt) -> None:
    """The open round's term sheets, with the founder's ownership after each."""
    _, data, state = _game(save)
    out = finance_views.rounds_out(state, data)
    current = next((r for r in out.rounds if r.status in ("open", "accepted")), None)
    guide = out.next
    if current is None:
        why = "allowed" if guide.allowed else (guide.problem or "")
        typer.echo(f"No round is open. Next: {guide.series_label or 'none'} ({why})")
        return
    typer.echo(f"{current.series_label}: {current.status}, open until {current.expires_label}")
    founder = state.founder_of(state.player.id)
    for t in current.term_sheets:
        sheet = state.term_sheet(t.sheet_id)
        mine = ""
        if sheet is not None and t.status == "offered" and founder is not None:
            pv = finance_views.round_preview_out(state, sheet, data)
            line = next((x for x in pv.lines if x.holder == views.person_name(founder)), None)
            mine = f"; you own {_pct(line.fraction_after)} after" if line else ""
        typer.echo(
            f"  sheet {t.sheet_id}: {t.firm_name} {format_money(t.amount_cents)} at "
            f"{format_money(t.pre_money_cents)} pre-money ({t.status}){mine}"
        )


@round_app.command("accept")
def round_accept(save: SaveOpt, sheet: Annotated[int, typer.Option(help="Term sheet id")]) -> None:
    """Accept a term sheet; the round closes at the next advance."""
    path, data, state = _game(save)
    result = _run(path, data, AcceptTermSheet(_actor(state), sheet))
    typer.echo(f"Accepted sheet {sheet}; {_energy(result.new_state, data)}")


@bridge_app.command("accept")
def bridge_accept(save: SaveOpt) -> None:
    """Accept the open bridge offer; its money arrives at the next advance (14.7)."""
    path, data, state = _game(save)
    offers = [
        s
        for s in state.company_safes(state.player.id)
        if s.kind == "bridge" and s.status == "offered"
    ]
    if not offers:
        raise _fail("there is no bridge offer to accept")
    offer = offers[-1]
    result = _run(path, data, AcceptBridge(_actor(state), offer.id))
    typer.echo(
        f"Bridge of {format_money(offer.amount_cents)} accepted; {_energy(result.new_state, data)}"
    )


@app.command()
def board(save: SaveOpt) -> None:
    """Directors, their confidence, and how close a removal vote is (14.6)."""
    _, data, state = _game(save)
    out = finance_views.board_out(state, data)
    if not out.directors:
        typer.echo("No board yet: it forms with the first priced round.")
        return
    avg = "n/a" if out.average_confidence is None else f"{out.average_confidence:.0f}"
    typer.echo(
        f"Board confidence {avg} ({out.label}); "
        f"{out.votes_to_remove} of {out.seats} would vote to remove you"
    )
    for d in out.directors:
        conf = "backs you" if d.confidence is None else f"{d.confidence:.0f} ({d.label})"
        firm = f", {d.firm_name}" if d.firm_name else ""
        typer.echo(f"  {d.kind:<12} {d.name}{firm}: {conf}")
    if state.ended:
        typer.echo(f"Game over: {state.save_meta.game_state.replace('_', ' ')}")


# --- Infrastructure (M12a, formulas.md 22) -------------------------------------------------


def _infrastructure(path: Path, state: GameState, data: LoadedData) -> Any:
    from tst.api.facility_views import infrastructure_out
    from tst.api.routers.facilities import _stored

    return infrastructure_out(state, data, _stored(path, state, data), state.player.id)


@app.command()
def facilities(save: SaveOpt) -> None:
    """Component indexes, your data centres, contracts and Cloud hosting (22.6)."""
    path, data, state = _game(save)
    out = _infrastructure(path, state, data)
    for c in out.components:
        typer.echo(
            f"{c.label:<18} index {c.index:.2f} ({c.change_12m:+.0%} in 12 months), "
            f"allocation {c.allocation:.0%}: {c.note}"
        )
    for s in out.spot:
        typer.echo(f"Spot {s.label:<16} {format_money(s.cents_per_unit)} a CU a month")
    if not out.facilities:
        typer.echo("No data centres. Build one with tst build-dc.")
    for f in out.facilities:
        if f.status == "building":
            state_text = f"building, ready {f.ready}"
        else:
            rel = "-" if f.reliability is None else f"{f.reliability:.0f}"
            per = "-" if f.cost_per_used_cents is None else format_money(f.cost_per_used_cents)
            state_text = (
                f"own {f.own_use:,.0f} sold {f.sold_use:,.0f} free {f.free:,.0f} "
                f"({f.utilization:.0%}); reliability {rel}; {per} per used CU "
                f"(spot {format_money(f.spot_cents)})"
            )
        typer.echo(
            f"{f.facility_id:>4} {f.name:<44} {f.units:>6,} {f.unit}  staff {f.staff}/"
            f"{f.staff_needed}  book {format_money(f.book_value_cents)}; {state_text}"
        )
    for k in out.contracts:
        typer.echo(
            f"Contract {k.contract_id}: {k.good_label} at {k.index:.2f}, {k.used}/{k.volume} "
            f"used, until {k.ends} ({k.status})"
        )
    cloud = out.cloud
    if cloud.selling:
        typer.echo(
            f"Cloud hosting: {cloud.customers:,.0f} customers, {cloud.units_sold:,.0f} CU, "
            f"{format_money(cloud.revenue_cents)} a month; {cloud.outages_12m} outages in 12 months"
        )


@app.command("build-dc")
def build_dc(
    save: SaveOpt,
    region: Annotated[str, typer.Option(help="Region key, e.g. north_america")],
    kind: Annotated[str, typer.Option(help="general or gpu")] = "general",
    cu: Annotated[int, typer.Option(help="100, 500, 2000 or 10000")] = 500,
    contract: Annotated[int | None, typer.Option(help="Component contract id")] = None,
) -> None:
    """Build a data centre: capex paid over the build; energy 12 (22.2)."""
    from tst.sim.actions.facilities import BuildFacility

    path, data, state = _game(save)
    key = kind if kind in data.balance.facility.kinds else f"data_centre_{kind}"
    result = _run(path, data, BuildFacility(_founder(state), key, region, cu, contract))
    facility = max(result.new_state.company_facilities(state.player.id), key=lambda f: f.id)
    late = facility.capacity - facility.on_time
    typer.echo(
        f"Ordered data centre {facility.id}: {cu:,} CU for {format_money(facility.capex_cents)}"
        f", live {format_turn(facility.ready_turn)}"
        + (f" ({late:,} CU late, {format_turn(facility.late_turn)})" if late else "")
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("sell-dc")
def sell_dc(save: SaveOpt, facility: Annotated[int, typer.Option(help="Data centre id")]) -> None:
    """Sell a data centre for half its book value; energy 12 (22.2)."""
    from tst.sim.actions.facilities import SellFacility

    path, data, state = _game(save)
    result = _run(path, data, SellFacility(_founder(state), facility))
    typer.echo(f"Sold data centre {facility}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("staff-dc")
def staff_dc(
    save: SaveOpt,
    facility: Annotated[int, typer.Option(help="Data centre id")],
    unit: Annotated[int | None, typer.Option(help="Unit id; omit for nobody")] = None,
) -> None:
    """The unit whose DevOps and security engineers staff a data centre; energy 2."""
    from tst.sim.actions.facilities import StaffFacility

    path, data, state = _game(save)
    result = _run(path, data, StaffFacility(_founder(state), facility, unit))
    typer.echo(f"Data centre {facility} is staffed by unit {unit}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command()
def contract(
    save: SaveOpt,
    index: Annotated[str, typer.Option(help="Component: server or gpu")],
    months: Annotated[int, typer.Option(help="12 to 36")],
    cu: Annotated[int, typer.Option(help="CU of builds it covers")],
) -> None:
    """Lock a component price for builds, with full allocation; take-or-pay; energy 6."""
    from tst.sim.actions.facilities import SignContract

    path, data, state = _game(save)
    result = _run(path, data, SignContract(_founder(state), index, months, cu))
    signed = max(result.new_state.company_contracts(state.player.id), key=lambda c: c.id)
    typer.echo(
        f"Contract {signed.id}: {cu:,} CU of {index} builds at index {signed.index:.2f} "
        f"until {format_turn(signed.end_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("sell-capacity")
def sell_capacity(save: SaveOpt) -> None:
    """Start selling spare data-centre capacity as Cloud hosting (22.3)."""
    from tst.sim.actions.facilities import SellCapacity

    path, data, state = _game(save)
    result = _run(path, data, SellCapacity(_founder(state)))
    typer.echo("Selling spare capacity as Cloud hosting")
    typer.echo(f"  {_energy(result.new_state, data)}")


# --- Hardware and chips (M12b, formulas.md 26) ---------------------------------------------


@app.command()
def hardware(save: SaveOpt) -> None:
    """Plants, contracts, chips, contract-manufacturing sales and the hardware indexes (26.5)."""
    from tst.api.hardware_views import hardware_out
    from tst.api.routers.facilities import _stored

    path, data, state = _game(save)
    out = hardware_out(state, data, _stored(path, state, data))
    for c in out.components:
        typer.echo(
            f"{c.label:<20} index {c.index:.2f} ({c.change_12m:+.0%} in 12 months), "
            f"allocation {c.allocation:.0%}: {c.note}"
        )
    for prod in out.products:
        margin = "-" if prod.gross_margin is None else f"{prod.gross_margin:.0%}"
        lines = ", ".join(f"{line.line} {format_money(line.cents)}" for line in prod.lines)
        typer.echo(
            f"{prod.product_id:>4} {prod.name:<28} unit cost "
            f"{format_money(prod.unit_cost_cents)} ({lines}); margin {margin}; sold "
            f"{prod.units_sold:,.0f}, lost {prod.units_lost:,.0f}"
        )
    if not out.plants:
        typer.echo("No assembly plants. Build one with tst build-plant.")
    for f in out.plants:
        per = (
            "-" if f.cost_per_good_unit_cents is None else format_money(f.cost_per_good_unit_cents)
        )
        y = "-" if f.plant_yield is None else f"{f.plant_yield:.1%}"
        typer.echo(
            f"{f.facility_id:>4} {f.name:<36} {f.units:>7,} units/month {f.status}; own "
            f"{f.own_use:,.0f} sold {f.sold_use:,.0f} ({f.utilization:.0%}); yield {y}; staff "
            f"{f.staff}/{f.staff_needed}; {per} a good unit (contract fee "
            f"{format_money(f.contract_fee_cents)})"
        )
    for k in out.contracts:
        typer.echo(
            f"Contract {k.contract_id} ({k.kind}): {k.product_name} with {k.supplier_label}, "
            f"{k.units:,} a month at {format_money(k.price_cents)}, used {k.used:,.0f} of "
            f"{k.delivered:,.0f}, take-or-pay {format_money(k.take_or_pay_cents)}, until {k.ends}"
        )
    for chip in out.chips:
        typer.echo(
            f"Chip {chip.name} ({chip.chip_label}): yield {chip.chip_yield:.0%}, unit cost "
            f"{format_money(chip.unit_cost_cents)} vs market "
            f"{format_money(chip.market_price_cents)}; internal {chip.internal_units:,.0f}, "
            f"market {chip.market_units:,.0f}"
        )
    if out.cm.started:
        typer.echo(
            f"Contract manufacturing: {out.cm.units_sold:,.0f} units a month sold, "
            f"{format_money(out.cm.revenue_cents)} a month"
        )


@app.command("cm-contract")
def cm_contract(
    save: SaveOpt,
    product: Annotated[int, typer.Option(help="Device or server product id")],
    units: Annotated[int, typer.Option(help="Units a month")],
    months: Annotated[int, typer.Option(help="12 to 24")],
    manufacturer: Annotated[str, typer.Option(help="foxconn or pegatron")] = "foxconn",
    city: Annotated[str, typer.Option(help="City key; Shenzhen is cheapest")] = "shenzhen",
) -> None:
    """Sign a contract-manufacturing contract; take-or-pay 50% a month; energy 6 (26.2)."""
    from tst.sim.actions.hardware import SignManufacturingContract

    path, data, state = _game(save)
    action = SignManufacturingContract(_founder(state), product, manufacturer, city, units, months)
    result = _run(path, data, action)
    signed = max(result.new_state.production_contracts, key=lambda c: c.id)
    typer.echo(
        f"Contract {signed.id}: {units:,} units a month at "
        f"{format_money(round(signed.price_cents))} until {format_turn(signed.end_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("wafer-contract")
def wafer_contract(
    save: SaveOpt,
    product: Annotated[int, typer.Option(help="Chip product id")],
    wafers: Annotated[int, typer.Option(help="Wafer starts a month")],
    months: Annotated[int, typer.Option(help="12 to 36")],
    foundry: Annotated[str, typer.Option(help="tsmc or samsung")] = "tsmc",
) -> None:
    """Sign a foundry (wafer) contract at this month's wafer price; take-or-pay; energy 6 (26.3)."""
    from tst.sim.actions.hardware import SignWaferContract

    path, data, state = _game(save)
    result = _run(path, data, SignWaferContract(_founder(state), product, foundry, wafers, months))
    signed = max(result.new_state.production_contracts, key=lambda c: c.id)
    typer.echo(
        f"Wafer contract {signed.id}: {wafers:,} wafers a month at "
        f"{format_money(round(signed.price_cents))} until {format_turn(signed.end_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("build-plant")
def build_plant(
    save: SaveOpt,
    city: Annotated[str, typer.Option(help="City key, e.g. shenzhen")],
    units: Annotated[int, typer.Option(help="5000, 20000, 50000 or 100000 units a month")],
) -> None:
    """Build an assembly plant: capex over 12 months; energy 12 (26.2)."""
    from tst.sim.actions.facilities import BuildFacility

    path, data, state = _game(save)
    region = data.game_data.city(city).region if data.game_data.has_city(city) else ""
    kind = data.balance.hardware.plant_kind
    result = _run(path, data, BuildFacility(_founder(state), kind, region, units, None, city))
    plant = max(result.new_state.company_facilities(state.player.id), key=lambda f: f.id)
    typer.echo(
        f"Ordered assembly plant {plant.id}: {units:,} units a month for "
        f"{format_money(plant.capex_cents)}, live {format_turn(plant.ready_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("sell-plant-capacity")
def sell_plant_capacity(save: SaveOpt) -> None:
    """Start selling spare plant capacity as contract manufacturing (26.2)."""
    from tst.sim.actions.hardware import SellPlantCapacity

    path, data, state = _game(save)
    result = _run(path, data, SellPlantCapacity(_founder(state)))
    typer.echo("Selling spare plant capacity as contract manufacturing")
    typer.echo(f"  {_energy(result.new_state, data)}")


# --- Rivals (M5, formulas.md 15) --------------------------------------------------------------


def _rival_view(save: str) -> tuple[Path, LoadedData, GameState, dict[tuple[int, str, str], int]]:
    path, data, state = _game(save)
    with repository.open_session(path) as session:
        balances = repository.ledger_balances(session, state.turn)
    return path, data, state, balances


@app.command()
def rivals(
    save: SaveOpt,
    view: Annotated[str, typer.Option(help="all|markets|startups")] = "all",
) -> None:
    """List rival companies: style, where they meet you, staff, money and last move."""
    from tst.api import rival_views

    _, data, state, balances = _rival_view(save)
    out = rival_views.rivals_out(
        state, balances, data, visible_moves(state, state.rival_moves), view
    )
    typer.echo(
        f"{out.established} established, {out.startups_alive} startups alive, "
        f"{out.startups_failed} failed"
    )
    for r in out.rivals:
        tag = " (startup)" if r.is_startup else ""
        money = r.money_label or "-"
        where = ", ".join(r.competes_in) or "-"
        typer.echo(
            f"{r.company_id:>3}  {r.name + tag:<28} {r.personality_label:<14} "
            f"staff ~{r.staff_estimate:<6} {money:<13} {r.stance:<13} "
            f"in: {where}; last: {r.last_move or '-'}"
        )


@app.command()
def rival(
    save: SaveOpt, rival_id: Annotated[int, typer.Option("--id", help="Rival company id")]
) -> None:
    """One rival: products, key people (your ranges) and recent moves."""
    from tst.api import rival_views

    _, data, state, balances = _rival_view(save)
    company = next((c for c in state.companies if c.id == rival_id and not c.is_player), None)
    if company is None:
        raise _fail(f"no rival {rival_id}")
    p = rival_views.rival_profile(
        state, company, balances, data, visible_moves(state, state.rival_moves)
    )
    typer.echo(f"{p.name} ({p.personality_label}): {p.style_text}")
    typer.echo(
        f"Staff ~{p.staff_estimate}, money {p.money_label or '-'}, {p.stance}: {p.stance_reason}"
    )
    for s in p.segments:
        running = f", {s.running} until {s.running_until_label}" if s.running else ""
        typer.echo(
            f"  {s.product_name} / {s.segment_label}: quality {s.quality:.0f}, features "
            f"{s.feature_score:.0f}, brand {s.brand:.0f}, price "
            f"{format_money(s.price_cents or 0)}, customers {s.customers:,.0f}{running}"
        )
    typer.echo("Key people:")
    for k in p.key_people:
        skills = ", ".join(f"{a.short_label} {a.range.min}-{a.range.max}" for a in k.top_skills)
        typer.echo(
            f"  {k.person_id:>8}  {k.name:<24} {k.role_label} ({k.level}); {skills}; "
            f"{k.potential_phrase}"
        )
    for m in p.recent_moves[:10]:
        typer.echo(f"  {m.date_label}  [{m.tag}] {m.detail}")


@app.command()
def news(save: SaveOpt) -> None:
    """Market news: rival moves and startup events, newest month first."""
    from tst.api import rival_views

    _, _, state = _game(save)
    months = rival_views.news_months(visible_moves(state, state.rival_moves))
    if not months:
        typer.echo("No market news yet.")
    for month in months:
        typer.echo(month.date_label)
        for m in month.moves:
            typer.echo(f"  [{m.tag}] {m.detail}")


@app.command()
def poach(
    save: SaveOpt,
    rival_id: Annotated[int, typer.Option("--rival", help="Rival company id")],
    role: Annotated[
        str, typer.Option(help="Role key, e.g. software_engineer")
    ] = "software_engineer",
) -> None:
    """Open a "Poach from a rival" search: their key people arrive at the end of this month."""
    path, data, state = _game(save)
    action = OpenSearch(_actor(state), role, "poach", rival_id=rival_id)
    result = _run(path, data, action)
    search = max(result.new_state.searches, key=lambda s: s.id)
    typer.echo(
        f"Opened search {search.id}: poach {role} from "
        f"{result.new_state.company(rival_id).name}; {_energy(result.new_state, data)}"
    )


# --- Events (M6) ------------------------------------------------------------------------------


@app.command()
def events(save: SaveOpt) -> None:
    """This month's events with their choices and what each does (in words), then the last
    few answered ones. Minor and major events take their first choice at Continue; a critical
    one must be answered first."""
    from tst.api import event_views

    _, data, state = _game(save)
    cid = state.player.id
    shown = [e for e in state.open_events(cid) if e.status == "open"]
    if not shown:
        typer.echo("No events to answer this month.")
    for event in shown:
        out = event_views.event_out(state, event, data)
        tag = "CRITICAL" if out.severity == "critical" else out.severity
        story = f" · {out.storyline.title}, step {out.storyline.step}" if out.storyline else ""
        typer.echo(f"Event {out.event_id} [{out.category_label}, {tag}]{story}: {out.title}")
        typer.echo(f"  {out.body}")
        for choice in out.choices:
            words = "; ".join(choice.effects) or "nothing else"
            typer.echo(f"  {choice.key}. {choice.label} — {words}")
        if out.follow_up_note:
            typer.echo(f"  {out.follow_up_note}")
    answered = sorted(
        (e for e in state.events if e.company_id == cid and e.status in ("answered", "auto")),
        key=lambda e: -e.id,
    )[:5]
    for event in answered:
        chosen = event.choice(event.chosen or "")
        how = "you chose" if event.status == "answered" else "at Continue"
        label = chosen.label if chosen else "nothing"
        typer.echo(f"Answered {event.id} ({how}): {event.title} — {label}")


@app.command()
def choose(
    save: SaveOpt,
    event: Annotated[int, typer.Option("--event", help="Event id")],
    choice: Annotated[str, typer.Option("--choice", help="A, B or C")],
) -> None:
    """Answer an event: its effects apply at once (energy 0)."""
    from tst.sim.actions import ChooseEvent

    path, data, state = _game(save)
    result = _run(path, data, ChooseEvent(_actor(state), event, choice.upper()))
    answered = result.new_state.event(event)
    assert answered is not None
    label = answered.choice(choice.upper())
    typer.echo(f"Answered event {event}: {label.label if label else choice}")


@app.command()
def storylines(save: SaveOpt) -> None:
    """Storylines: active ones first, with their latest summary."""
    from sqlalchemy import select

    from tst.db.mappers import storyline_from_row
    from tst.db.models import StorylineRow
    from tst.db.state_io import has_table

    path, _, _ = _game(save)
    with repository.open_session(path) as session:
        rows = (
            session.scalars(select(StorylineRow).order_by(StorylineRow.id.desc())).all()
            if has_table(session, StorylineRow)
            else []
        )
        stories = [storyline_from_row(r) for r in rows]
    if not stories:
        typer.echo("No storylines yet.")
    for story in sorted(stories, key=lambda s: (s.status != "active", -s.id)):
        since = format_turn(story.started_turn)
        typer.echo(f"{story.title} ({story.status}, step {story.step}, from {since})")
        typer.echo(f"  {story.summary}")


# --- Divisions and executives (M8, formulas.md 18) --------------------------------------------


def _scaleup(path: Path, state: GameState, data: LoadedData) -> Any:
    from tst.api import scaleup_views

    with repository.open_session(path) as session:
        lines = repository.division_lines(session, state.player.id)
        months = repository.division_months(session, state.player.id)
        reports = scaleup_views.reports_out(repository.exec_reports(session, state.player.id))
        cash = company_cash(repository.current_balances(session, state.turn), state.player.id)
    profit = scaleup_views.last_month_profit(lines, months, state, data)
    return scaleup_views.scaleup_out(state, data, profit, reports, cash)


@app.command()
def divisions(save: SaveOpt) -> None:
    """Divisions with their president, shared services and last month's P&L; support
    coverage by pool; products built across divisions (18.1-18.4)."""
    path, data, state = _game(save)
    out = _scaleup(path, state, data)
    if not out.in_play:
        typer.echo(f"Divisions, executives and support apply from stage {out.unlock_stage}.")
        return
    if not out.divisions:
        typer.echo("No divisions yet. Create one with the Org screen or the API.")
    for d in out.divisions:
        pres = d.president_name or "no president"
        profit = (
            "n/a" if d.operating_profit_cents is None else format_money(d.operating_profit_cents)
        )
        products = ", ".join(d.product_names) or "no products"
        typer.echo(
            f"{d.unit_id:>3}  {d.name:<20} {d.headcount:>4} staff  {d.services:<8} {pres}; "
            f"operating profit {profit}; {products}"
        )
        typer.echo(f"     {d.effect_note}")
    typer.echo(out.support_rule)
    for p in out.support:
        typer.echo(
            f"  {p.label}: {p.support_staff} support of {p.needed} needed for {p.headcount} "
            f"staff; output {p.output_effect_pct:+.1f}%, morale {p.morale_effect:+.1f}"
        )
    for c in out.cross_division:
        typer.echo(
            f"  {c.product_name} is built in {', '.join(c.division_names)}: output "
            f"{c.output_effect_pct:+.0f}%. {c.fix}."
        )


@app.command()
def execs(save: SaveOpt) -> None:
    """The executive team: holders, fit and estimated effects, and vacancy penalties (18.3)."""
    path, data, state = _game(save)
    out = _scaleup(path, state, data)
    from tst.sim.state import ceo_of

    ceo = ceo_of(state, state.player.id)  # M13 (25.6)
    if ceo is None:
        typer.echo("CEO      you" + ("" if state.player.stage >= 4 else " (until the IPO)"))
    else:
        holder = state.person(ceo.person_id)
        typer.echo(f"CEO      {holder.first_name} {holder.last_name} (you are Chair)")
    for s in out.seats:
        if s.holder_name:
            est = "" if s.estimated_effect_pct is None else f", {s.estimated_effect_pct:+.1f}%"
            typer.echo(f"{s.label:<8} {s.holder_name} ({s.fit}{est} {s.effect_label}, est.)")
        elif s.vacancy_penalty_pct is not None:
            typer.echo(f"{s.label:<8} vacant: {s.vacancy_penalty_pct:+.1f}% {s.effect_label}")
        else:
            typer.echo(f"{s.label:<8} vacant (seats open at stage {out.unlock_stage})")
    typer.echo(out.note)


@app.command()
def appoint(
    save: SaveOpt,
    seat: Annotated[str, typer.Option(help="coo|cfo|cto|cpo|cmo|cro")],
    person: Annotated[int, typer.Option(help="Person id")],
    salary: Annotated[
        str | None,
        typer.Option(help="New annual salary in dollars; default: the exec market rate"),
    ] = None,
) -> None:
    """Appoint an employee (senior or above) to an executive seat: they become exec level at
    a new salary (the exec market rate unless set, never below their pay now) and gain +5
    morale, plus a raise's bonus; energy 5 (18.3)."""
    from tst.sim.actions import AppointExecutive

    path, data, state = _game(save)
    founder = state.founder_of(state.player.id)
    if founder is None:
        raise _fail("the company has no founder")
    pay = cents(salary) if salary is not None else None
    result = _run(path, data, AppointExecutive(founder.id, seat.lower(), person, pay))
    who = result.new_state.person(person)
    employment = result.new_state.employment_of(person)
    paid = format_money(employment.salary_cents) if employment else "?"
    typer.echo(
        f"{who.first_name} {who.last_name} is now {seat.upper()} (exec level, {paid} a year)"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command()
def authority(
    save: SaveOpt,
    seat: Annotated[str, typer.Option(help="cto|cro|cmo|coo|cfo")],
    on: Annotated[bool, typer.Option("--on/--off", help="Give or withdraw authority")] = True,
    guard: Annotated[
        list[str] | None,
        typer.Option(help="A guardrail as key=value, e.g. headcount_cap=20 (repeatable)"),
    ] = None,
) -> None:
    """Give a filled seat authority over its function within guardrails, or withdraw it; the
    executive then acts each month in phase 2 (24.1). Energy 2."""
    from tst.sim.actions.authority import SetAuthority

    path, data, state = _game(save)
    rails: list[tuple[str, int | float | tuple[int, ...] | tuple[str, ...]]] = []
    for g in guard or []:
        key, _, value = g.partition("=")
        if not value:
            raise _fail(f"a guardrail is key=value, not {g!r}")
        if key in ("protected_units", "protected_products"):
            rails.append((key, tuple(int(x) for x in value.split(",") if x)))
        elif key == "categories":  # the CPO's (M13b, 27.1)
            rails.append((key, tuple(x for x in value.split(",") if x)))
        else:
            try:
                number = float(value)
            except ValueError as exc:
                raise _fail(f"{key} takes a number, not {value!r}") from exc
            rails.append((key, int(number) if number.is_integer() else number))
    result = _run(path, data, SetAuthority(_actor(state), seat.lower(), on, tuple(rails)))
    a = result.new_state.authority(result.new_state.player.id, seat.lower())
    shown = ", ".join(f"{k}={v}" for k, v in a.guardrails) if a else ""
    typer.echo(f"{seat.upper()} authority {'on' if on else 'off'}: {shown}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command()
def reports(save: SaveOpt) -> None:
    """Each seat's latest quarterly report, then this quarter's decisions and the proposals
    (24.3, 24.4)."""
    path, data, state = _game(save)
    out = _scaleup(path, state, data)
    if not out.reports:
        typer.echo("No reports yet: filled seats report at the end of each quarter.")
    for r in out.reports:
        typer.echo(f"{r.seat.upper()} {r.name}, {r.date_label}:")
        typer.echo(f"  {r.text}")
    for d in out.decisions:
        slip = " (a misstep)" if d.mistake else ""
        typer.echo(f"{d.date_label}  {d.name} ({d.seat.upper()}) {d.text}{slip}")
    for p in out.proposals:
        typer.echo(f"Proposal {p.proposal_id} [{p.status}] {p.name}: {p.text}")


@app.command()
def pitches(save: SaveOpt) -> None:
    """Executives' pitches, pending first, with their cases, and each one's record; the
    Holiday spend limit (27.1, M13b)."""
    path, data, state = _game(save)
    out = _scaleup(path, state, data)
    if not out.pitches:
        typer.echo("No pitches yet: executives with authority pitch at most once a quarter.")
    for p in out.pitches:
        outcome = f", {p.outcome.replace('_', ' ')}" if p.outcome else ""
        typer.echo(
            f"Pitch {p.pitch_id} [{p.status}{outcome}] {p.name} ({p.seat.upper()}), {p.date_label}:"
        )
        typer.echo(f"  {p.title}: {p.why}.")
        typer.echo(
            f"  Cost {format_money(p.cost_cents)} over 12 months; in 24 months {p.case_label}. "
            f"Risk: {p.risk}."
        )
    for seat in out.seats:
        if seat.record and seat.record.pitches:
            r = seat.record
            typer.echo(
                f"{seat.label} {seat.holder_name}: {r.pitches} pitched, {r.approved} approved, "
                f"{r.hits} hit, {r.misses} missed, {r.too_early} too early"
            )
    if out.pitch_policy is not None:
        pol = out.pitch_policy
        which = "default, 5% of cash" if pol.auto_approve_cents is None else "set"
        typer.echo(
            f"Holiday auto-approve limit {format_money(pol.limit_cents)} ({which})"
            + ("; Holiday stops for bigger pitches" if pol.stop_for_big else "")
        )


def _answer_pitch(save: str, pitch: int, answer: str) -> None:
    from tst.sim.actions.authority import AnswerPitch

    path, data, state = _game(save)
    result = _run(path, data, AnswerPitch(_actor(state), pitch, answer))  # type: ignore[arg-type]
    done = result.new_state.pitch(pitch)
    status = done.status.replace("_", " ") if done else answer
    typer.echo(f"Pitch {pitch} {status}: {done.title if done else ''}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("approve-pitch")
def approve_pitch(save: SaveOpt, pitch: Annotated[int, typer.Argument()]) -> None:
    """Approve a pitch: the move runs at once, as the executive (27.1)."""
    _answer_pitch(save, pitch, "approve")


@app.command("decline-pitch")
def decline_pitch(save: SaveOpt, pitch: Annotated[int, typer.Argument()]) -> None:
    """Decline a pitch: the executive's morale dips (27.1)."""
    _answer_pitch(save, pitch, "decline")


@app.command("pitch-limit")
def pitch_limit(
    save: SaveOpt,
    cents: Annotated[
        int | None,
        typer.Option(help="Holiday auto-approve limit; omit for 5% of cash, 0 to always ask"),
    ] = None,
    stop: Annotated[bool, typer.Option(help="Holiday stops for pitches above the limit")] = False,
) -> None:
    """Set the Holiday spend limit for pitches (27.1)."""
    from tst.sim.actions.authority import SetPitchPolicy

    path, data, state = _game(save)
    _run(path, data, SetPitchPolicy(_actor(state), cents, stop))
    typer.echo("Pitch limit " + ("5% of cash" if cents is None else format_money(cents)))


# --- Debt and macro (M10, formulas.md 20) ------------------------------------------------------


def _macro_rows(path: Path, turn: int) -> dict[int, Any]:
    from sqlalchemy import select

    from tst.db.models import MacroMonthRow
    from tst.db.state_io import macro_from_row

    with repository.open_session(path) as session:
        return {
            r.turn: macro_from_row(r)
            for r in session.scalars(select(MacroMonthRow).where(MacroMonthRow.turn <= turn))
        }


@app.command("macro")
def macro_command(save: SaveOpt) -> None:
    """The base rate, venture climate, consumer confidence and AI compute cost (20.1)."""
    path, data, state = _game(save)
    out = capital_views.macro_out(state, _macro_rows(path, state.turn), data)
    typer.echo(f"Macro, {out.current.label}{' (downturn under way)' if out.downturn else ''}")
    for i in out.indicators:
        typer.echo(f"  {i.label:<20} {i.display:<16} {i.context}")
    if out.after_history:
        typer.echo(f"  History ended {out.history_ends_label}; the economy now moves in cycles.")


@app.command()
def loan(
    save: SaveOpt,
    type: Annotated[
        str, typer.Option("--type", help="venture_debt|bank_loan|unit_loan")
    ] = "venture_debt",
    amount: Annotated[str | None, typer.Option(help="Dollars; omit to see the terms")] = None,
) -> None:
    """Show loans and what lenders offer, or sign one: `--type venture_debt --amount 2000000`
    (20.3; energy 10)."""
    path, data, state = _game(save)
    if amount is not None:
        result = _run(path, data, TakeLoan(_actor(state), type, _dollars(amount)))
        typer.echo(
            f"Signed for {format_money(_dollars(amount))}; {_energy(result.new_state, data)}"
        )
        with repository.open_session(path) as session:
            state = repository.load_state(session)
    with repository.open_session(path) as session:
        balances = repository.ledger_balances(session)
    out = capital_views.loans_out(state, balances, data)
    for x in out.loans:
        typer.echo(
            f"  loan {x.id}: {x.instrument_label} from {x.lender}, "
            f"{format_money(x.principal_cents)}"
            f" signed {x.signed_label} at {x.rate_bp / 100:.2f}%: {x.status_label}, balance "
            f"{format_money(x.balance_cents)}"
        )
        if x.next_payment is not None:
            p = x.next_payment
            typer.echo(
                f"    this month: interest {format_money(p.interest_cents)}, principal "
                f"{format_money(p.principal_cents)}"
            )
        for c in x.covenants:
            state_word = "holds" if c.holds else "BROKEN"
            typer.echo(
                f"    covenant: {c.description}: {state_word}, headroom "
                f"{format_money(c.headroom_cents)}"
            )
    for o in out.offers:
        if o.eligible:
            typer.echo(
                f"  {o.instrument_label}: {o.lender} up to {format_money(o.max_cents)} at "
                f"{o.rate_bp / 100:.2f}% over {o.term_months} months"
            )
        else:
            typer.echo(f"  {o.instrument_label}: not offered ({o.problem})")


@app.command()
def repay(
    save: SaveOpt,
    loan_id: Annotated[int, typer.Option("--loan", help="Loan id")],
    amount: Annotated[str | None, typer.Option(help="Dollars; omit to repay it all")] = None,
) -> None:
    """Repay a loan early, in part or in full, with no fee (20.3; energy 5)."""
    path, data, state = _game(save)
    cents = _dollars(amount) if amount is not None else None
    result = _run(path, data, RepayLoan(_actor(state), loan_id, cents))
    after = result.new_state.loan(loan_id)
    left = format_money(after.balance_cents) if after is not None else "?"
    typer.echo(f"Repaid; balance {left}; {_energy(result.new_state, data)}")


# --- Cities, offices and regions (M9, formulas.md 19) ----------------------------------------


def _founder(state: GameState) -> int:
    founder = state.founder_of(state.player.id)
    if founder is None:
        raise _fail("the company has no founder")
    return founder.id


@app.command()
def cities(save: SaveOpt) -> None:
    """Every city: region, salary and rent indexes, talent bonuses, your people there."""
    from tst.api.geo_views import geo_out

    _, data, state = _game(save)
    out = geo_out(state, data)
    for c in out.cities:
        talent = ", ".join(f"{t.label} {t.marks}" for t in c.talent) or "-"
        hq = " (HQ)" if c.is_hq else ""
        typer.echo(
            f"{c.key:<14} {c.label + hq:<20} {c.region_label:<26} salary x{c.salary_index:.2f} "
            f"rent x{c.rent_index:.2f}  {c.people:>3} people  talent: {talent}"
        )


@app.command()
def offices(save: SaveOpt) -> None:
    """Your flexible HQ space and leased offices: seats, people, rent, cost per head, units."""
    from tst.api.geo_views import geo_out

    _, data, state = _game(save)
    out = geo_out(state, data)
    for o in out.offices:
        ident = "flex" if o.office_id is None else f"{o.office_id:>4}"
        seats = "-" if o.seats is None else str(o.seats)
        per = "n/a" if o.cost_per_head_cents is None else format_money(o.cost_per_head_cents)
        units = ", ".join(u.name for u in o.units) or "no units"
        crowded = f"  CROWDED ({o.crowded_morale:+.0f} morale)" if o.crowded else ""
        typer.echo(
            f"{ident} {o.city_label:<28} {o.people:>4}/{seats:<4} people  rent "
            f"{format_money(o.monthly_rent_cents)} a month, {per} a head; {units}{crowded}"
        )


@app.command()
def lease(
    save: SaveOpt,
    city: Annotated[str, typer.Option(help="City key (tst cities)")],
    seats: Annotated[int, typer.Option(help="25, 50, 100 or 250")],
) -> None:
    """Lease an office: rent every month, the fit-out now; energy 10 (19.2)."""
    from tst.sim.actions.geo import LeaseOffice

    path, data, state = _game(save)
    result = _run(path, data, LeaseOffice(_founder(state), city, seats))
    office = max(result.new_state.company_offices(state.player.id), key=lambda o: o.id)
    rent = office_rent(office, data)
    typer.echo(
        f"Leased office {office.id}: {seats} seats in {data.game_data.city(city).label}, "
        f"{format_money(rent)} a month"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


def office_rent(office: object, data: LoadedData) -> int:
    from tst.sim.actions.geo import office_rent_cents
    from tst.sim.geo.models import Office

    assert isinstance(office, Office)
    return office_rent_cents(office, data.balance, data.game_data)


@app.command("close-office")
def close_office(
    save: SaveOpt, office: Annotated[int, typer.Option(help="Office id (tst offices)")]
) -> None:
    """Close a lease early: 3 months' rent as a penalty; energy 10 (19.2)."""
    from tst.sim.actions.geo import CloseOffice

    path, data, state = _game(save)
    result = _run(path, data, CloseOffice(_founder(state), office))
    typer.echo(f"Closed office {office}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("unit-office")
def unit_office(
    save: SaveOpt,
    unit: Annotated[int, typer.Option(help="Unit id")],
    office: Annotated[int | None, typer.Option(help="Office id; omit for the parent's")] = None,
) -> None:
    """Move a unit (and its people) to an office; energy 2 (19.2)."""
    from tst.sim.actions.geo import SetUnitOffice

    path, data, state = _game(save)
    result = _run(path, data, SetUnitOffice(_founder(state), unit, office))
    typer.echo(f"Unit {unit} now works {'in office ' + str(office) if office else 'at the HQ'}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("launch-region")
def launch_region(
    save: SaveOpt,
    product: Annotated[int, typer.Option(help="Product id")],
    region: Annotated[str, typer.Option(help="Region key, e.g. europe")],
) -> None:
    """Launch a live product in another region: localization cost now, live in 3 months
    (19.5); energy 4."""
    from tst.sim.actions.geo import LaunchInRegion

    path, data, state = _game(save)
    result = _run(path, data, LaunchInRegion(_founder(state), product, region))
    launch = result.new_state.product_region(product, region)
    assert launch is not None
    typer.echo(
        f"Localizing for {data.game_data.region(region).label}; live in "
        f"{format_turn(launch.live_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command()
def regions(save: SaveOpt, product: Annotated[int, typer.Option(help="Product id")]) -> None:
    """Where a product sells: status, customers and MRR by region, and reach."""
    from tst.api.geo_views import product_regions_out

    _, data, state = _game(save)
    out = product_regions_out(state, product, data)
    for r in out.regions:
        typer.echo(
            f"{r.label:<26} {r.status_label:<28} {r.customers:>10,.0f} customers  "
            f"{format_money(r.mrr_cents)} MRR  {r.rivals} rivals; {r.reach_note}"
        )
    spread = ", ".join(f"{t.label} {t.builders}" for t in out.team) or "no builders"
    typer.echo(f"Builders: {spread}; time-zone factor x{out.time_zone_factor:.2f}")


# --- Research (M11, formulas.md 21) ----------------------------------------------------------


@app.command()
def research(save: SaveOpt) -> None:
    """Domain levels (baseline + lead), projects, licences, rivals' leads as ranges and the
    era timeline (21.7)."""
    from tst.api.research_views import research_out

    _, data, state = _game(save)
    out = research_out(state, data, state.player.id)
    typer.echo("Domain             Baseline   Lead  Level  Next era (threshold)")
    for d in out.domains:
        era = f"{d.next_era} ({d.next_threshold:.1f})" if d.next_era else "-"
        typer.echo(f"{d.label:<18} {d.baseline:8.1f} {d.lead:6.1f} {d.level:6.1f}  {era}")
    typer.echo(f"Leads decay {out.decay_pct:.1f}% a month.")
    for p in out.projects:
        era = (
            f"; {p.next_era} in ~{p.months_to_era} months"
            if p.next_era and p.months_to_era is not None
            else ""
        )
        typer.echo(
            f"Project {p.project_id}: {p.unit_name} on {p.domain_label}, {p.researchers} "
            f"researchers, {p.funded_pct:.0f}% funded of {format_money(p.needed_cents)}, "
            f"+{p.gain_per_month:.2f} lead a month{era}"
        )
    if out.units:
        free = ", ".join(f"{u.name} (unit {u.unit_id}, {u.researchers})" for u in out.units)
        typer.echo(f"Units free for a project: {free}")
    for x in out.licenses:
        typer.echo(
            f"Licence {x.direction} {x.company}: {x.points:.1f} {x.domain_label} points, "
            f"signed {x.signed}"
        )
    for e in out.eras:
        when = f"arrived {e.arrived}" if e.arrived else f"threshold {e.threshold:.1f}"
        who = f" ({e.caused_by}, {e.months_early} months early)" if e.caused_by else ""
        typer.echo(f"Era {e.label:<22} {e.status:<8} {when}{who}")


@app.command()
def project(
    save: SaveOpt,
    unit: Annotated[int, typer.Option(help="Org unit id (not on a product)")],
    domain: Annotated[str, typer.Option(help="Domain key, e.g. ai")],
    budget: Annotated[
        str | None, typer.Option(help="Monthly budget in dollars; default full")
    ] = None,
) -> None:
    """Start a research project: a unit researches a domain (21.3); energy 6."""
    from tst.sim.actions.research import StartProject

    path, data, state = _game(save)
    amount = cents(budget) if budget is not None else None
    result = _run(path, data, StartProject(_founder(state), unit, domain, amount))
    p = result.new_state.unit_project(unit)
    assert p is not None
    typer.echo(f"Project {p.id} started: unit {unit} researches {domain}")
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command()
def license(
    save: SaveOpt,
    domain: Annotated[str, typer.Option(help="Domain key, e.g. ai")],
    points: Annotated[float, typer.Option(help="Lead points")],
    from_: Annotated[
        int | None, typer.Option("--from", help="Rival company id to license in from")
    ] = None,
    to: Annotated[int | None, typer.Option(help="Rival company id to license out to")] = None,
) -> None:
    """License research in from a rival (--from) or out to one (--to) (21.5); energy 8."""
    from tst.sim.actions.research import LicenseIn, LicenseOut

    if (from_ is None) == (to is None):
        raise typer.BadParameter("give exactly one of --from and --to")
    path, data, state = _game(save)
    action = (
        LicenseIn(_founder(state), from_, domain, points)
        if from_ is not None
        else LicenseOut(_founder(state), to or 0, domain, points)
    )
    result = _run(path, data, action)
    level = result.new_state.research_lead(result.new_state.player.id, domain)
    typer.echo(f"Licensed {points:g} {domain} points; your lead is now {level:.1f}")
    typer.echo(f"  {_energy(result.new_state, data)}")


# --- M13: IPO, public company, Chair and CEO (formulas.md 25) --------------------------------


@app.command("ipo")
def ipo_cmd(
    save: SaveOpt,
    bank: Annotated[
        str | None, typer.Option(help="Hire this bank (goldman_sachs, morgan_stanley, jp_morgan)")
    ] = None,
) -> None:
    """The IPO: eligibility and the chain's status; --bank hires the banks (energy 10, 25.2)."""
    from tst.api.public_views import ipo_out
    from tst.sim.actions.public import HireBanks
    from tst.sim.markets_public.ipo import eligibility_problem

    path, data, state = _game(save)
    if bank is not None:
        state = _run(path, data, HireBanks(_founder(state), bank)).new_state
        typer.echo(f"Hired {data.game_data.bank(bank).name}; {_energy(state, data)}")
    out = ipo_out(state, state.player.id, data)
    if out is None:
        problem = eligibility_problem(state, state.player.id, data.balance, data.game_data)
        typer.echo("Eligible for an IPO." if problem is None else f"Not eligible: {problem}.")
        for b in data.game_data.banks:
            typer.echo(f"  {b.key:<16}{b.name:<16}fee {b.fee:.1%}")
        return
    typer.echo(f"IPO with {out.bank} (fee {out.fee_pct:.1f}%), hired {out.hired}: {out.status}")
    for s in out.steps:
        typer.echo(f"  [{s.state:<4}] {s.label}: {s.detail}")
    if out.demand:
        typer.echo(f"  The book is {out.demand}.")
    if out.price_cents:
        typer.echo(
            f"  Price {format_money(out.price_cents)} a share; {out.new_shares:,} new shares; "
            f"implied market cap {format_money(out.implied_cap_cents)}"
        )
    if out.listed:
        typer.echo(f"  Listed {out.listed}; first day {out.first_day_pct or 0:+.1f}%")


@app.command()
def guidance(
    save: SaveOpt,
    revenue: Annotated[
        str | None, typer.Option(help="The quarter's revenue in dollars; omit to see consensus")
    ] = None,
    margin: Annotated[float, typer.Option(help="Operating margin in percent")] = 0.0,
) -> None:
    """Quarterly guidance (energy 4, 25.4): set it in a quarter's first month."""
    from tst.sim.actions.public import SetGuidance
    from tst.sim.markets_public.public import consensus, guidance_problem

    path, data, state = _game(save)
    rev, margin_bp = consensus(state, state.player.id)
    if revenue is None:
        problem = guidance_problem(state, state.player.id, rev, data.balance)
        typer.echo(
            f"Consensus: revenue {format_money(rev)}, operating margin {margin_bp / 100:.1f}%"
            + (f" ({problem})" if problem else "")
        )
        return
    try:
        amount = cents(revenue)
    except SimError as exc:
        raise _fail(exc.message) from exc
    result = _run(path, data, SetGuidance(_founder(state), amount, round(margin * 100)))
    typer.echo(
        f"Guided {format_money(amount)} at {margin:.1f}% (consensus {format_money(rev)}); "
        f"{_energy(result.new_state, data)}"
    )


@app.command()
def buyback(
    save: SaveOpt,
    amount: Annotated[str, typer.Option(help="Dollars to spend, e.g. 5000000")],
) -> None:
    """Buy back shares at the price + 2% (energy 6, 25.5)."""
    from tst.sim.actions.public import Buyback

    path, data, state = _game(save)
    try:
        amount_cents = cents(amount)
    except SimError as exc:
        raise _fail(exc.message) from exc
    before = state.player.id
    result = _run(path, data, Buyback(_founder(state), amount_cents))
    from tst.sim.finance.captable import fd_shares

    bought = fd_shares(state, before) - fd_shares(result.new_state, before)
    typer.echo(f"Bought back {bought:,} shares; {_energy(result.new_state, data)}")


@app.command("appoint-ceo")
def appoint_ceo(
    save: SaveOpt,
    person: Annotated[int | None, typer.Option(help="Person id; omit to list candidates")] = None,
) -> None:
    """Appoint a CEO and step up to Chair (stage 4, energy 10, 25.6)."""
    from tst.api.public_views import ceo_out
    from tst.sim.actions.public import AppointCeo

    path, data, state = _game(save)
    if person is None:
        out = ceo_out(state, state.player.id, data)
        if out.name:
            typer.echo(f"CEO: {out.name} since {out.since}")
            for d in out.decisions[:10]:
                flag = " (overridden)" if d.overridden else " (a misstep)" if d.mistake else ""
                typer.echo(f"  {d.label} [{d.id}] {d.scope}: {d.text}{flag}")
            return
        if out.problem:
            typer.echo(out.problem)
        for c in out.candidates:
            typer.echo(f"  {c.person_id:>5}  {c.name:<24}{c.role} ({c.level})")
        return
    result = _run(path, data, AppointCeo(_founder(state), person))
    name = result.new_state.person(person)
    typer.echo(
        f"{name.first_name} {name.last_name} is CEO; you are Chair. "
        f"{_energy(result.new_state, data)}"
    )


# --- M14: mergers and acquisitions (formulas.md 28) -------------------------------------------

from tst.api.schemas.mna import MnaOut  # noqa: E402


def _mna(path: Path, state: GameState, data: LoadedData) -> MnaOut:
    from tst.api import mna_views

    with repository.open_session(path) as session:
        balances = repository.current_balances(session, state.turn)
    return mna_views.mna_out(state, balances, data)


def _company_named(state: GameState, name: str) -> int:
    for c in state.companies:
        if c.name.lower() == name.lower() or str(c.id) == name:
            return c.id
    raise _fail(f"no company called {name!r}")


@app.command()
def targets(save: SaveOpt) -> None:
    """Companies you could buy, by name: market cap or value range, diligence and deals (28)."""
    path, data, state = _game(save)
    out = _mna(path, state, data)
    for t in out.targets:
        if t.listed and t.market_cap_cents is not None:
            value = f"market cap {format_money(t.market_cap_cents)}"
        else:
            value = (
                f"value {format_money(t.value_low_cents or 0)}-"
                f"{format_money(t.value_high_cents or 0)}"
            )
        extra = f"; findings: {', '.join(t.findings) or 'none'}" if t.diligence == "done" else ""
        typer.echo(
            f"{t.company_id:>4} {t.name} ({t.kind}): {value}; "
            f"diligence {t.diligence.replace('_', ' ')}{extra}"
        )
    for d in out.deals:
        typer.echo(
            f"Deal {d.deal_id} {d.target_name}: {format_money(d.price_cents)} [{d.status}], "
            f"{d.mode or 'mode not set'}"
        )
    for a in out.acquisitions:
        typer.echo(
            f"Bought {a.name} ({a.mode}): kept {a.pool_kept}, let go {a.let_go}, "
            f"{a.departed} of {a.key_people} key people left"
        )


@app.command()
def diligence(
    save: SaveOpt, company: Annotated[str, typer.Option(help="Company name or id")]
) -> None:
    """Start two months of due diligence on a company (28.2)."""
    from tst.sim.mna.deals import StartDiligence

    path, data, state = _game(save)
    _run(path, data, StartDiligence(_actor(state), _company_named(state, company)))
    typer.echo("Diligence started: the findings arrive in two months.")


def _company_bid(
    save: str, company: str, price: int, cash_share: float, hostile: bool, brand: bool
) -> None:
    """Bid for a company (28.3). The answer names no hidden number."""
    from tst.sim.mna.deals import BidForCompany

    path, data, state = _game(save)
    action = BidForCompany(
        _actor(state),
        _company_named(state, company),
        price,
        cash_share,
        hostile,
        "brand" if brand else "integrate",
    )
    result = _run(path, data, action)
    for item in result.log_items:
        params = dict(item.params)
        if item.template == "deal_update":
            typer.echo(f"{params.get('title')}. {params.get('detail')}")


@app.command()
def directive(
    save: SaveOpt,
    company: Annotated[str, typer.Option(help="A kept brand's name or id")],
    mode: Annotated[str, typer.Option(help="grow, harvest or defend")],
) -> None:
    """Set a kept brand's directive (28.5)."""
    from tst.sim.mna.integration import SetDirective

    if mode not in ("grow", "harvest", "defend"):
        raise _fail("mode must be grow, harvest or defend")
    path, data, state = _game(save)
    _run(path, data, SetDirective(_actor(state), _company_named(state, company), mode))  # type: ignore[arg-type]
    typer.echo(f"Directive set: {mode}.")


# --- M14b: press, promises and feuds (formulas.md 29) ---------------------------------------


@app.command("press")
def press_cmd(save: SaveOpt) -> None:
    """Credibility and its last changes, and recent press moments (29.1, 29.3)."""
    from tst.api.press_views import press_out

    _, data, state = _game(save)
    out = press_out(state, data)
    typer.echo(f"Credibility {out.credibility.value:.0f}/100")
    for c in out.credibility.history:
        typer.echo(f"  {c.label}  {c.change:+.1f}  {c.cause}")
    for m in out.moments:
        tone = f", answered {m.tone}" if m.tone else ""
        typer.echo(f"  {m.shown or '-':<9} {m.label}: {m.status}{tone}")
    if out.form.moment_id is not None:
        typer.echo(
            "  You can make a promise in this month's press moment (tst promises --make ...)."
        )


@app.command()
def promises(
    save: SaveOpt,
    make: Annotated[
        str | None,
        typer.Option(help="ship, beat, research, no_layoffs or no_price_rise: make a promise"),
    ] = None,
    product: Annotated[int | None, typer.Option(help="Your product id")] = None,
    rival_product: Annotated[int | None, typer.Option(help="The rival's product id (beat)")] = None,
    domain: Annotated[str | None, typer.Option(help="Research domain key")] = None,
    level: Annotated[int | None, typer.Option(help="Research lead to reach")] = None,
    months: Annotated[int | None, typer.Option(help="Months to the deadline (3-18)")] = None,
) -> None:
    """Your public promises; --make one in this month's answered press moment (29.2)."""
    from tst.api.press_views import press_out
    from tst.sim.actions.press import MakePromise

    path, data, state = _game(save)
    if make is not None:
        action = MakePromise(_founder(state), make, product, rival_product, domain, level, months)
        state = _run(path, data, action).new_state
        typer.echo(f"Promised; {_energy(state, data)}")
    out = press_out(state, data)
    if not out.promises:
        typer.echo("No promises yet.")
    for p in out.promises:
        typer.echo(f"  [{p.promise_id}] {p.status:<6} {p.words} ({p.progress})")


@app.command()
def feuds(save: SaveOpt) -> None:
    """Feuds with rival CEOs, highest first, with their recent causes (29.4)."""
    from tst.api.press_views import feud_out

    _, data, state = _game(save)
    ids = sorted({f.rival_id for f in state.feuds if f.company_id == state.player.id})
    rows = sorted((feud_out(state, rid, data) for rid in ids), key=lambda f: -f.score)
    if not rows:
        typer.echo("No feuds.")
    for f in rows:
        flag = " RIVALRY" if f.rivalry else ""
        typer.echo(f"{f.rival:<24} {f.ceo or '-':<24} {f.score:5.1f}{flag}")
        for c in f.causes:
            typer.echo(f"    {c.label}  +{c.change:.0f}  {c.cause}")


# --- M24: the founder's life (formulas.md 32) -----------------------------------------------


@app.command("founder")
def founder_cmd(
    save: SaveOpt,
    sell: Annotated[
        int | None, typer.Option(help="Sell this many of your own shares once listed (32.2)")
    ] = None,
) -> None:
    """Stress, persona and your personal account (32.1-32.4); --sell shares once listed."""
    from tst.api.founder_views import founder_out
    from tst.sim.actions.founder import SellFounderShares

    path, data, state = _game(save)
    if sell is not None:
        state = _run(path, data, SellFounderShares(_founder(state), sell)).new_state
        typer.echo(f"Sold {sell:,} shares; {_energy(state, data)}")
    out = founder_out(state, data)
    s = out.stress
    flag = " BURNT OUT" if s.burnout else ""
    typer.echo(f"{out.founder_name}: stress {s.stress:.0f} / 100{flag} ({s.burnouts} burnouts)")
    for c in s.causes[-6:]:
        typer.echo(f"  {c.date_label:<10} {c.change:+5.1f}  {c.cause}")
    typer.echo("Persona: " + ", ".join(f"{t.label} {t.value:.0f}" for t in out.persona.traits))
    p = out.personal
    typer.echo(
        f"Personal cash {format_money(p.cash_cents)}; endowment {format_money(p.endowment_cents)}"
    )
    for source, amount in p.income.items():
        if amount:
            typer.echo(f"  income from {source}: {format_money(amount)}")
    if p.stake_value_cents is not None:
        typer.echo(f"Stake: {p.stake_shares:,} shares worth {format_money(p.stake_value_cents)}")
    lg = out.legacy
    typer.echo(
        f"Legacy {lg.total} (best score {lg.best_score}, giving {lg.giving:.0f}, "
        f"persona {lg.persona:+.0f})"
    )


@app.command("foundation")
def foundation_cmd(
    save: SaveOpt,
    create: Annotated[bool, typer.Option("--create", help="Create your foundation")] = False,
    cause: Annotated[
        str | None, typer.Option(help="education, climate, health or local (with --create)")
    ] = None,
    name: Annotated[str, typer.Option(help="The foundation's name")] = "",
    city: Annotated[str | None, typer.Option(help="local: a cities.yaml key")] = None,
) -> None:
    """Your foundation (32.3); --create one with a --cause once you hold $1M personally."""
    from tst.api.founder_views import founder_out
    from tst.sim.actions.founder import CreateFoundation

    path, data, state = _game(save)
    if create:
        if cause is None:
            raise typer.BadParameter("--create needs a --cause")
        state = _run(path, data, CreateFoundation(_founder(state), cause, name, city)).new_state
        typer.echo(f"Foundation created; {_energy(state, data)}")
    f = founder_out(state, data).foundation
    if f is None:
        typer.echo("No foundation yet.")
        return
    typer.echo(f"{f.name} ({f.cause_label}), founded {f.created_label}")
    typer.echo(
        f"  endowment {format_money(f.endowment_cents)}; lifetime grants "
        f"{format_money(f.grants_cents)}"
    )
    if f.effect:
        typer.echo(f"  running: {f.effect} until {f.effect_until_label}")


@app.command("give")
def give_cmd(
    save: SaveOpt,
    amount: Annotated[
        int, typer.Option("--cents", help="Personal cash to give to your foundation, cents")
    ],
) -> None:
    """Give personal cash to your foundation's endowment (32.3)."""
    from tst.sim.actions.founder import GiveToFoundation

    path, data, state = _game(save)
    _run(path, data, GiveToFoundation(_founder(state), amount))
    typer.echo(f"Gave {format_money(amount)} to your foundation")


@app.command("lobby")
def lobby_cmd(
    save: SaveOpt,
    region: Annotated[str | None, typer.Option(help="regions.yaml key")] = None,
    monthly: Annotated[
        int | None, typer.Option(help="Monthly lobbying in dollars; 0 stops it")
    ] = None,
) -> None:
    """Government affairs (32.5): influence and exposure by region; set --region --monthly."""
    from tst.api.founder_views import government_out
    from tst.sim.actions.founder import SetLobbying

    path, data, state = _game(save)
    if region is not None or monthly is not None:
        if region is None or monthly is None:
            raise typer.BadParameter("give both --region and --monthly")
        state = _run(path, data, SetLobbying(_founder(state), region, monthly)).new_state
        typer.echo(f"Lobbying set; {_energy(state, data)}")
    gov = government_out(state, data)
    if not gov.regions:
        typer.echo("No lobbying.")
    for r in gov.regions:
        typer.echo(
            f"{r.region_label:<26} influence {r.influence:5.1f}  "
            f"{format_money(r.monthly_cents)}/month  exposure {r.exposure}  "
            f"scandals {r.scandals}"
        )


# --- The founder's own investments (M26, formulas.md 37) --------------------------------------


def _investments(path: Path, data: LoadedData) -> Any:
    from tst.api.investing_views import investments_out

    with repository.open_session(path) as session:
        state = repository.load_state(session)
        balances = repository.ledger_balances(session)
    return investments_out(state, balances, data)


@app.command("angel")
def angel_cmd(
    save: SaveOpt,
    startup: Annotated[int | None, typer.Option(help="The startup's company id")] = None,
    amount: Annotated[
        int | None, typer.Option("--cents", help="Personal cash into its open round, cents")
    ] = None,
) -> None:
    """Angel investing (37.2): open rounds and your stakes; join one with --startup --cents."""
    from tst.sim.actions.investing import JoinRound

    path, data, state = _game(save)
    if startup is not None or amount is not None:
        if startup is None or amount is None:
            raise typer.BadParameter("give both --startup and --cents")
        state = _run(path, data, JoinRound(_founder(state), startup, amount)).new_state
        typer.echo(f"Invested {format_money(amount)}; {_energy(state, data)}")
    out = _investments(path, data)
    for r in out.open_rounds:
        typer.echo(
            f"open  {r.company_id:>5} {r.company:<20} {r.category_label:<22} "
            f"raised {format_money(r.raised_cents)} at {format_money(r.post_cents)} post"
        )
    for st in out.stakes:
        typer.echo(
            f"stake {st.company_id:>5} {st.company:<20} {st.status:<8} {st.stake_pct:6.2f}%  "
            f"cost {format_money(st.cost_cents)}  value {format_money(st.value_cents)}"
        )
    if not out.open_rounds and not out.stakes:
        typer.echo("No open rounds and no stakes.")


@app.command("back-startup")
def back_startup_cmd(
    save: SaveOpt,
    founder: Annotated[int | None, typer.Option(help="A person id from your network")] = None,
    category: Annotated[str | None, typer.Option(help="categories.yaml key")] = None,
    amount: Annotated[
        int | None, typer.Option("--cents", help="Your cheque, cents (its founding cash)")
    ] = None,
) -> None:
    """Back a new startup (37.2): your network; back one with --founder --category --cents."""
    from tst.sim.actions.investing import BackStartup

    path, data, state = _game(save)
    if founder is not None or category is not None or amount is not None:
        if founder is None or category is None or amount is None:
            raise typer.BadParameter("give --founder, --category and --cents")
        action = BackStartup(_founder(state), founder, category, amount)
        state = _run(path, data, action).new_state
        stake = state.angel_stakes[-1]
        typer.echo(
            f"Backed {state.company(stake.company_id).name} with {format_money(amount)} for "
            f"{stake.stake_ppm / 10_000:.1f}%; {_energy(state, data)}"
        )
        return
    out = _investments(path, data)
    if not out.network:
        typer.echo("Your network is empty: people who left your company and your candidates.")
    for p in out.network:
        known = "known" if p.known else "     "
        typer.echo(f"{p.person_id:>6} {p.name:<24} {p.role_label:<24} {p.source:<9} {known}")


@app.command("shares")
def shares_cmd(
    save: SaveOpt,
    company: Annotated[int | None, typer.Option(help="A listed company's id")] = None,
    buy: Annotated[bool, typer.Option("--buy", help="Buy --count shares")] = False,
    sell: Annotated[bool, typer.Option("--sell", help="Sell --count shares")] = False,
    count: Annotated[int | None, typer.Option(help="Shares")] = None,
) -> None:
    """Public shares (37.3): listed companies and your holdings; trade with --company --buy or
    --sell --count."""
    from tst.sim.actions.investing import TradeShares

    path, data, state = _game(save)
    if company is not None:
        if buy == sell or count is None:
            raise typer.BadParameter("give --buy or --sell, and --count")
        side: Literal["buy", "sell"] = "buy" if buy else "sell"
        state = _run(path, data, TradeShares(_founder(state), company, side, count)).new_state
        trade = state.personal_trades[-1]
        flag = " (in a sensitive window)" if trade.sensitive_target_id is not None else ""
        typer.echo(
            f"{'Bought' if buy else 'Sold'} {count:,} at {format_money(trade.price_cents)}"
            f"{flag}; {_energy(state, data)}"
        )
    out = _investments(path, data)
    for h in out.holdings:
        typer.echo(
            f"held  {h.company_id:>5} {h.company:<22} {h.shares:>14,}  "
            f"value {format_money(h.value_cents)}  cost {format_money(h.cost_cents)}"
        )
    for c in out.listed:
        mark = " (own)" if c.own else ""
        closed = " window closed" if not c.window_open else ""
        typer.echo(
            f"list  {c.company_id:>5} {c.company:<22} {format_money(c.price_cents)}{mark}{closed}"
        )


@app.command("family-office")
def family_office_cmd(
    save: SaveOpt,
    form: Annotated[bool, typer.Option("--form", help="Form the family office")] = False,
    mandate: Annotated[
        str | None, typer.Option(help="conservative, balanced or aggressive")
    ] = None,
    move: Annotated[
        int | None, typer.Option(help="Cents into the office (negative: out of it)")
    ] = None,
) -> None:
    """The family office (37.4): form it with --form --mandate, change --mandate, --move cents."""
    from tst.sim.actions.investing import FormFamilyOffice, MoveFamilyOffice, SetOfficeMandate

    path, data, state = _game(save)
    if form:
        state = _run(path, data, FormFamilyOffice(_founder(state), mandate or "balanced")).new_state
    elif mandate is not None:
        state = _run(path, data, SetOfficeMandate(_founder(state), mandate)).new_state
    if move is not None:
        state = _run(path, data, MoveFamilyOffice(_founder(state), move)).new_state
    out = _investments(path, data)
    office = out.family_office
    if office is None:
        f = out.family_office_form
        typer.echo(
            f"No family office. Needs {format_money(f.min_cents)} of personal wealth; you have "
            f"{format_money(f.wealth_cents)}."
        )
        return
    typer.echo(
        f"Family office ({office.mandate}): {format_money(office.balance_cents)}; manager "
        f"{office.manager_name} (finance {office.manager_skill_low}-{office.manager_skill_high})"
    )
    if office.trailing_year_pct is not None:
        typer.echo(
            f"Last 12 months {office.trailing_year_pct:+.1f}% (index {office.index_year_pct})"
        )


@app.command("net-worth")
def net_worth_cmd(save: SaveOpt) -> None:
    """Your net worth and its parts (37.5)."""
    path, data, _ = _game(save)
    n = _investments(path, data).net_worth
    for label, cents_ in (
        ("Personal cash", n.cash_cents),
        ("Angel stakes", n.angel_cents),
        ("Public shares", n.public_cents),
        ("Family office", n.family_office_cents),
        ("Your company stake", n.own_stake_cents),
        ("Net worth", n.total_cents),
    ):
        typer.echo(f"{label:<20} {format_money(cents_):>18}")


# --- The family (M36, formulas.md 45) -------------------------------------------------------


def _family(path: Path, data: LoadedData) -> FamilyOut:
    from tst.api.family_views import family_out

    with repository.open_session(path) as session:
        state = repository.load_state(session)
        balances = repository.ledger_balances(session)
    return family_out(state, balances, data)


@app.command("family")
def family_cmd(
    save: SaveOpt,
    time: Annotated[int | None, typer.Option(help="Set family time, energy a month (0-20)")] = None,
) -> None:
    """Your family (45): members, closeness, education, readiness, the estate and the dynasty."""
    from tst.sim.actions.family import SetFamilyTime

    path, data, state = _game(save)
    if time is not None:
        state = _run(path, data, SetFamilyTime(_founder(state), time)).new_state
        typer.echo(f"Family time {time}; {_energy(state, data)}")
    f = _family(path, data)
    if not f.exists:
        typer.echo("No family (the game was started with Family set to none).")
        return
    typer.echo(
        f"{f.head_name} (head, {f.head_mode.replace('_', ' ')}); family time {f.time_now}/"
        f"{f.max_time}, energy {f.energy_cost} a month"
    )
    if f.partner is not None:
        married = "married" if f.married else "partner"
        typer.echo(f"  {f.partner.name:<24} {married:<8} age {f.partner.age:>2}  "
                   f"relationship {f.relationship:.0f}")  # fmt: skip
    for c in f.children:
        ready = c.readiness.band.replace("_", " ") if c.readiness else ""
        job = f"{c.role} at {c.company_name}" if c.company_name else "—"
        edu = "/".join(x for x in (c.school, c.university, "mba" if c.mba else None) if x)
        typer.echo(
            f"  {c.person_id:>7} {c.name:<24} age {c.age:>2}  closeness {c.closeness or 0:>3.0f}"
            f"  {edu or '—':<16} {job:<32} {ready}"
        )
    if f.heirs:
        typer.echo("Heirs, readiest first: " + ", ".join(str(h) for h in f.heirs))
    if f.estate is not None:
        e = f.estate
        typer.echo(
            f"Estate {format_money(e.estate_cents)}; tax {format_money(e.tax_cents)} "
            f"({e.rate:.0%} above {format_money(e.exemption_cents)}); shares to sell "
            f"{e.shares_to_sell:,}; family holds {e.family_bp_now / 100:.1f}% "
            f"-> {e.family_bp_after / 100:.1f}% (control {e.control_bp / 100:.0f}%)"
        )
    if f.adviser is not None:
        typer.echo(f"Adviser: {f.adviser.name}, {f.adviser.age}")
        for o in f.adviser.opinions[:5]:
            typer.echo(f"  {o.date_label} {o.stance:<7} {o.title}: {o.text}")
    if f.dynasty is not None:
        typer.echo(f"Dynasty score {f.dynasty.total}")


@app.command("succession")
def succession_cmd(
    save: SaveOpt,
    heir: Annotated[
        int | None, typer.Option(help="Hand over to this child (you play them)")
    ] = None,
    ceo: Annotated[
        bool, typer.Option(help="Appoint a professional CEO and lead the family from the board")
    ] = False,
) -> None:
    """Succession (45.5): --heir <id>, or --ceo for a professional CEO."""
    from tst.sim.actions.family import NameSuccessor

    path, data, state = _game(save)
    if heir is None and not ceo:
        raise typer.BadParameter("give --heir <id> or --ceo")
    state = _run(path, data, NameSuccessor(_founder(state), heir, None, ceo)).new_state
    founder = state.founder_of(state.player.id)
    name = f"{founder.first_name} {founder.last_name}" if founder else "nobody"
    typer.echo(f"The company is led by {name}; you play as {name}.")


# --- The group (M16, formulas.md 31) ----------------------------------------------------------


def _group_table(path: Path, data: LoadedData) -> None:
    from tst.api.group_views import group_out

    with repository.open_session(path) as session:
        state = repository.load_state(session)
        balances = repository.ledger_balances(session)
    g = group_out(state, balances, data)
    if not g.formed:
        typer.echo(
            "No holding company yet: "
            + ("you can form one (tst form-holding)." if g.can_form else "; ".join(g.reasons))
        )
    for e in g.entities:
        stake = "" if e.depth == 0 else f" {e.stake_bp / 100:.1f}% {e.treatment}"
        margin = "—" if e.operating_margin is None else f"{e.operating_margin:.1%}"
        if e.market_cap_cents is not None:
            value = f"cap {format_money(e.market_cap_cents)}"
        elif e.value_low_cents is not None and e.value_high_cents is not None:
            value = f"value {format_money(e.value_low_cents)}-{format_money(e.value_high_cents)}"
        else:
            value = ""
        typer.echo(
            f"{'  ' * e.depth}{e.name} [{e.role}]{stake}: revenue {format_money(e.revenue_cents)}"
            f" (12 months), margin {margin}, cash {format_money(e.cash_cents)} {value}".rstrip()
        )


@app.command("group")
def group_cmd(save: SaveOpt) -> None:
    """The group (31.10): the entity tree with stakes, treatments and each company's numbers."""
    path, data, _ = _game(save)
    _group_table(path, data)


@app.command("form-holding")
def form_holding_cmd(save: SaveOpt) -> None:
    """Form the holding company (31.2): it takes the listing, the cap table and the board."""
    from tst.sim.group.actions import FormHolding

    path, data, state = _game(save)
    state = _run(path, data, FormHolding(_founder(state))).new_state
    typer.echo(f"Holding company formed; {_energy(state, data)}")
    _group_table(path, data)


@app.command("mandate")
def mandate_cmd(
    save: SaveOpt,
    company: Annotated[int, typer.Option("--company", help="A subsidiary's company id")],
    kind: Annotated[str, typer.Option("--kind", help="grow, margin or return_cash")],
    capex: Annotated[int, typer.Option("--capex-cents", help="Yearly capex limit; 0: none")] = 0,
) -> None:
    """Set a subsidiary's mandate (31.4): what its CEO runs it for."""
    from tst.sim.group.actions import SetMandate

    path, data, state = _game(save)
    state = _run(path, data, SetMandate(_founder(state), company, kind, capex)).new_state  # type: ignore[arg-type]
    typer.echo(f"Mandate set; {_energy(state, data)}")
    _group_table(path, data)


def _group_act(save: str, make: Callable[[int], Action]) -> None:
    path, data, state = _game(save)
    state = _run(path, data, make(_founder(state))).new_state
    typer.echo(f"Done; {_energy(state, data)}")
    _group_table(path, data)


CompanyOpt = Annotated[int, typer.Option("--company", help="The company's id")]
PctOpt = Annotated[float, typer.Option("--pct", help="Percent of the company, e.g. 30")]


@app.command("sell-stake")
def sell_stake_cmd(save: SaveOpt, company: CompanyOpt, pct: PctOpt) -> None:
    """Sell part of a subsidiary to investors; the group keeps control (31.5)."""
    from tst.sim.group.actions import SellStake

    _group_act(save, lambda f: SellStake(f, company, round(pct * 100)))


@app.command("buy-out")
def buy_out_cmd(save: SaveOpt, company: CompanyOpt) -> None:
    """Buy out a subsidiary's minorities at the premium (31.5)."""
    from tst.sim.group.actions import BuyOutMinorities

    _group_act(save, lambda f: BuyOutMinorities(f, company))


@app.command("carve-out")
def carve_out_cmd(save: SaveOpt, company: CompanyOpt, pct: PctOpt) -> None:
    """List 10-40% of a subsidiary (31.5)."""
    from tst.sim.group.actions import CarveOut

    _group_act(save, lambda f: CarveOut(f, company, round(pct * 100)))


@app.command("spin-off")
def spin_off_cmd(
    save: SaveOpt,
    company: CompanyOpt,
    keep: Annotated[
        float, typer.Option("--keep", help="Percent the group keeps, at most 19.9")
    ] = 0.0,
) -> None:
    """Give a subsidiary's shares to the holding company's shareholders (31.5)."""
    from tst.sim.group.actions import SpinOff

    _group_act(save, lambda f: SpinOff(f, company, round(keep * 100)))


@app.command("stake")
def stake_cmd(save: SaveOpt, company: CompanyOpt, pct: PctOpt) -> None:
    """Buy a listed rival's shares on the market up to --pct (31.5)."""
    from tst.sim.group.actions import BuyStake

    _group_act(save, lambda f: BuyStake(f, company, round(pct * 100)))


@app.command("venture")
def venture_cmd(
    save: SaveOpt,
    startup: Annotated[int, typer.Option("--startup", help="The startup's company id")],
    cents: Annotated[int, typer.Option("--cents", help="The investment, cents")],
) -> None:
    """Invest in a startup's round for 5-25% (31.5)."""
    from tst.sim.group.actions import VentureInvest

    _group_act(save, lambda f: VentureInvest(f, startup, cents))


@app.command("transfer-price")
def transfer_price_cmd(
    save: SaveOpt,
    flow: Annotated[str, typer.Option("--flow", help="SELLER:BUYER:GOOD, e.g. 7:1:compute")],
    kind: Annotated[str, typer.Option("--kind", help="cost, cost_plus or market")],
    margin: Annotated[float | None, typer.Option(help="cost plus: the margin, 0-1")] = None,
) -> None:
    """Set the price one group company supplies another at (31.6)."""
    from tst.sim.group.actions import SetTransferPrice

    seller, buyer, good = flow.split(":")
    _group_act(save, lambda f: SetTransferPrice(f, int(seller), int(buyer), good, kind, margin))


# --- M18 (formulas.md 34): exploration -------------------------------------------------------


def _explore_table(path: Path, data: LoadedData) -> None:
    """Every project's stage and ranges (34.5: revealed values only)."""
    from tst.api import exploration_views

    with repository.read_session(path) as session:
        state = repository.read_state(session)
    out = exploration_views.exploration_out(state, {}, data)
    if not out.projects:
        typer.echo("No exploration projects.")
    for p in out.projects:
        typer.echo(
            f"#{p.id} {p.label} [{p.status}] {p.commodity or '-'} stage {p.stage or '-'}; "
            f"spent {format_money(p.spent_cents)}; licence to {format_turn(p.expires_turn - 1)}"
        )
        if p.reading:
            typer.echo(f"   survey: {p.reading} anomaly ({p.kind or '-'})")
        for name, r in (("sample", p.sample_grade), ("holes", p.grade), ("estimate", p.est_grade)):
            if r is not None:
                typer.echo(
                    f"   {name}: grade {r.low:.4%}-{r.high:.4%} (±{r.pct:.0%})"
                    + (f", {len(p.holes)} holes" if name == "holes" else "")
                )
        if p.est_tonnage_mt is not None:
            t = p.est_tonnage_mt
            typer.echo(f"   {p.category}: {t.low:.1f}-{t.high:.1f} Mt")
        if p.npv_mid_cents is not None:
            typer.echo(
                f"   {p.level}: NPV {format_money(p.npv_low_cents or 0)} to "
                f"{format_money(p.npv_high_cents or 0)} (mid {format_money(p.npv_mid_cents)})"
            )
        if p.permit_start is not None:
            typer.echo(
                f"   permit: applied {format_turn(p.permit_start)}, typically "
                f"{p.permit_years_low:g}-{p.permit_years_high:g} years; protests {p.protests}"
            )
        if p.sale_quote_cents:
            typer.echo(f"   {p.buyer} would pay {format_money(p.sale_quote_cents)}")


@app.command("geology")
def geology_cmd(
    save: SaveOpt,
    region: Annotated[str | None, typer.Option("--region", help="A region key")] = None,
    commodity: Annotated[str | None, typer.Option("--commodity", help="A commodity key")] = None,
    study: Annotated[bool, typer.Option(help="Start a desk study of --commodity in --region")] = (
        False
    ),
) -> None:
    """A region's geology (34.1): prospectivity, the latest desk study's bands, licences; with
    --study, start a desk study (34.2). Without --region: every project."""
    from tst.api import exploration_views
    from tst.sim.exploration.pipeline import StartDeskStudy

    path, data, state = _game(save)
    if region is None:
        _explore_table(path, data)
        return
    if study:
        if commodity is None:
            raise _fail("--study needs --commodity")
        state = _run(path, data, StartDeskStudy(_founder(state), region, commodity)).new_state
        typer.echo(f"Desk study started; {_energy(state, data)}")
    with repository.read_session(path) as session:
        state = repository.read_state(session)
    out = exploration_views.exploration_out(state, {}, data)
    info = next((r for r in out.regions if r.key == region), None)
    if info is None:
        raise _fail(f"unknown region {region!r}")
    typer.echo(
        f"{info.label}: licence {format_money(info.licence_fee_cents)}, survey "
        f"{format_money(info.survey_cost_cents)}, holes {format_money(info.hole_cost_low_cents)}"
        f"-{format_money(info.hole_cost_high_cents)}, permits {info.permit_years_low:g}-"
        f"{info.permit_years_high:g} years"
    )
    for key, p in info.prospectivity.items():
        if commodity is None or key == commodity:
            typer.echo(f"  {key}: prospectivity {p:.2f} ({info.basis[key]})")
    for b in (x for x in out.blocks if x.region == region):
        bands = " ".join(
            f"{k}:{v}" for k, v in sorted(b.bands.items()) if commodity is None or k == commodity
        )
        if bands or b.holder:
            typer.echo(
                f"  block {b.index + 1}: {bands or '-'}"
                + (f"; held by {b.holder}" if b.holder else "")
            )


@app.command("licence")
def licence_cmd(
    save: SaveOpt,
    region: Annotated[str, typer.Option("--region", help="A region key")],
    block: Annotated[int, typer.Option("--block", min=1, help="The block's number (1-based)")],
) -> None:
    """An exploration licence on a free block (34.2): a project."""
    from tst.sim.exploration.pipeline import TakeLicence

    path, data, state = _game(save)
    state = _run(path, data, TakeLicence(_founder(state), region, block - 1)).new_state
    typer.echo(f"Licensed; {_energy(state, data)}")
    _explore_table(path, data)


def _stage(save: str, project: int, stage: str, commodity: str | None = None) -> None:
    from tst.sim.exploration.pipeline import StartStage

    path, data, state = _game(save)
    action = StartStage(_founder(state), project, stage, commodity)  # type: ignore[arg-type]
    state = _run(path, data, action).new_state
    typer.echo(f"{stage.replace('_', '-').capitalize()} started; {_energy(state, data)}")
    _explore_table(path, data)


ProjectOpt = Annotated[int, typer.Option("--project", help="An exploration project's id")]


@app.command("survey")
def survey_cmd(save: SaveOpt, project: ProjectOpt) -> None:
    """Geophysics and geochemistry: is there an anomaly, and of what (34.2)?"""
    _stage(save, project, "survey")


@app.command("sample")
def sample_cmd(
    save: SaveOpt,
    project: ProjectOpt,
    commodity: Annotated[str | None, typer.Option(help="Default: the anomaly's")] = None,
) -> None:
    """Sampling: a first grade range (34.2)."""
    _stage(save, project, "sampling", commodity)


@app.command("drill")
def drill_cmd(
    save: SaveOpt,
    project: ProjectOpt,
    holes: Annotated[int, typer.Option("--holes", min=1, help="Holes in the programme")] = 20,
) -> None:
    """A drilling programme: each hole narrows the grade range (34.2)."""
    from tst.sim.exploration.pipeline import OrderDrilling

    path, data, state = _game(save)
    state = _run(path, data, OrderDrilling(_founder(state), project, holes)).new_state
    typer.echo(f"Drilling {holes} holes; {_energy(state, data)}")
    _explore_table(path, data)


@app.command("estimate")
def estimate_cmd(save: SaveOpt, project: ProjectOpt) -> None:
    """A resource estimate: its category, tonnage and grade ranges (34.2)."""
    _stage(save, project, "estimate")


@app.command("feasibility")
def feasibility_cmd(
    save: SaveOpt,
    project: ProjectOpt,
    level: Annotated[str, typer.Option("--level", help="scoping, pre_feasibility or definitive")],
) -> None:
    """A feasibility study: capex, operating cost and NPV ranges at the price deck (34.2)."""
    _stage(save, project, level)


@app.command("permit")
def permit_cmd(save: SaveOpt, project: ProjectOpt) -> None:
    """Apply for the mining permit (34.2): 1-7 years by region, with protests (34.3)."""
    _stage(save, project, "permitting")


@app.command("sell-project")
def sell_project_cmd(save: SaveOpt, project: ProjectOpt) -> None:
    """Sell a project to a supplier at its quote (34.2)."""
    from tst.sim.exploration.pipeline import SellProject

    path, data, state = _game(save)
    result = _run(path, data, SellProject(_founder(state), project))
    sold = next(p for p in result.new_state.projects if p.id == project)
    typer.echo(f"Sold to {sold.sold_to} for {format_money(sold.sale_cents)}")


# --- M19: mining operations (formulas.md 35) --------------------------------------------


def _mines_table(path: Path, data: LoadedData) -> None:
    from tst.api import mining_views

    with repository.read_session(path) as session:
        state = repository.read_state(session)
        balances = repository.ledger_balances(session)
    out = mining_views.mines_out(state, balances, data)
    for c in out.companies:
        typer.echo(f"{c.name} ({c.role}, id {c.id}): cash {format_money(c.cash_cents)}")
    if not out.mines:
        typer.echo("No mines.")
    for m in out.mines:
        cost = f"{m.cost_usd_t:,.0f}" if m.cost_usd_t is not None else "-"
        capex = format_money(m.revised_cents if m.revised_cents is not None else m.estimate_cents)
        typer.echo(
            f"#{m.id} {m.name} [{m.status}], {m.company_name}: {m.subtype_label}, "
            f"{m.capacity_t:,.0f} t/yr; capex {capex}"
            + (" (estimate)" if m.revised_cents is None else "")
            + f"; built {m.construction_done}/{m.construction_months} months; staff "
            f"{m.staff}/{m.staff_needed}"
        )
        if m.history:
            last = m.history[-1]
            typer.echo(
                f"   {last.label}: {last.output_t:,.0f} t at grade {last.grade:.4f}; price "
                f"${m.price_usd_t:,.0f}/t, cost ${cost}/t; margin "
                f"{format_money(last.margin_cents)}"
            )
        if m.reserves_low_t is not None and m.reserves_high_t is not None:
            typer.echo(
                f"   reserves (est.) {m.reserves_low_t:,.0f}-{m.reserves_high_t:,.0f} t; "
                f"reclamation owed {format_money(m.reclamation_owed_cents)}"
            )
    for q in out.quotes:
        typer.echo(
            f"Project {q.project_id} {q.label} ({q.commodity_label}, {q.company_name}): "
            + (
                f"{q.subtype_label}, {q.capacity_low_t:,.0f}-{q.capacity_high_t:,.0f} t/yr, "
                f"capex {format_money(q.estimate_cents)} at {q.design_t:,.0f} t/yr, overrun "
                f"{q.overrun_low:.0%}-{q.overrun_high:.0%}"
                if q.allowed
                else q.reason
            )
        )
    for b in out.bids:
        typer.echo(f"Bid {b.id}: {b.bidder} offers {format_money(b.cents)} for {b.asset}")


@app.command("mines")
def mines_cmd(save: SaveOpt) -> None:
    """The group's mines (35): construction, output, grade, cost against price, reserves as
    ranges, staff; permitted projects to build on; rivals' bids."""
    path, data, _ = _game(save)
    _mines_table(path, data)


@app.command("found-subsidiary")
def found_subsidiary_cmd(
    save: SaveOpt,
    name: Annotated[str, typer.Option("--name", help="The new company's name")],
    region: Annotated[str, typer.Option("--region", help="A region key")],
    cents: Annotated[int, typer.Option("--cents", min=1, help="Cash injection, in cents")],
) -> None:
    """Found a wholly owned subsidiary with a cash injection from the group (35.1)."""
    from tst.sim.mining.actions import FoundSubsidiary

    path, data, state = _game(save)
    state = _run(path, data, FoundSubsidiary(_founder(state), name, region, cents)).new_state
    typer.echo(f"Founded {name}; {_energy(state, data)}")
    _mines_table(path, data)


@app.command("transfer-asset")
def transfer_asset_cmd(
    save: SaveOpt,
    to: Annotated[int, typer.Option("--to", help="The receiving group company's id")],
    project: Annotated[int | None, typer.Option("--project", help="A project's id")] = None,
    facility: Annotated[int | None, typer.Option("--facility", help="A facility's id")] = None,
) -> None:
    """Move a project or a facility to another group company at book value (35.1)."""
    from tst.sim.mining.actions import TransferAsset

    path, data, state = _game(save)
    _run(path, data, TransferAsset(_founder(state), to, project, facility))
    typer.echo("Transferred")
    _mines_table(path, data)


@app.command("build-mine")
def build_mine_cmd(
    save: SaveOpt,
    project: ProjectOpt,
    capacity: Annotated[
        float | None, typer.Option("--capacity", help="t a year (default: the design)")
    ] = None,
) -> None:
    """Build a mine on a permitted project (35.2)."""
    from tst.sim.mining.actions import BuildMine

    path, data, state = _game(save)
    state = _run(path, data, BuildMine(_founder(state), project, capacity)).new_state
    typer.echo(f"Mine ordered; {_energy(state, data)}")
    _mines_table(path, data)


@app.command("care-maintenance")
def care_maintenance_cmd(
    save: SaveOpt,
    mine: Annotated[int, typer.Option("--mine", help="A mine's id")],
    restart: Annotated[bool, typer.Option(help="Restart a mine on care and maintenance")] = False,
) -> None:
    """Put a producing mine on care and maintenance, or restart one (35.4)."""
    from tst.sim.mining.actions import CareMaintenance

    path, data, state = _game(save)
    state = _run(path, data, CareMaintenance(_founder(state), mine, restart)).new_state
    typer.echo(
        ("Restarting" if restart else "On care and maintenance") + f"; {_energy(state, data)}"
    )
    _mines_table(path, data)


# --- M25: Explain, achievements and mods ---------------------------------------------------


@app.command("explain")
def explain_cmd(
    save: SaveOpt,
    metric: Annotated[str, typer.Option("--metric", help="A metric key, e.g. churn or cash")],
    entity: Annotated[
        str | None,
        typer.Option(
            "--entity", help="Product or person id, account code (cost_line) or category key"
        ),
    ] = None,
) -> None:
    """Print a number's driver breakdown, its trend and the template explanation (M25)."""
    from tst.advisor.ask import explained
    from tst.advisor.metrics import METRICS
    from tst.advisor.template import amount, driver_text

    path, data, _ = _game(save)
    try:
        found = explained(path, data, metric, entity)
    except SimError as exc:
        keys = ", ".join(METRICS)
        raise _fail(f"{exc.message} (metrics: {keys})") from exc
    e = found.explanation
    value = "-" if e.value is None else amount(e.value, e.metric.unit)
    typer.echo(f"{e.metric.label} of {e.subject}: {value}")
    for item in e.items:
        typer.echo(f"  {item.label:<48} {amount(item.amount, item.unit)}")
    if e.note:
        typer.echo(f"  ({e.note})")
    if e.trend:
        trend = ", ".join(
            f"{format_turn(p.turn)} {amount(p.value, e.metric.unit)}" for p in e.trend
        )
        typer.echo(f"Trend: {trend}")
    for d in e.drivers:
        typer.echo(f"  - {driver_text(d, e.metric.unit, e.metric.label.lower())}")
    typer.echo(found.template)


@app.command("mods")
def mods_cmd() -> None:
    """List the data-editor mods in saves/mods (M25): name, files changed, description."""
    from tst.mods.store import list_mods

    settings = Settings()
    found = list_mods(settings.resolved_save_dir())
    if not found:
        typer.echo(
            "No mods. Make one in the Data editor (main menu), or write saves/mods/<name>.yaml."
        )
    for m in found:
        files = ", ".join(sorted(m.files)) or "no changes"
        typer.echo(f"{m.name:<24} {files}" + (f"  {m.description}" if m.description else ""))


# --- Commodities (M17, formulas.md 33) --------------------------------------------------------


@app.command("commodities")
def commodities(save: SaveOpt) -> None:
    """Commodity prices to this month, power by region, your contracts and offtakes (33)."""
    from tst.api.commodity_views import commodities_out
    from tst.api.routers.facilities import _stored

    path, data, state = _game(save)
    out = commodities_out(state, data, _stored(path, state, data), state.player.id)
    for g in out.goods:
        typer.echo(
            f"{g.label:<34} {g.price:>12,.2f} {g.unit:<12} index {g.index:.2f} "
            f"({g.change_12m:+.0%} in 12 months), {g.note}; you used {g.use_month:,.2f} "
            f"{g.volume_unit} last month"
        )
    typer.echo(
        "Power (x North America): " + ", ".join(f"{p.label} {p.index:.2f}" for p in out.power)
    )
    for d in out.deals:
        who = f" with {d.supplier_name}" if d.supplier_name else ""
        typer.echo(
            f"Deal {d.deal_id} ({d.kind}{who}, {d.status}): {d.good_label} "
            f"{d.volume_year:,.1f} a year, collar {d.floor:,.2f}-{d.ceiling:,.2f}, pays "
            f"{d.price_now:,.2f} now; saved {format_money(d.hedge_cents)}, take-or-pay "
            f"{format_money(d.charged_cents)}, prepaid left {format_money(d.prepaid_left_cents)};"
            f" {d.signed}-{d.ends}"
        )


@app.command("offtake")
def offtake_cmd(
    save: SaveOpt,
    good: Annotated[str, typer.Option(help="Commodity key, e.g. lithium_carbonate")],
    supplier: Annotated[str, typer.Option(help="Supplier key, e.g. sqm")],
    years: Annotated[int, typer.Option(help="3 to 10")],
    volume: Annotated[float, typer.Option(help="Volume units a year (t, kg or lot)")],
    prepay: Annotated[float, typer.Option(help="Share of year 1's value paid now, 0-0.3")] = 0.0,
) -> None:
    """Sign an offtake agreement inside a collar; take-or-pay 70%; energy 5 (33.3)."""
    from tst.sim.actions.commodities import SignOfftake

    path, data, state = _game(save)
    result = _run(path, data, SignOfftake(_founder(state), good, supplier, years, volume, prepay))
    deal = max(result.new_state.commodity_deals, key=lambda x: x.id)
    typer.echo(
        f"Offtake {deal.id}: {volume:,.1f} a year of {good} from {supplier} until "
        f"{format_turn(deal.end_turn)}, collar {deal.floor:,.2f}-{deal.ceiling:,.2f}, prepaid "
        f"{format_money(deal.prepaid_cents)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("commodity-contract")
def commodity_contract(
    save: SaveOpt,
    good: Annotated[str, typer.Option(help="Commodity key")],
    months: Annotated[int, typer.Option(help="6 to 36")],
    volume: Annotated[float, typer.Option(help="Volume units a year")],
) -> None:
    """Fix a commodity's price for 6-36 months; take-or-pay at the end; energy 6 (33.3)."""
    from tst.sim.actions.commodities import SignCommodityContract

    path, data, state = _game(save)
    result = _run(path, data, SignCommodityContract(_founder(state), good, months, volume))
    deal = max(result.new_state.commodity_deals, key=lambda x: x.id)
    typer.echo(
        f"Contract {deal.id}: {volume:,.1f} a year of {good} at {deal.signing_price:,.2f} "
        f"until {format_turn(deal.end_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


# --- M20 (formulas.md 36): refineries -------------------------------------------------------


def _recipe_key(kind: str, data: LoadedData) -> str:
    """A recipe key, or a kind with one recipe (`--kind silicon_smelter`)."""
    rb = data.balance.refining
    if kind in rb.recipes:
        return kind
    keys = rb.recipes_of(kind)
    if len(keys) == 1:
        return keys[0]
    if keys:
        raise _fail(f"{kind} has recipes {', '.join(keys)}: name one")
    raise _fail(f"unknown refinery kind {kind!r}")


@app.command("recipe")
def recipe_cmd(
    save: SaveOpt,
    kind: Annotated[str, typer.Option("--kind", help="A refinery kind or recipe key")],
    region: Annotated[str | None, typer.Option("--region", help="Cost it in this region")] = None,
) -> None:
    """A refinery recipe (36.1): inputs, yield, power and a unit's cost now against market, in
    every region (or one)."""
    from tst.api import refining_views

    _, data, state = _game(save)
    key = _recipe_key(kind, data)
    r = data.balance.refining.recipes[key]
    k = data.balance.facility.kinds[r.kind]
    size = (k.sizes or data.balance.facility.sizes)[0]
    typer.echo(
        f"{r.label} ({key}, {k.label}): {r.input_good or 'its host plant'} -> {r.output_good}, "
        f"yield {r.yield_:g}, {r.mwh_per_unit:g} MWh a unit, built in {k.build_months} months"
    )
    for reg in [region] if region else data.game_data.region_keys:
        q = refining_views.quote_out(state, key, reg, size, data)
        unit = format_money(round(q.unit_cost_cents))
        typer.echo(
            f"  {reg}: power x{q.power_index:.2f}, unit cost {unit}"
            f" vs market {format_money(round(q.market_cents))} (margin {q.margin:+.1%}); capex"
            f" {format_money(q.capex_cents)} for {size:,} {k.unit}"
        )


@app.command("build-refinery")
def build_refinery_cmd(
    save: SaveOpt,
    kind: Annotated[str, typer.Option("--kind", help="A refinery kind or recipe key")],
    region: Annotated[str, typer.Option("--region", help="A region key")],
    capacity: Annotated[int, typer.Option("--capacity", help="One of the kind's sizes")],
    host: Annotated[int | None, typer.Option("--host", help="A by-product line's host plant")] = (
        None
    ),
) -> None:
    """Order a refinery (36.1): capex quoted now (it may run over), energy 12."""
    from tst.sim.refining.actions import BuildRefinery

    path, data, state = _game(save)
    key = _recipe_key(kind, data)
    result = _run(path, data, BuildRefinery(_founder(state), key, region, capacity, host))
    ref = max(result.new_state.refineries, key=lambda x: x.facility_id)
    f = result.new_state.facility(ref.facility_id)
    assert f is not None
    typer.echo(
        f"Plant {f.id} ordered: {key} in {region}, {capacity:,} capacity, estimated "
        f"{format_money(ref.estimate_cents)}, ready {format_turn(f.ready_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("refineries")
def refineries_cmd(save: SaveOpt) -> None:
    """The group's refineries (36): output, yield, unit cost against market, margin."""
    from tst.api import refining_views

    _, data, state = _game(save)
    out = refining_views.refineries_out(state, data)
    if not out.plants:
        typer.echo("No refineries.")
    for p in out.plants:
        line = f"{p.id} {p.name} [{p.status}] {p.size:,} {p.unit}"
        line += f", staff {p.staff}/{p.staff_needed}"
        if p.status == "building":
            line += f", ready {p.ready_label}, paid {format_money(p.capex_paid_cents)}"
            line += f" of an estimated {format_money(p.estimate_cents)}"
        typer.echo(line)
        m = p.month
        if m is not None:
            margin = f"{m.margin:+.1%}" if m.margin is not None else "-"
            typer.echo(
                f"  {format_turn(m.turn)}: {m.made:,.1f} {p.output_unit} (yield {m.yield_:.2f}),"
                f" unit {format_money(round(m.unit_cost_cents))} vs market"
                f" {format_money(round(m.market_cents))}, margin {margin}; power"
                f" {format_money(m.power_cents)} at x{m.power_index:.2f}"
            )
    for x in out.supply:
        typer.echo(f"  supply: {x.volume:,.1f} {x.good} {x.seller} -> {x.buyer} {x.product or ''}")


# --- M21: fabs and process nodes (formulas.md 38) -------------------------------------------


@app.command("nodes")
def nodes_cmd(save: SaveOpt) -> None:
    """The process-node timeline (38.1, 38.3): nodes, who runs them, future windows, foundries."""
    from tst.api import fab_views

    _, data, state = _game(save)
    out = fab_views.nodes_out(state, data)
    typer.echo(
        f"{format_turn(out.turn)}: leading edge {out.leading_label}, median {out.median_label};"
        f" foundry prices x{out.price_factor:.2f}, allocation x{out.allocation_factor:.2f}"
    )
    for n in out.nodes:
        when = n.first_label or n.window_label or "-"
        who = ", ".join(f"{r.name} {r.label}" for r in n.reached)
        price = f", wafer {format_money(round(n.market_cents))}" if n.market_cents else ""
        euv = " EUV" if n.euv else ""
        typer.echo(f"  {n.label:<14} {when:<18}{euv}{price}; need level {n.need_level:.0f}; {who}")
    for f in out.foundries:
        typer.echo(
            f"  {f.name}: {f.newest_label or '-'}, {f.capacity_k:,.0f}k starts a month"
            f" ({f.open_share:.0%} open){' (stopped)' if f.stopped else ''}"
        )


@app.command("build-fab")
def build_fab_cmd(
    save: SaveOpt,
    node: Annotated[str, typer.Option("--node", help="A nodes.yaml key, e.g. n28 or n5")],
    capacity: Annotated[int, typer.Option("--capacity", help="Wafer starts a month")],
    region: Annotated[str, typer.Option("--region", help="A region key")],
    duv: Annotated[bool, typer.Option("--duv", help="7 nm by DUV (no EUV tools)")] = False,
) -> None:
    """Order a fab (38.2): capex quoted now (it may run over), energy 12."""
    from tst.sim.fabs.actions import BuildFab

    path, data, state = _game(save)
    result = _run(path, data, BuildFab(_founder(state), node, region, capacity, duv))
    fab = max(result.new_state.fabs, key=lambda x: x.facility_id)
    f = result.new_state.facility(fab.facility_id)
    assert f is not None
    tools = f", {fab.tools} EUV tools" if fab.tools else ""
    typer.echo(
        f"Fab {f.id} ordered: {node} in {region}, {capacity:,} wafer starts a month, estimated "
        f"{format_money(fab.estimate_cents)}{tools}, ready {format_turn(f.ready_turn)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("fabs")
def fabs_cmd(save: SaveOpt) -> None:
    """The company's fabs (38.2): node, use, yield, cost a start against the market."""
    from tst.api import fab_views

    _, data, state = _game(save)
    out = fab_views.fabs_out(state, data)
    typer.echo(f"Process level {out.process_level:.1f}")
    if not out.fabs:
        typer.echo("No fabs.")
    for p in out.fabs:
        line = f"{p.id} {p.name} {p.node_label} [{p.status}] {p.size:,} starts a month"
        line += f", staff {p.staff}/{p.staff_needed}, yield {p.yield_:.0%}"
        if p.status != "live":
            line += f", ready {p.ready_label}, paid {format_money(p.capex_paid_cents)}"
            line += f" of an estimated {format_money(p.estimate_cents)}"
        typer.echo(line)
        m = p.month
        if m is not None and m.available > 0:
            typer.echo(
                f"  {format_turn(m.turn)}: use {m.utilization:.0%} (own {m.own:,.0f}, slots"
                f" {m.sold:,.0f}), cost a start {format_money(round(m.cost_per_start_cents))} vs"
                f" market {format_money(round(m.market_cents))}, slots"
                f" {format_money(m.revenue_cents)}"
            )


@app.command("upgrade-fab")
def upgrade_fab_cmd(
    save: SaveOpt, fab: Annotated[int, typer.Option("--fab", help="The fab's facility id")]
) -> None:
    """Convert a fab to the next node (38.2): 60% of a new fab's capex, offline meanwhile."""
    from tst.sim.fabs.actions import UpgradeFab

    path, data, state = _game(save)
    result = _run(path, data, UpgradeFab(_founder(state), fab))
    got = next(x for x in result.new_state.fabs if x.facility_id == fab)
    ready = format_turn(got.upgrade_ready) if got.upgrade_ready is not None else "-"
    typer.echo(f"Fab {fab} converts to {got.upgrade_node}, ready {ready}")


# --- M22 (formulas.md 39): geopolitics and export controls ------------------------------------


@app.command("world")
def world_cmd(save: SaveOpt) -> None:
    """Blocs, tension, the export rules announced so far, licences and your exposure (39);
    from 2026 the chain companies by good: capacity and utilisation (M28, 41.1)."""
    from tst.api import geopolitics_views, world_views

    _, data, state = _game(save)
    w = geopolitics_views.world_out(state, data)
    typer.echo(f"{format_turn(w.turn)}: US-China tension {w.tension:.0f}/100")
    for r in w.rules:
        if r.status in ("in_force", "coming", "suspended"):
            extra = f" until {r.suspended_until}" if r.suspended_until else ""
            typer.echo(
                f"  [{r.status}{extra}] {r.month} {r.title}: {r.actor_label}, {r.regime}"
                f" ({', '.join(r.goods)} to {', '.join(r.destinations)}) {r.tag or ''}"
            )
    for t in w.tariffs:
        typer.echo(f"  tariff: {t.title} {t.rate:.0%} ({', '.join(t.goods)})")
    for x in w.licences:
        typer.echo(f"  licence {x.id}: {x.product} to {x.country_label} [{x.status}] {x.rule}")
    for p in w.products:
        regions = ", ".join(
            f"{a.region} {a.blocked:.0%} closed"
            + (f", {a.variant:.0%} variant" if a.variant else "")
            for a in p.regions
        )
        typer.echo(f"  {p.product}: {regions or 'open'}; tariffs {format_money(p.tariff_cents)}")
    for sx in w.supply:
        typer.echo(
            f"  {sx.company} {sx.good_label}: {sx.exposed:.0%} exposed, allocation"
            f" {sx.allocation:.0%}, premium {sx.price_premium:+.0%} ({sx.rule})"
        )
    for lx in w.listings:
        typer.echo(f"  listed: {lx.company} on {lx.actor_label}'s entity list since {lx.since}")
    chain = world_views.chain(state, data)
    if not chain.started:
        typer.echo("Chain companies run from January 2026 (41.1).")
    for g in chain.goods:
        typer.echo(
            f"{g.label}: {g.capacity_year:,.0f} {g.unit} a year, "
            f"{g.utilisation:.0%} used, {g.market}"
        )
        for pr in g.producers:
            extra = f", building {pr.building:,.0f}" if pr.building else ""
            extra += f", mothballed {pr.mothballed:,.0f}" if pr.mothballed else ""
            owner = f" (owned by {pr.owner.name})" if pr.owner else ""
            typer.echo(
                f"  {pr.company_id:>4}  {pr.name:<36} {pr.country_label:<16}"
                f" {pr.capacity_year:>14,.0f} {pr.share:>5.0%}{extra}{owner}"
            )


@app.command("licence-request")
def licence_request_cmd(
    save: SaveOpt,
    product: Annotated[int, typer.Option("--product", help="A product id")],
    country: Annotated[str, typer.Option("--country", help="A countries.yaml key")],
) -> None:
    """Request an export licence for a product's sales to a country (39.3), energy 3."""
    from tst.sim.geopolitics.actions import RequestLicence

    path, data, state = _game(save)
    result = _run(path, data, RequestLicence(_founder(state), product, country))
    for x in result.new_state.licences:
        if x.product_id == product and x.country == country and x.status == "pending":
            typer.echo(
                f"Licence {x.id} requested ({x.rule_key}); decision {format_turn(x.decide_turn)}"
            )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("compliant-variant")
def compliant_variant_cmd(
    save: SaveOpt, product: Annotated[int, typer.Option("--product", help="A chip product id")]
) -> None:
    """Launch a compliant variant of a chip under the export threshold (39.3), energy 5."""
    from tst.sim.geopolitics.actions import LaunchVariant

    path, data, state = _game(save)
    result = _run(path, data, LaunchVariant(_founder(state), product))
    typer.echo(f"Compliant variant of product {product} launched {format_turn(state.turn)}")
    typer.echo(f"  {_energy(result.new_state, data)}")


# --- Automation (M27a, formulas.md 40) -----------------------------------------------------------


def _automation_cash(path: Path, state: GameState) -> int:
    from tst.sim.state import company_cash

    with repository.open_session(path) as session:
        return company_cash(repository.current_balances(session, state.turn), state.player.id)


@app.command("automation")
def automation_cmd(save: SaveOpt) -> None:
    """Every area: who runs it, or who could, or why nobody can yet (40.8)."""
    from tst.api import automation_views

    path, data, state = _game(save)
    out = automation_views.automation_out(state, _automation_cash(path, state), data, True)
    typer.echo(
        f"Automation for {out.company_name} (default limit {format_money(out.default_limit_cents)})"
    )
    for a in out.areas:
        if a.owner is not None:
            limit = format_money(a.limit_cents or 0)
            status = f"run by {a.owner.name} ({a.owner.role}, {a.owner.fit}), limit {limit}"
            status += f", priority {a.priority}; {a.decisions} decisions this month"
            if a.proposals_waiting:
                status += f", {a.proposals_waiting} proposals waiting"
            if a.no_time:
                status += ", no time this month"
        elif a.status == "cant":
            status = f"can't automate yet: {a.reason}"
        else:
            names = ", ".join(f"{c.name} [{c.person_id}] ({c.fit})" for c in a.candidates)
            status = f"you manage it; could go to {names}"
        typer.echo(f"  {a.area:<12} {a.label}: {status}")


@app.command("automate")
def automate_cmd(
    save: SaveOpt,
    area: Annotated[str | None, typer.Option("--area", help="An area key (tst automation)")] = None,
    owner: Annotated[int | None, typer.Option("--owner", help="The person's id")] = None,
    limit: Annotated[int | None, typer.Option("--limit", help="Money limit in cents")] = None,
    everything: Annotated[bool, typer.Option("--all", help="Automate everything (40.8)")] = False,
) -> None:
    """Give an area to a person, or automate everything with the best displayed fits."""
    from tst.sim.automation.actions import SetAreaOwner
    from tst.sim.automation.plan import automate_everything

    path, data, state = _game(save)
    actor = _actor(state)
    if everything:
        plan = automate_everything(
            state, _automation_cash(path, state), data.balance, data.game_data
        )
        if not plan:
            raise _fail("nothing left that anyone can run")
        result = None
        for a in plan:
            result = _run(path, data, SetAreaOwner(actor, a.area, a.person_id, a.limit_cents))
            person = state.person(a.person_id)
            typer.echo(
                f"{a.area}: {person.first_name} {person.last_name}, "
                f"limit {format_money(a.limit_cents)}"
            )
        if result is not None:
            typer.echo(f"  {_energy(result.new_state, data)}")
        return
    if area is None or owner is None:
        raise _fail("give --area and --owner, or --all")
    result = _run(path, data, SetAreaOwner(actor, area, owner, limit))
    o = result.new_state.area_owner(result.new_state.player.id, area)
    person = result.new_state.person(owner)
    typer.echo(
        f"{area}: {person.first_name} {person.last_name}, "
        f"limit {format_money(o.limit_cents if o else 0)}"
    )
    typer.echo(f"  {_energy(result.new_state, data)}")


@app.command("take-back")
def take_back_cmd(
    save: SaveOpt, area: Annotated[str, typer.Option("--area", help="An area key")]
) -> None:
    """Manage an area yourself again (40.1)."""
    from tst.sim.automation.actions import TakeBackArea

    path, data, state = _game(save)
    result = _run(path, data, TakeBackArea(_actor(state), area))
    typer.echo(f"You manage {area} again")
    typer.echo(f"  {_energy(result.new_state, data)}")


# --- M28 (formulas.md 41): a living world ------------------------------------------------------


@app.command("company")
def company_cmd(
    save: SaveOpt,
    rival: Annotated[str, typer.Option("--rival", help="A rival's name (or the start of it)")],
) -> None:
    """A rival's company page (41.7): owner and group, executives, facilities, financials,
    deals and news."""
    from tst.api import rival_views

    _, data, state, balances = _rival_view(save)
    wanted = rival.casefold()
    found = [c for c in state.companies if not c.is_player and c.name.casefold() == wanted]
    found = found or [
        c for c in state.companies if not c.is_player and c.name.casefold().startswith(wanted)
    ]
    if not found:
        raise _fail(f"no rival named {rival!r}")
    company = min(found, key=lambda c: c.id)
    p = rival_views.rival_profile(
        state, company, balances, data, visible_moves(state, state.rival_moves)
    )
    typer.echo(f"{p.name} ({p.personality_label}){' - failed' if p.failed else ''}")
    w = p.world
    if w is None:
        typer.echo("  The living world starts in January 2026 (41.1).")
        return
    if w.country_label:
        typer.echo(f"  {w.kind} company in {w.country_label}")
    if w.owner:
        typer.echo(f"  owned by {w.owner.name}, run for {w.mandate or '-'}")
    for s in w.subsidiaries:
        typer.echo(f"  subsidiary: {s.company.name} ({s.mandate}) since {s.since_label}")
    for ex in w.executives:
        typer.echo(f"  {ex.role}: {ex.name} (since {ex.since_label})")
    for f in w.facilities:
        ready = f", ready {f.ready_label}" if f.ready_label else ""
        typer.echo(
            f"  facility {f.facility_id}: {f.good_label} in {f.country_label}, "
            f"{f.capacity_year:,.0f} {f.unit} a year, {f.status}{ready}, {f.cost_band} cost"
        )
    fin = w.financials
    if fin is not None and fin.listed:
        typer.echo(
            f"  revenue {format_money(fin.revenue_year_cents or 0)} a year, EBITDA "
            f"{format_money(fin.ebitda_year_cents or 0)}"
        )
    elif fin is not None and fin.revenue_range is not None and fin.ebitda_range is not None:
        rr, er = fin.revenue_range, fin.ebitda_range
        typer.echo(
            f"  revenue {format_money(rr.low_cents)}-{format_money(rr.high_cents)} a year "
            f"(estimated), EBITDA {format_money(er.low_cents)}-{format_money(er.high_cents)}"
        )
    for d in w.deals:
        typer.echo(
            f"  deal {d.date_label}: {d.buyer.name} buys {d.target.name} for "
            f"{format_money(d.price_cents)} ({d.kind}, {d.status})"
        )
    for o in w.offtakes:
        typer.echo(
            f"  offtake: {o.buyer.name} from {o.seller.name}, {o.volume:,.0f} {o.unit} of "
            f"{o.good_label} a year to {o.ends_label}"
        )
    for n in w.news:
        typer.echo(f"  {n.date_label} [{n.kind_label}] {n.message}")


if __name__ == "__main__":
    app()


@app.command("equipment")
def equipment_cmd(save: SaveOpt) -> None:
    """Semiconductor equipment (M33, 47): ASML's tool generations, prices and order book; your
    tool orders with their queue place as a range; stock, controls and the lithography
    programme."""
    from tst.api import equipment_views

    _, data, state = _game(save)
    if data.game_data.equipment is None:
        typer.echo("No equipment data.")
        return
    e = equipment_views.equipment_out(state, data)
    typer.echo(f"{format_turn(state.turn)}: {e.supplier}'s tools")
    for g in e.generations:
        last = g.shipments[-1] if g.shipments else None
        typer.echo(
            f"  {g.label} ({g.model}): {g.wph:.0f} wph, uptime {g.uptime:.0%},"
            f" {format_money(g.price_cents)}"
            + (f" (list {format_money(g.list_cents)})" if g.price_cents != g.list_cents else "")
            + (f", {last.tools} in {last.year}" if last else "")
            + (f", book {g.book}" if g.queued else "")
            + ("" if g.shipping else f", first shipment {g.first_shipment_label}")
        )
    for o in e.orders:
        typer.echo(
            f"  order {o.id}: {o.delivered}/{o.tools} {o.generation_label} for {o.fab or 'stock'},"
            f" placed {o.placed_label}, {o.status}"
            + (f", last tool in {o.lead_label}" if o.status == "open" else "")
            + (" (prepaid)" if o.prepaid else "")
        )
    for st in e.stock:
        typer.echo(f"  stock: {st.tools} {st.generation_label} ({st.source})")
    for c in e.controls:
        typer.echo(f"  control {c.month_label}: {c.title}{'' if c.in_force else ' (lapsed)'}")
    p = e.programme
    typer.echo(
        "  lithography programme: "
        + (
            f"level {p.level:.0f}, {p.researchers} researchers"
            if p.unlocked
            else (p.unlock_reason or "")
        )
    )
    for stg in p.stages:
        typer.echo(
            f"    {stg.label}: {stg.status}"
            + (
                f", since {stg.started_label}, {format_money(stg.spent_cents)} spent"
                if stg.started_label
                else ""
            )
            + (f", ends {stg.end_window_label}" if stg.end_window_label else "")
        )


@app.command("platforms")
def platforms_cmd(
    save: SaveOpt,
    region: Annotated[str | None, typer.Option(help="One region key; default every region")] = None,
) -> None:
    """Platforms (M31, 44): users, developers, catalogue and fees by region; your device lines'
    platforms and your apps' store fees and listings."""
    from tst.api import platform_views

    _, data, state = _game(save)
    p = platform_views.platforms_out(state, data)
    if not p.platforms:
        typer.echo("No platforms yet.")
        return
    typer.echo(
        f"{format_turn(state.turn)}: platforms {'computed' if p.started else 'from the record'};"
        f" store fees {'posting' if p.fees_posting else 'from 2026'}"
    )
    regions = [region] if region else list(data.game_data.region_keys)
    for key in regions:
        typer.echo(f"{key}:")
        for pl in p.platforms:
            r = next((x for x in pl.regions if x.region == key), None)
            if r is None or (r.users <= 0 and not pl.own):
                continue
            devs = (
                f"{r.developer_share:.1%}"
                if r.developer_share is not None
                else f"{r.developer_range[0]:.0%}-{r.developer_range[1]:.0%}"
            )
            paths = "; ".join(f"{x.label} {x.rate:.0%}" for x in r.fees.regulated)
            typer.echo(
                f"  {pl.name} ({pl.store}, {pl.owner_label}): users {r.users:.1%}, developers"
                f" {devs}, catalogue {r.catalogue_index:.0f}, fee {r.fees.standard:.0%}"
                + (f", small {r.fees.small_rate:.0%}" if r.fees.small_rate is not None else "")
                + (
                    f", subscriptions {r.fees.subscription_rate:.0%}"
                    if r.fees.subscription_rate
                    else ""
                )
                + (f" [{paths}]" if paths else "")
                + (f" rules: {', '.join(r.rules)}" if r.rules else "")
            )
    for d in p.device_lines:
        typer.echo(f"  device line {d.name}: {d.platform_name}")
    for a in p.apps:
        listing = "; ".join(f"{x.platform_name} {x.region}: {x.status}" for x in a.listings)
        typer.echo(
            f"  app {a.name}: store fees {format_money(a.fees_total_cents)} a month"
            + (f"; {listing}" if listing else "")
        )


@app.command("power")
def power_cmd(
    save: SaveOpt,
    region: Annotated[str | None, typer.Option(help="One region key; default every region")] = None,
) -> None:
    """Power (M32, 46): grid prices, carbon, queues and outages by region; your energy, plants,
    contracts and emissions."""
    from tst.api import power_views

    _, data, state = _game(save)
    p = power_views.power_out(state, data)
    typer.echo(
        f"{format_turn(state.turn)}: owned plants "
        + ("unlocked" if p.unlocked else f"unlock at stage {p.min_stage}")
        + f"; emissions this year: scope 1 {p.scope1_year:,.0f} t, scope 2 {p.scope2_year:,.0f} t"
    )
    for r in p.regions:
        if region and r.region != region:
            continue
        typer.echo(
            f"{r.label}: grid ${r.grid_usd_mwh:,.1f}/MWh, carbon ${r.carbon_usd_t:,.1f}/t, queue"
            f" {r.queue_lo_months:.0f}-{r.queue_hi_months:.0f} months, outages"
            f" {r.outages_a_year:.1f} a year; cheapest new plant {r.cheapest_plant}"
            f" ${r.cheapest_usd_mwh:,.1f}/MWh"
        )
        if r.demand_mwh:
            typer.echo(
                f"  energy {r.demand_mwh:,.0f} MWh ({r.peak_mw:,.1f} MW): plants"
                f" {r.plant_mwh:,.0f}, PPAs {r.ppa_mwh:,.0f}, grid {r.grid_mwh:,.0f}, exported"
                f" {r.exported_mwh:,.0f}; cost {format_money(r.net_cents)} (grid"
                f" {format_money(r.grid_cents)})"
            )
    for pl in p.plants:
        typer.echo(
            f"  plant {pl.name}: {pl.status}, quoted {format_money(pl.estimate_cents)}, paid"
            f" {format_money(pl.paid_cents)}"
            + (f", behind {pl.site_name}" if pl.site_name else "")
            + (
                f", queue {pl.queue_lo_months:.0f}-{pl.queue_hi_months:.0f} months"
                if pl.queue_lo_months is not None and pl.queue_hi_months is not None
                else ""
            )
        )
    for c in p.ppas:
        typer.echo(
            f"  PPA {c.id} {c.producer_name} ({c.region_label}): {c.mwh_month:,.0f} MWh a month at"
            f" ${c.price_usd_mwh:,.1f}, {format_turn(c.start_turn)}-{format_turn(c.end_turn)},"
            f" {c.status}"
        )
    for q in p.queue:
        if q.connected_turn is None:
            typer.echo(
                f"  queued: {q.name} ({q.mw:,.0f} MW) since {format_turn(q.joined_turn)}, typical"
                f" {q.lo_months:.0f}-{q.hi_months:.0f} months"
            )
    for o in p.outages[-6:]:
        typer.echo(f"  grid outage: {o.region_label}, {format_turn(o.turn)}")


@app.command("regulation")
def regulation_cmd(
    save: SaveOpt,
    history: Annotated[bool, typer.Option(help="Also list history's cases to 2025")] = False,
) -> None:
    """Regulation (M34, 48): your position against each designation test, designations,
    duties, investigations with their stages, warning signs and structural orders."""
    from tst.api import regulation_views
    from tst.db import repository

    path, data, state = _game(save)
    with repository.read_session(path) as session:
        balances = repository.ledger_balances(session)
    r = regulation_views.regulation_out(state, data, balances)
    typer.echo(
        f"{r.month}: regulation {'running' if r.running else 'from the record'};"
        f" your fines to date {format_money(r.fines_cents)}"
    )
    for t in r.tests:
        status = "designated" if t.designated else f"warned {t.warned}" if t.warned else "-"
        typer.echo(f"  test {t.regime_name}: {t.ratio:.0%} of the thresholds ({status})")
    for b in r.breaches:
        typer.echo(f"  BREACH {b}")
    for d in r.designations:
        if d.player or not d.historical or history:
            typer.echo(f"  designation {d.company} under {d.regime_name} since {d.since}")
    for x in r.duties:
        if x.player:
            flag = " (breached)" if x.breached else ""
            typer.echo(f"  duty {x.regulator_name}: {x.label} since {x.since}{flag}")
    for c in r.cases:
        if c.historical and not history:
            continue
        fine = f", fine {format_money(c.fine_cents)}" if c.fine_cents else ""
        window = f" ({c.stage_window})" if c.stage_window else ""
        typer.echo(
            f"  case {c.company} / {c.regulator_name}: {c.title}; {c.stage}{window}, "
            f"{c.outcome}{fine}" + (f"; odds {c.odds}" if c.odds else "")
        )
    for w in r.watches:
        signs = ", ".join(f"{s.kind} {s.month}" for s in w.signs)
        typer.echo(f"  warning signs {w.regulator_name} {w.market}: {signs}")
    for o in r.orders:
        typer.echo(f"  order {o.company}: separate {o.unit} by {o.deadline} ({o.status})")


@app.command("vehicles")
def vehicles_cmd(
    save: SaveOpt,
    region: Annotated[str | None, typer.Option(help="One region key; default every region")] = None,
) -> None:
    """Electric vehicles (M38, 49): EV shares, battery prices, subsidies, tariffs and approvals by
    region; rivals' shares; your cars, cell plants and charging networks."""
    from tst.api import vehicle_views

    _, data, state = _game(save)
    v = vehicle_views.vehicles_out(state, data)
    b = v.battery
    typer.echo(
        f"{format_turn(state.turn)}: cells {format_money(round(b.cell_cents))}/kWh, packs"
        f" {format_money(round(b.pack_cents))}/kWh (2010 dollars)"
        + (" - history holds to December 2025" if v.in_history else "")
    )
    typer.echo(f"  {v.scale_note}")
    for r in v.regions:
        if region and r.region != region:
            continue
        line = (
            f"{r.label}: EV share {r.ev_share:.1%}, {r.ev_sales_year:,.0f} EVs a year of"
            f" {r.car_sales_year:,.0f} cars, coverage {r.coverage:.0%}"
        )
        if r.approved_levels:
            line += f", approved {', '.join(r.approved_levels)}"
        typer.echo(line)
        for s in r.subsidies:
            rules = f" ({'; '.join(s.rules)})" if s.rules else ""
            typer.echo(f"  subsidy {s.title}: {format_money(s.amount_cents)}{rules}")
        for t in r.tariffs:
            typer.echo(f"  tariff {t.title}: {t.rate:.0%} on cars from {t.origin}")
        for rv in v.rivals:
            for sh in rv.shares:
                if sh.region == r.region and sh.share >= 0.01:
                    typer.echo(f"  {rv.company}: {sh.share:.0%}")
    for c in v.cars:
        typer.echo(
            f"car {c.name} ({c.status}): {c.spec.pack_kwh:g} kWh {c.spec.chemistry},"
            f" {c.range_km:,.0f} km, {c.spec.charge_kw:g} kW, {c.level} (capable"
            f" {c.capable_level}), {c.spec.platform} platform, cells {c.spec.cells};"
            f" {c.units_last_month:,.0f} sold last month, {c.customers:,.0f} on the road; unit"
            f" cost {format_money(round(c.unit_cost_cents))}; software"
            f" {format_money(c.software_cents_last_month)} a month ({c.software_share:.1%} of"
            " revenue)"
        )
        for e in c.eligibility:
            why = "" if e.eligible else f": {'; '.join(e.failed)}"
            typer.echo(
                f"  {e.scheme} in {e.region}: {'eligible' if e.eligible else 'not eligible'}{why}"
            )
    for p in v.cell_plants:
        typer.echo(
            f"cell plant {p.name}: {p.status}, {p.capacity_mwh:,} MWh a month {p.chemistry}, yield"
            f" {p.yield_rate:.0%}, made {p.made_kwh:,.0f} kWh at"
            f" {format_money(round(p.unit_cents))}/kWh; quoted {format_money(p.estimate_cents)}"
        )
    for n in v.charging:
        typer.echo(
            f"charging {n.name}: {n.status}, {n.chargers:,} chargers,"
            f" {'exclusive' if n.exclusive else 'open'}, sold {n.kwh_sold:,.0f} kWh for"
            f" {format_money(n.revenue_cents)}"
        )
    for i in v.incidents:
        typer.echo(
            f"incident {i.when}: {i.product} in {i.region} ({i.level}), {i.cars_recalled:,.0f}"
            f" cars recalled, {format_money(i.cost_cents)}"
        )


@app.command("pharma")
def pharma_cmd(
    save: SaveOpt,
    rivals: Annotated[bool, typer.Option(help="Also list the pharma rivals")] = False,
) -> None:
    """Pharmaceuticals (M42, 55): your programmes by stage with readouts, efficacy estimates,
    chances as ranges, filings and exclusivity; drugs' prices and revenue; plants, assets and
    deals. Hidden values are never shown."""
    from tst.api import pharma_views

    _path, data, state = _game(save)
    m = pharma_views.pharma_out(state, data)
    typer.echo(
        f"Discovery {m.in_discovery}/{m.discovery_slots} slots, {m.researchers} research staff;"
        f" AI discovery {'ready' if m.ai_ready else 'not available'}"
    )
    if not m.programmes:
        typer.echo("No programmes: start one with an indication and a modality.")
    for p in m.programmes:
        est = f"efficacy {p.efficacy.lo:.2f}-{p.efficacy.hi:.2f}"
        typer.echo(
            f"{p.name} [{p.id}] ({p.indication_label}, {p.modality}): {p.stage} {p.status};"
            f" {est}; planned end {p.planned_end}"
        )
        if p.next_stage and p.next_chance:
            typer.echo(
                f"  next: {p.next_stage}, chance {p.next_chance.lo:.0%}-{p.next_chance.hi:.0%},"
                f" {format_money(p.next_cost_cents or 0)}"
            )
        for r in p.history:
            typer.echo(f"  {r.month} {r.stage}: {'success' if r.success else 'failed'}")
        for v in p.reviews:
            typer.echo(f"  {v.regulator_name} {v.application}: {v.status}, {v.expected}")
        if p.value:
            typer.echo(
                f"  to approval {p.value.to_approval.lo:.0%}-{p.value.to_approval.hi:.0%};"
                f" rNPV {format_money(p.value.rnpv_lo_cents)} to"
                f" {format_money(p.value.rnpv_hi_cents)}"
            )
    for d in m.drugs:
        typer.echo(
            f"drug {d.name}: list {format_money(d.list_cents)} a year, {d.patients:,.0f} patients,"
            f" {format_money(d.year_cents)} in 12 months{' (generics)' if d.generic else ''}"
        )
    for pl in m.plants:
        typer.echo(f"plant {pl.id} {pl.label} ({pl.region}): ready {pl.ready}, {pl.quality}")
    for a in m.assets:
        typer.echo(
            f"asset {a.id} {a.name} ({a.indication_label}, {a.stage}): upfront"
            f" {format_money(a.upfront_cents)}, royalty {a.royalty:.0%}"
        )
    for x in m.deals:
        typer.echo(f"deal {x.kind} with {x.counterparty} ({x.programme or '-'}) {x.signed}")
    if rivals:
        for rv in m.rivals:
            typer.echo(f"rival {rv.name}: {format_money(rv.year_cents)} in 12 months")


@app.command("medical")
def medical_cmd(
    save: SaveOpt,
    rivals: Annotated[bool, typer.Option(help="Also list rivals' medical devices")] = False,
) -> None:
    """Medical devices (M41, 50): your devices with their class, routes and review ranges,
    studies, coverage and adoption by region, recalls, inspections and plants' quality."""
    from tst.api import medical_views

    _path, data, state = _game(save)
    m = medical_views.medical_out(state, data)
    if not m.devices:
        typer.echo("No medical devices: create a product in a medical category to start.")
    for d in m.devices:
        cls = f"US class {d.us_class}, EU {d.eu_class}" if d.use else "no intended use chosen"
        typer.echo(
            f"{d.name} ({d.category_label}, {d.status}): {d.use_label or '-'}; {cls};"
            f" evidence {d.evidence:.0%}; quality system {d.quality_level}"
        )
        for r in d.routes:
            extra = f", filed {r.filed}" if r.filed else ""
            why = f" [{r.blocker}]" if r.blocker and r.status == "not_filed" else ""
            typer.echo(f"  {r.regulator_name}: {r.label}, {r.review}; {r.status}{extra}{why}")
        for s in d.studies:
            odds = f", success {s.success_range}" if s.success_range else ""
            typer.echo(
                f"  study {s.kind} {s.patients} patients, readout {s.readout}: {s.status}{odds}"
            )
        for g in d.regions:
            if g.cleared == "not cleared":
                continue
            adopt = f", adoption {g.adoption:.0%}" if g.adoption is not None else ""
            typer.echo(
                f"  {g.label}: {g.cleared}; coverage {g.coverage}{adopt}; sells to"
                f" {g.sells_share:.0%} of demand"
            )
        for x in d.recalls:
            typer.echo(
                f"  recall class {x.klass} {x.turn}: {x.units} units, {format_money(x.cost_cents)}"
            )
    for i in m.inspections:
        typer.echo(f"inspection {i.turn} {i.regulator}: {i.finding}")
    for p in m.plants:
        typer.echo(f"plant {p.facility_id} ({p.region}): quality {p.level}")
    if rivals:
        for rv in m.rivals:
            typer.echo(f"rival {rv.company} {rv.product} ({rv.category}): {rv.share:.0%}")


@app.command("robotics")
def robotics_cmd(
    save: SaveOpt,
    region: Annotated[str | None, typer.Option(help="One region key; default every region")] = None,
) -> None:
    """Robotics (M39, 53.1-53.2): robot installations, labour costs and makers' shares by region;
    the humanoid market; your robot lines and plant automation."""
    from tst.api import robotics_views

    _, data, state = _game(save)
    r = robotics_views.robotics_out(state, data)
    typer.echo(
        f"{r.month}: a robot {format_money(round(r.options.robot_cents))}, installed"
        f" {format_money(round(r.options.system_cents))} (2010 dollars)"
    )
    typer.echo(f"  {r.scale_basis}")
    for g in r.regions:
        if region and g.region != region:
            continue
        typer.echo(
            f"{g.label}: {g.installations_year:,.0f} robots a year"
            f" ({g.game_installations_year:,.0f} in the game), labour"
            f" {format_money(round(g.labour_cents_hour))}/h"
            + (f", density {g.density:,.0f}" if g.density is not None else "")
            + (f", humanoid adoption {g.humanoid_adoption:.2%}" if g.humanoid_adoption else "")
        )
        for m in r.makers:
            for sh in m.shares:
                if sh.region == g.region and sh.share >= 0.01:
                    typer.echo(f"  {m.company} ({m.product}): {sh.share:.0%}")
    h = r.humanoids
    typer.echo(
        f"humanoids: {h.era} era ({h.window}), "
        + (f"arrived {h.arrived}" if h.arrived else "not yet arrived")
        + f"; actuators {format_money(round(h.actuator_cents))} (index {h.actuator_index:.2f})"
    )
    for a in h.announcements:
        typer.echo(f"  {a.month} {a.company}: {a.label}")
    for line in r.lines:
        cap = f", capability {line.capability:.0f}" if line.capability is not None else ""
        typer.echo(
            f"line {line.name} ({line.category}, {line.status}): quality {line.quality:.0f}{cap},"
            f" {line.customers:,.0f} customers, unit cost"
            f" {format_money(round(line.unit_cost_cents))}"
        )
    for p in r.plants:
        typer.echo(
            f"plant {p.name} ({p.kind}, {p.region}): {p.robots:,} robots of {p.max_robots:,},"
            f" automation {p.level:.0%}, saves {format_money(round(p.saving_cents))} a unit;"
            f" conversion cost {format_money(round(p.cost_without.total_cents))} ->"
            f" {format_money(round(p.cost_with.total_cents))} a unit"
        )


@app.command("mobility")
def mobility_cmd(save: SaveOpt) -> None:
    """Robotaxis (M39, 53.3): cities and rival services, your zones, fleets, rides, utilisation
    and incidents."""
    from tst.api import robotics_views

    _, data, state = _game(save)
    m = robotics_views.mobility_out(state, data)
    typer.echo(
        f"{m.month}: L4 {'reachable' if m.options.can_drive_l4 else 'not yet reachable'}"
        f" (lead {m.options.l4_lead:g}, AI quality {m.options.l4_ai_quality:g}); a bought"
        f" robotaxi {format_money(round(m.options.robotaxi_cents))}"
    )
    for c in m.cities:
        typer.echo(
            f"{c.label}: {'L4 approved' if c.l4_approved else 'no L4 approval'},"
            f" {c.trips_month:,.0f} trips a month in the game, fare"
            f" {format_money(round(c.fare_cents))}, acceptance {c.acceptance:.0%},"
            f" rival cars {c.rival_fleet:,.0f}"
        )
    for r in m.rivals:
        state_word = "running" if r.running else "stopped"
        typer.echo(
            f"  {r.operator} in {r.city} since {r.since} ({state_word}): {r.fleet:,.0f} cars,"
            f" {r.rides_week:,.0f} rides a week"
        )
    for z in m.zones:
        line = (
            f"zone {z.zone_id} {z.service} in {z.city_label} ({z.size}, {z.status}):"
            f" {z.cars:,} cars, fare {format_money(z.price_cents)}, break-even"
            f" {z.breakeven_rides:.1f} rides a car a day"
        )
        if z.month is not None:
            line += (
                f"; {z.month.rides:,.0f} rides, utilisation {z.month.utilisation:.0%},"
                f" contribution {format_money(z.month.contribution_cents)}"
            )
        typer.echo(line)
    for i in m.incidents:
        kind = "serious" if i.serious else "minor"
        typer.echo(f"incident {i.month}: {kind} in {i.city}, {format_money(i.cost_cents)}")


@app.command("space")
def space_cmd(save: SaveOpt) -> None:
    """Space (M40, 56): your reusability programme, launch vehicles, launches, constellations and
    coverage, subscribers and licences by region, cost a kg and rivals' public constellations."""
    from tst.api import space_views

    _, data, state = _game(save)
    s = space_views.space_out(state, data)
    if not s.open:
        typer.echo("this game has no space markets")
        return
    typer.echo(
        f"{s.month}: reusability lead {s.reusability_lead:.1f}"
        + (f", programme since {s.programme_started}" if s.programme_started else "")
        + f"; a bought launch {format_money(s.bought_launch_cents)} for"
        f" {s.bought_payload_kg:,.0f} kg"
    )
    for v in s.vehicles:
        grounded = f", grounded until {v.grounded_until}" if v.grounded_until else ""
        typer.echo(
            f"vehicle {v.name} ({v.level}, aims {v.aim}): {v.payload_kg:,.0f} kg,"
            f" {format_money(v.cost.flight_cents)} a flight,"
            f" {format_money(round(v.cost.cost_per_kg_cents))} a kg (expendable"
            f" {format_money(round(v.cost.expendable_per_kg_cents))}); {v.flights} flights,"
            f" {v.failures} failed; {v.cadence:.1f} launches a month{grounded}"
        )
    for c in s.constellations:
        typer.echo(
            f"constellation {c.name} ({c.kind}): {c.in_orbit:,} of {c.planned:,} in orbit,"
            f" {c.ground} waiting, {c.lost} lost; covers {', '.join(c.covered) or 'nothing'};"
            f" cash flow {format_money(c.payback.cash_cents)}"
            + (f", paid back {c.payback.paid_back}" if c.payback.paid_back else "")
        )
    for b in s.broadband:
        for r in b.regions:
            if r.covered or r.licence or r.subscribers:
                typer.echo(
                    f"  {b.name} in {r.label}: {'covered' if r.covered else 'not covered'},"
                    f" licence {r.licence or 'none'}, {r.subscribers:,.0f} subscribers of"
                    f" {r.serviceable:,.0f} serviceable"
                )
    for launch in s.launches[:10]:
        typer.echo(
            f"launch {launch.month} {launch.vehicle} ({launch.purpose}): "
            + ("success" if launch.ok else "FAILURE")
            + (f", {launch.satellites} satellites" if launch.satellites else "")
        )
    for rv in s.rivals:
        typer.echo(f"rival {rv.name} ({rv.company}): {rv.satellites:,.0f} satellites")
    for k in s.cost_per_kg:
        typer.echo(
            f"cost a kg: {k.vehicle} {format_money(round(k.cost_per_kg_cents))}"
            + (" (target)" if k.target else "")
        )


@app.command("government")
def government_cmd(
    save: SaveOpt,
    area: Annotated[str | None, typer.Option(help="One area (cloud, ai, space, ...)")] = None,
    all_tenders: Annotated[bool, typer.Option("--all", help="Closed tenders too")] = False,
) -> None:
    """Government (M44, 57): open tenders and their requirements, your bids with score bands,
    awards and protests, contracts, clearances and rivals' published awards."""
    from tst.api import government_views

    _, data, state = _game(save)
    g = government_views.government_out(state, data)
    if not g.enabled:
        typer.echo("This game has no government tenders.")
        return
    rec = g.record
    typer.echo(
        f"{g.month}: {rec.awards} defence awards, past performance {rec.past_performance:.0f},"
        f" {rec.reactions} staff letters, brand lost {rec.brand_lost:.1f}"
        + (f"; controlled: {', '.join(rec.controlled_products)}" if rec.controlled_products else "")
    )
    for t in g.tenders:
        if area and t.area != area:
            continue
        if (
            not all_tenders
            and t.status not in ("open", "evaluating", "protested")
            and t.my_bid is None
        ):
            continue
        typer.echo(
            f"[{t.id}] {t.title}: {format_money(t.ceiling_cents)} over {t.term_months} months,"
            f" {t.contract}, clearance {t.clearance}, {t.status}"
            f" (closes {t.closes}, award {t.award_month})"
        )
        if t.winners:
            band = f" (band {t.winning_band})" if t.winning_band else ""
            typer.echo(f"    awarded to {', '.join(t.winners)}{band}")
        if t.protest_by:
            typer.echo(f"    protested by {t.protest_by}")
        if t.status == "open":
            typer.echo(f"    requires: {'; '.join(t.requirements)}")
        for o in t.options:
            typer.echo(
                f"    you could bid {o.product} (quality {o.quality:.0f})"
                + (f": unmet {'; '.join(o.unmet)}" if o.unmet else ": meets every requirement")
            )
        if t.my_bid is not None:
            b = t.my_bid
            band = f", score {b.band.total}" if b.band is not None else ""
            typer.echo(f"    your bid: {format_money(b.price_cents)}, {b.status}{band}")
            for reason in b.reasons:
                typer.echo(f"      - {reason}")
    for c in g.contracts:
        typer.echo(
            f"contract {c.id} {c.title} ({c.status}, options {c.options}): performance"
            f" {c.performance:.0f}, revenue {format_money(c.revenue_cents)},"
            f" cost {format_money(c.cost_cents)}"
        )
    for cl in g.clearances:
        decided = f", decided {cl.decided}" if cl.decided else ""
        typer.echo(
            f"clearance {cl.name}: {cl.level} {cl.status} (requested {cl.requested}{decided})"
        )
    for r in g.rivals[:10]:
        typer.echo(f"rival {r.name}: {r.awards} awards, {format_money(r.awarded_cents)}")


@app.command()
def negotiate(
    save: Annotated[str, typer.Option(help="Save slug")],
    kind: Annotated[
        str | None,
        typer.Option(help="M47 (58.1): open talks on a deal of this kind (acquisition, hire, ...)"),
    ] = None,
    params: Annotated[
        str, typer.Option(help='The deal as JSON, e.g. \'{"target_id": 4, "mode": "brand"}\'')
    ] = "{}",
    talks: Annotated[
        int | None, typer.Option("--id", help="Open talks' id (tst negotiate)")
    ] = None,
    offer: Annotated[int | None, typer.Option(help="A round's offer, in the term's unit")] = None,
    moves: Annotated[
        str, typer.Option(help="Template-mode moves, comma-separated (justify:0,anchor,appeal)")
    ] = "",
    finish: Annotated[
        str | None, typer.Option(help="accept (their offer) or skip (today's)")
    ] = None,
) -> None:
    """Negotiations by conversation (M47, formulas.md 58), headless and in template mode: list
    the save's talks, open talks on a deal, play a round of moves, or accept or skip."""
    import json

    from tst.conversations import service
    from tst.llm.offline import TemplateAdapter

    settings, data = _context()
    adapter = TemplateAdapter()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        if kind is not None:
            t = service.open_talks(path, data, kind, json.loads(params), adapter=adapter)
        elif talks is not None and finish in ("accept", "skip"):
            t = (service.accept if finish == "accept" else service.skip)(path, data, talks)
        elif talks is not None and offer is not None:
            picked = []
            for m in (x for x in moves.split(",") if x):
                name, _, fact = m.partition(":")
                picked.append({"kind": name, **({"fact": int(fact)} if fact else {})})
            t = service.play(path, data, talks, [offer], moves=picked, adapter=adapter)
        elif talks is not None:
            t = service.get(path, data, talks)
        else:
            for row in service.listing(path, data):
                typer.echo(
                    f"{row.id} {row.status} {row.view.subject} ({len(row.view.rounds)} rounds)"
                )
            return
    except (SimError, ValueError) as exc:
        raise _fail(getattr(exc, "message", str(exc))) from exc
    v = t.view
    typer.echo(f"{t.id} {v.subject}: {t.status}, {v.counterpart_name} ({v.relationship})")
    typer.echo(
        f"their offer {'; '.join(v.counter_shown)}; "
        f"their limit {'; '.join(r.shown for r in v.ranges)}"
    )
    for r in v.rounds:
        typer.echo(
            f"round {r.n}: {', '.join(r.offer_shown)} "
            f"[{', '.join(m.words for m in r.moves)}] -> {r.reason_words}"
        )
    if v.final_shown:
        typer.echo(f"final {'; '.join(v.final_shown)} (opened at {'; '.join(v.opening_shown)})")


@app.command()
def meet(
    save: Annotated[str, typer.Option(help="Save slug")],
    kind: Annotated[
        str | None,
        typer.Option(help="M48 (59): hold this month's board, call or investor_day"),
    ] = None,
    params: Annotated[
        str,
        typer.Option(
            help='An investor day\'s plan as JSON: \'{"plan_kind": "new_industry", ...}\''
        ),
    ] = "{}",
    meeting: Annotated[int | None, typer.Option("--id", help="A meeting's id (tst meet)")] = None,
    moves: Annotated[
        str, typer.Option(help="Template-mode moves for the current item (explain:0,commit)")
    ] = "",
    skip: Annotated[bool, typer.Option(help="Skip the meeting: today's outcome")] = False,
) -> None:
    """Board meetings, earnings calls and investor days (M48, formulas.md 59), headless and in
    template mode: list this month's meetings, hold one, answer the current item with moves, or
    skip."""
    import json

    from tst.conversations import meetings
    from tst.llm.offline import TemplateAdapter

    settings, data = _context()
    adapter = TemplateAdapter()
    try:
        path = repository.existing_save_path(settings.resolved_save_dir(), save)
        if kind is not None:
            t = meetings.open_meeting(path, data, kind, json.loads(params), adapter=adapter)
        elif meeting is not None and skip:
            t = meetings.skip(path, data, meeting)
        elif meeting is not None and moves:
            picked = []
            for m in (x for x in moves.split(",") if x):
                name, _, fact = m.partition(":")
                picked.append({"kind": name, **({"fact": int(fact)} if fact else {})})
            t = meetings.answer(path, data, meeting, moves=picked, adapter=adapter)
        elif meeting is not None:
            t = meetings.get(path, data, meeting)
        else:
            for slot in meetings.availability(path, data):
                typer.echo(f"{slot.kind}: {'due' if slot.available else slot.reason}")
            for row in meetings.listing(path, data):
                typer.echo(f"{row.id} {row.status} {row.view.subject}")
            return
    except (SimError, ValueError) as exc:
        raise _fail(getattr(exc, "message", str(exc))) from exc
    v = t.view
    typer.echo(f"{t.id} {v.subject}: {t.status} (credibility {v.credibility:.0f})")
    for a in v.answers:
        item = v.items[a.n]
        typer.echo(
            f"{item.title}: [{', '.join(m.words for m in a.moves)}] -> {a.reaction}"
            + (f"; committed to {a.commitment}" if a.commitment else "")
        )
    if v.next_item is not None:
        item = v.items[v.next_item]
        typer.echo(f"next: {v.speakers[item.speaker].name} asks: {item.question}")
        for i, f in enumerate(item.facts):
            typer.echo(f"  fact {i}: {f}")
        typer.echo(f"  moves: {', '.join(k for k, _ in v.moves if k != 'neutral')}")
    for e in v.effects:
        typer.echo(f"effect: {e.words}")
    for name, backs in v.votes:
        typer.echo(f"vote: {name} {'backs' if backs else 'does not back'} the plan")
