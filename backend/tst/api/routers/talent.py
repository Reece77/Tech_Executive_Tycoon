"""Talent routes (docs/formulas.md 69, M70): the Scouting, Shortlist, Universities and Training
screens read one view and act through one route. Everything shown is `tst.api.talent_views`'
(69.9)."""

from __future__ import annotations

from fastapi import APIRouter

from tst.api import talent_views
from tst.api.deps import DataDep, SettingsDep
from tst.api.routers.game import _founder_id, _path, _state
from tst.api.routers.saves import ERRORS
from tst.api.schemas.talent import TalentActionIn, TalentScreenOut
from tst.db import repository
from tst.sim.errors import InvalidActionError
from tst.sim.talent import actions as ta

router = APIRouter(prefix="/api/saves/{save_id}", tags=["talent"])


def _need[T](value: T | None, what: str) -> T:
    if value is None:
        raise InvalidActionError(f"{what} is needed")
    return value


def _action(founder: int, body: TalentActionIn) -> ta.TalentAction:
    pid = body.person_id
    match body.kind:
        case "assign_scout":
            return ta.AssignScout(
                founder,
                _need(body.scout_id, "a scout"),
                _need(body.region, "a region"),
                body.family,
            )
        case "end_scout":
            return ta.EndScout(founder, _need(body.scout_id, "a scout"))
        case "shortlist":
            return ta.Shortlist(founder, _need(pid, "a person"), body.on)
        case "dismiss_prospect":
            return ta.DismissProspect(founder, _need(pid, "a person"))
        case "watch":
            return ta.Watch(founder, _need(body.scout_id, "a scout"), _need(pid, "a person"))
        case "stop_watching":
            return ta.StopWatching(founder, _need(pid, "a person"))
        case "approach_prospect":
            return ta.ApproachProspect(founder, _need(pid, "a person"))
        case "sign_partnership":
            return ta.SignPartnership(
                founder, _need(body.university, "a university"), _need(body.partnership, "a kind")
            )
        case "end_partnership":
            return ta.EndPartnership(
                founder, _need(body.university, "a university"), _need(body.partnership, "a kind")
            )
        case "take_intern":
            return ta.TakeIntern(founder, _need(pid, "a person"))
        case "offer_place":
            return ta.OfferPlace(founder, _need(pid, "a person"))
        case "book_course":
            return ta.BookCourse(
                founder,
                _need(pid, "a person"),
                _need(body.family, "a family"),
                _need(body.level, "a level"),
            )
        case "set_training_budget":
            return ta.SetTrainingBudget(
                founder, _need(body.unit_id, "a unit"), _need(body.cents_year, "a budget")
            )
        case "build_training_centre":
            return ta.BuildTrainingCentre(
                founder, _need(body.region, "a region"), _need(body.places, "a size")
            )


@router.get("/talent", response_model=TalentScreenOut, responses=ERRORS, operation_id="getTalent")
def get_talent(save_id: str, settings: SettingsDep, data: DataDep) -> TalentScreenOut:
    """Scouts, the pool and reports, universities, interns, places, graduates, reputation and
    training (69.9)."""
    return talent_views.talent_out(_state(_path(settings, save_id)), data)


@router.post(
    "/talent/actions", response_model=TalentScreenOut, responses=ERRORS, operation_id="talentAction"
)
def talent_action(
    save_id: str, body: TalentActionIn, settings: SettingsDep, data: DataDep
) -> TalentScreenOut:
    """One talent action (69.1-69.7): the Talent screens' buttons."""
    path = _path(settings, save_id)
    founder = _founder_id(_state(path))
    result = repository.run_action(path, data, _action(founder, body))
    return talent_views.talent_out(result.new_state, data)
