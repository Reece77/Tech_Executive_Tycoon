"""FastAPI app. Thin: routers load a save, call the repository/sim, and return schemas."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from simcore.kernel.errors import SaveTooNewError
from sqlalchemy.exc import OperationalError

from tst.api.error_log import ErrorLogMiddleware
from tst.api.local_guard import local_guard
from tst.api.routers import (
    automation,
    campaign,
    careers,
    commodities,
    contracts,
    coo,
    desktop,
    editor,
    equipment,
    events,
    explain,
    exploration,
    fabs,
    facilities,
    family,
    finance,
    finserv,
    founder,
    game,
    geo,
    geopolitics,
    government,
    group,
    hardware,
    history,
    holiday,
    intelligence,
    investing,
    living,
    media,
    medical,
    meetings,
    meta,
    mining,
    mna,
    modes,
    mods,
    negotiations,
    onboarding,
    org,
    pharma,
    platforms,
    power,
    press,
    products,
    profile,
    public,
    refining,
    regulation,
    research,
    rivals,
    robotics,
    save_starts,
    saves,
    scaleup,
    scaleview,
    scenarios,
    search,
    space,
    talent,
    talks,
    telecom,
    tutorial,
    vehicles,
)
from tst.api.schemas.common import ErrorOut
from tst.config import get_settings
from tst.conversations.common import ConversationCallError, ConversationMovedError
from tst.db.custom_io import CustomScenarioMismatchError
from tst.db.repository import BUSY_MESSAGE, is_locked_error
from tst.db.saves import IronmanSaveError
from tst.sim.errors import (
    CriticalEventOpenError,
    CustomScenarioExistsError,
    EventError,
    EventsOpenError,
    GameOverError,
    InterviewRequired,
    NotFoundError,
    SaveBusyError,
    SaveExistsError,
    SaveNotFoundError,
    SimError,
    UpgradeNeededError,
)

ERROR_STATUS: dict[type[SimError], int] = {
    SaveNotFoundError: status.HTTP_404_NOT_FOUND,
    NotFoundError: status.HTTP_404_NOT_FOUND,
    SaveExistsError: status.HTTP_409_CONFLICT,
    InterviewRequired: status.HTTP_409_CONFLICT,  # ADR-0016
    GameOverError: status.HTTP_409_CONFLICT,  # ADR-0018
    SaveBusyError: status.HTTP_409_CONFLICT,  # M6 sub-task 0
    CriticalEventOpenError: status.HTTP_409_CONFLICT,  # M6: answer it first (ADR-0006)
    # (its subclass ReadOnlyError, M23r: every action is refused while a critical event is open)
    EventsOpenError: status.HTTP_409_CONFLICT,  # M10b: answer major events first (23.1)
    EventError: status.HTTP_409_CONFLICT,
    UpgradeNeededError: status.HTTP_409_CONFLICT,
    IronmanSaveError: status.HTTP_409_CONFLICT,  # M7b: no duplicate or restore
    CustomScenarioExistsError: status.HTTP_409_CONFLICT,  # M52: save as another name
    ConversationCallError: status.HTTP_503_SERVICE_UNAVAILABLE,  # M57r-B: nothing played
    ConversationMovedError: status.HTTP_409_CONFLICT,  # M57r-B: nothing stored
    CustomScenarioMismatchError: status.HTTP_409_CONFLICT,  # M57r-B: the save is not opened
    SaveTooNewError: status.HTTP_409_CONFLICT,  # M57r-B: made by a newer version
}
# Raised before anything is written: safe to send again (M8r; M57r-B's conversation errors)
RETRYABLE = frozenset({SaveBusyError.code, ConversationCallError.code, ConversationMovedError.code})


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    retryable = True if code in RETRYABLE else None
    return JSONResponse(
        status_code=status_code,
        content=ErrorOut(code=code, message=message, retryable=retryable).model_dump(
            exclude_none=True
        ),
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Tech Startup Tycoon", version="0.0.0")
    from tst.config import get_settings as _settings
    from tst.onboarding_cards import load_cards

    load_cards(_settings().data_dir)  # M65: the first-unlock cards fail at startup if invalid
    app.include_router(saves.router)
    app.include_router(save_starts.router)  # M71
    app.include_router(game.router)
    app.include_router(org.router)
    app.include_router(products.router)
    app.include_router(finance.router)
    app.include_router(rivals.router)
    app.include_router(intelligence.router)  # M62
    app.include_router(events.router)
    app.include_router(holiday.router)
    app.include_router(history.router)
    app.include_router(coo.router)
    app.include_router(scaleup.router)
    app.include_router(geo.router)  # M9
    app.include_router(facilities.router)  # M12a
    app.include_router(hardware.router)  # M12b
    app.include_router(research.router)  # M11
    app.include_router(public.router)  # M13
    app.include_router(mna.router)  # M14
    app.include_router(press.router)  # M14b
    app.include_router(modes.router)  # M15b
    app.include_router(founder.router)  # M24
    app.include_router(investing.router)  # M26
    app.include_router(group.router)  # M16
    app.include_router(commodities.router)  # M17
    app.include_router(exploration.router)  # M18
    app.include_router(refining.router)  # M20
    app.include_router(fabs.router)  # M21
    app.include_router(contracts.router)  # M23a
    app.include_router(geopolitics.router)  # M22
    app.include_router(mining.router)  # M19
    app.include_router(explain.router)  # M25
    app.include_router(profile.router)  # M25
    app.include_router(scenarios.router)  # M51
    app.include_router(editor.router)  # M52
    app.include_router(mods.router)  # M25
    app.include_router(onboarding.router)  # M29
    app.include_router(automation.router)  # M27a
    app.include_router(negotiations.router)  # M47
    app.include_router(meetings.router)  # M48
    app.include_router(talks.router)  # M49
    app.include_router(careers.router)  # M63
    app.include_router(talent.router)  # M70
    app.include_router(living.router)  # M28
    app.include_router(family.router)  # M36
    app.include_router(platforms.router)  # M31
    app.include_router(power.router)  # M32
    app.include_router(vehicles.router)  # M38
    app.include_router(campaign.router)  # M37
    app.include_router(robotics.router)  # M39
    app.include_router(space.router)  # M40
    app.include_router(telecom.router)  # M53
    app.include_router(scaleview.router)  # M78
    app.include_router(finserv.router)  # M54
    app.include_router(media.router)  # M55
    app.include_router(government.router)  # M44
    app.include_router(regulation.router)  # M34
    app.include_router(medical.router)  # M41
    app.include_router(pharma.router)  # M42
    app.include_router(equipment.router)  # M33
    app.include_router(events.settings_router)
    app.include_router(onboarding.settings_router)  # M29
    app.include_router(search.router)  # M64: global search
    app.include_router(tutorial.router)  # M65: the tutorial, first-unlock cards, help level
    app.include_router(meta.router)
    app.include_router(desktop.router)  # M58: health and the installed game's routes
    app.middleware("http")(desktop.update_guard)  # M58: no writes once an update's backup starts
    app.middleware("http")(local_guard)  # M57r-B: loopback Host, own Origin (outermost)

    @app.exception_handler(SimError)
    async def _sim_error(_request: Request, exc: SimError) -> JSONResponse:
        status_code = next(
            (code for cls, code in ERROR_STATUS.items() if isinstance(exc, cls)),
            status.HTTP_400_BAD_REQUEST,
        )
        if isinstance(exc, EventsOpenError):
            body = ErrorOut(
                code=exc.code,
                message=exc.message,
                event_ids=list(exc.event_ids),
                proposal_ids=list(exc.proposal_ids),
                pitch_ids=list(exc.pitch_ids),
            )
            return JSONResponse(status_code=status_code, content=body.model_dump())
        if isinstance(exc, CriticalEventOpenError):
            body = ErrorOut(code=exc.code, message=exc.message, event_id=exc.event_id)
            return JSONResponse(status_code=status_code, content=body.model_dump())
        return _error(status_code, exc.code, exc.message)

    @app.exception_handler(OperationalError)
    async def _locked(_request: Request, exc: OperationalError) -> JSONResponse:
        """Another process holds the save's write lock: busy, not a server error."""
        if is_locked_error(exc):
            return _error(status.HTTP_409_CONFLICT, SaveBusyError.code, BUSY_MESSAGE)
        raise exc

    @app.exception_handler(RequestValidationError)
    async def _invalid(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()
        )
        return _error(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_request", details)

    error_log = get_settings().error_log
    if error_log is not None:
        app.add_middleware(ErrorLogMiddleware, path=error_log)
    frontend = get_settings().frontend_dir
    if frontend is not None and (frontend / "index.html").is_file():
        serve_frontend(app, frontend)
    return app


def serve_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built front end beside the API (M29, 42.5): files from `dist`, and
    index.html for every other path so the router's deep links load. /api stays the API's."""
    root = dist.resolve()
    if (root / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def _page(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            return FileResponse(file)
        return FileResponse(root / "index.html")


app = create_app()
