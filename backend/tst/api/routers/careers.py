"""People depth routes (docs/formulas.md 68, M63): a person's career page, the team's chemistry
and mentor pairs. Contract talks run through the negotiations routes (kind `contract`).
Everything shown is `tst.api.careers_views`' (68.10)."""

from __future__ import annotations

from fastapi import APIRouter

from tst.api import careers_views
from tst.api.deps import DataDep, SettingsDep
from tst.api.routers.game import _founder_id, _path, _state
from tst.api.routers.org import _org_act
from tst.api.routers.saves import ERRORS
from tst.api.schemas.careers import AssignMentorIn, CareerOut, ChemistryMoveOut, UnitChemistryOut
from tst.api.schemas.org import OrgActionOut
from tst.sim.errors import UnknownPersonError, UnknownUnitError
from tst.sim.people.mentoring import AssignMentor, EndMentoring

router = APIRouter(prefix="/api/saves/{save_id}", tags=["careers"])


@router.get(
    "/people/{person_id}/career",
    response_model=CareerOut,
    responses=ERRORS,
    operation_id="getCareer",
)
def get_career(save_id: str, person_id: int, settings: SettingsDep, data: DataDep) -> CareerOut:
    """Stated wishes, promises, mentor, morale reasons and the contract (68.10)."""
    state = _state(_path(settings, save_id))
    e = state.employment_of(person_id)
    if e is None or e.company_id != state.player.id:
        raise UnknownPersonError(f"no person {person_id} on your staff")
    return careers_views.career_out(state, person_id, data)


@router.get(
    "/org/chemistry",
    response_model=list[UnitChemistryOut],
    responses=ERRORS,
    operation_id="getChemistry",
)
def get_chemistry(save_id: str, settings: SettingsDep, data: DataDep) -> list[UnitChemistryOut]:
    """Each unit's chemistry as bands estimated from the labels you see (68.4, 68.10)."""
    return careers_views.chemistry_out(_state(_path(settings, save_id)), data)


@router.get(
    "/org/chemistry/move",
    response_model=ChemistryMoveOut,
    responses=ERRORS,
    operation_id="getChemistryMove",
)
def get_chemistry_move(
    save_id: str,
    person_id: int,
    settings: SettingsDep,
    data: DataDep,
    unit_id: int | None = None,
) -> ChemistryMoveOut:
    """What hiring or moving a person into a unit does to chemistry, from labels (71.5)."""
    state = _state(_path(settings, save_id))
    unit = state.unit(unit_id) if unit_id is not None else None
    if unit_id is not None and (unit is None or unit.company_id != state.player.id):
        raise UnknownUnitError(f"no unit {unit_id} in your company")
    e = state.employment_of(person_id)
    ours = e is not None and e.company_id == state.player.id
    if not ours and state.candidate(person_id) is None:
        raise UnknownPersonError(f"no person {person_id} on your staff or among your candidates")
    return careers_views.chemistry_move_out(state, person_id, unit_id, data)


@router.post(
    "/people/{person_id}/mentor",
    response_model=OrgActionOut,
    responses=ERRORS,
    operation_id="assignMentor",
)
def assign_mentor(
    save_id: str, person_id: int, body: AssignMentorIn, settings: SettingsDep, data: DataDep
) -> OrgActionOut:
    path = _path(settings, save_id)
    founder = _founder_id(_state(path))
    return _org_act(path, data, AssignMentor(founder, person_id, body.mentor_id))


@router.delete(
    "/people/{person_id}/mentor",
    response_model=OrgActionOut,
    responses=ERRORS,
    operation_id="endMentoring",
)
def end_mentoring(
    save_id: str, person_id: int, settings: SettingsDep, data: DataDep
) -> OrgActionOut:
    path = _path(settings, save_id)
    founder = _founder_id(_state(path))
    return _org_act(path, data, EndMentoring(founder, person_id))
