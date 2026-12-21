"""M71 (review 12 item 17; playtest 7 bug 18): "Starting a custom game takes about 6 minutes
with only a spinner." A new game begun here builds in a background thread, reporting each world
month as it is played, and the screen polls it. The save is the one POST /api/saves makes (the
same `make_save`); only the waiting differs."""

from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from typing import Literal

from fastapi import APIRouter, status

from tst.api.deps import DataDep, SettingsDep
from tst.api.routers.saves import ERRORS, make_save
from tst.api.schemas.saves import CreateSaveIn, SaveOut, SaveStartOut
from tst.sim.calendar import format_turn
from tst.sim.errors import NotFoundError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/save-starts", tags=["saves"])
JOBS_KEPT = 20  # tunable-exempt: finished jobs remembered (a screen polls one at a time)


@dataclass
class _Job:
    id: str
    turn: int | None = None  # the month the world has reached
    done: int = 0
    total: int = 0
    status: Literal["running", "done", "failed"] = "running"
    save: SaveOut | None = None
    error: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


_JOBS: dict[str, _Job] = {}
_GUARD = threading.Lock()


def _out(job: _Job) -> SaveStartOut:
    with job.lock:
        label = None if job.turn is None else format_turn(job.turn)
        return SaveStartOut(
            job_id=job.id,
            status=job.status,
            months_done=job.done,
            months_total=job.total,
            month_label=label,
            save=job.save,
            error=job.error,
        )


@router.post(
    "",
    response_model=SaveStartOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=ERRORS,
    operation_id="startSave",
)
def start_save(body: CreateSaveIn, settings: SettingsDep, data: DataDep) -> SaveStartOut:
    """Begin a new game in the background; poll GET /api/save-starts/{job_id}."""
    job = _Job(uuid.uuid4().hex)

    def on_month(turn: int, done: int, total: int) -> None:
        with job.lock:
            job.turn, job.done, job.total = turn, done, total

    def run() -> None:
        try:
            save = make_save(body, settings, data, on_month)
            with job.lock:
                job.save, job.status = save, "done"
        except Exception as exc:  # the screen shows the reason; the app carries on
            log.info("New game %s failed: %s", body.name, exc)
            with job.lock:
                job.error, job.status = str(exc), "failed"

    with _GUARD:
        for key in list(_JOBS)[: max(0, len(_JOBS) - JOBS_KEPT)]:
            if _JOBS[key].status != "running":
                del _JOBS[key]
        _JOBS[job.id] = job
    threading.Thread(target=run, name=f"save-start-{job.id[:8]}", daemon=True).start()
    return _out(job)


@router.get("/{job_id}", response_model=SaveStartOut, responses=ERRORS, operation_id="getSaveStart")
def get_save_start(job_id: str) -> SaveStartOut:
    with _GUARD:
        job = _JOBS.get(job_id)
    if job is None:
        raise NotFoundError(f"no new game {job_id!r}")
    return _out(job)
