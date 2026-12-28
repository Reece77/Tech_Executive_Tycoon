"""Immediate actions (ADR-0014), taken by the player between turns or by delegates in
phase 2 (ADR-0015).

`apply_action` is pure: it takes the state and returns the new state, any ledger entries
and log items, all belonging to `state.turn`. Randomness inside a player action uses stream
`actions` keyed by the action's `seq` within the turn (ADR-0013); a delegate passes its own
generator (stream `delegate`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from typing import Any

import numpy as np

from tst.sim.actions.authority import (
    AnswerPitch,
    AnswerProposal,
    SetAuthority,
    SetPitchPolicy,
    close_proposal,
    pending_pitch,
    pending_proposal,
    proposal_action,
    set_authority,
    set_pitch_policy,
)
from tst.sim.actions.commodities import (
    SignCommodityContract,
    SignOfftake,
    sign_commodity_contract,
    sign_offtake,
)
from tst.sim.actions.events import ChooseEvent, choose_event
from tst.sim.actions.facilities import (
    BuildFacility,
    FacilityAction,
    SellCapacity,
    SellFacility,
    SignContract,
    StaffFacility,
    build_facility,
    sell_capacity,
    sell_facility,
    sign_contract,
    staff_facility,
)
from tst.sim.actions.family import (
    FAMILY_ACTION_TYPES,
    EducateChild,
    FamilyAction,
    FundTrust,
    GiftShares,
    GiveSharesToFoundation,
    NameSuccessor,
    OfferFamilyJob,
    RetireAdviser,
    SetFamilyTime,
    SetMentoring,
    apply_family,
)
from tst.sim.actions.finance import (
    AcceptBridge,
    AcceptTermSheet,
    FinanceAction,
    NameNominee,
    RaiseSafe,
    RepayLoan,
    StartRound,
    TakeLoan,
    apply_finance,
)
from tst.sim.actions.founder import (
    CreateFoundation,
    FounderAction,
    GiveToFoundation,
    SellFounderShares,
    SetLobbying,
    apply_founder,
)
from tst.sim.actions.geo import (
    CloseOffice,
    GeoAction,
    LaunchInRegion,
    LeaseOffice,
    SetMarketingSplit,
    SetRegionalPrice,
    SetUnitOffice,
    close_office,
    launch_in_region,
    lease_office,
    set_marketing_split,
    set_regional_price,
    set_unit_office,
)
from tst.sim.actions.hardware import (
    HardwareAction,
    SellPlantCapacity,
    SignManufacturingContract,
    SignWaferContract,
    sell_plant_capacity,
    sign_manufacturing_contract,
    sign_wafer_contract,
)
from tst.sim.actions.hiring import (
    CloseSearch,
    Draws,
    Fire,
    HiringAction,
    Interview,
    MakeOffer,
    OpenSearch,
    ReferenceCheck,
    WithdrawOffer,
    acting_company,
    check_candidate,
    close_search,
    fire,
    make_offer,
    open_search,
    withdraw_offer,
)
from tst.sim.actions.investing import (
    INVESTING_ACTION_TYPES,
    BackStartup,
    FormFamilyOffice,
    InvestingAction,
    JoinRound,
    MoveFamilyOffice,
    SetOfficeMandate,
    TradeShares,
    apply_investing,
)
from tst.sim.actions.mna import MNA_ACTION_TYPES, MnaAction, apply_mna
from tst.sim.actions.org import (
    ClosePlan,
    CreatePlan,
    CreateUnit,
    DissolveUnit,
    GiveRaise,
    MovePerson,
    MoveUnit,
    OrgAction,
    Promote,
    RenameUnit,
    Scout,
    SetLeader,
    SetPolicy,
    UpdatePlan,
    close_plan,
    create_plan,
    create_unit,
    dissolve_unit,
    give_raise,
    move_person,
    move_unit,
    promote,
    rename_unit,
    scout,
    set_leader,
    set_policy,
    update_plan,
)
from tst.sim.actions.press import MakePromise, PressAction, make_promise
from tst.sim.actions.products import (
    AddSegment,
    AssignUnit,
    CancelProduct,
    CreateProduct,
    LaunchProduct,
    ProductAction,
    ScoutSearch,
    SetMarketing,
    SetPrice,
    SunsetProduct,
    UnassignUnit,
    add_segment,
    assign_unit,
    cancel_product,
    create_product,
    launch_product,
    scout_search,
    set_marketing,
    set_price,
    sunset_product,
    unassign_unit,
)
from tst.sim.actions.public import (
    AppointCeo,
    Buyback,
    DeclareDividend,
    DismissCeo,
    HireBanks,
    OverrideCeo,
    PublicAction,
    SecondaryOffering,
    SetCeoAuthority,
    SetGuidance,
    apply_public,
    mark_overridden,
    override_target,
)
from tst.sim.actions.recruit import ReplaceLeaver, replace_leaver
from tst.sim.actions.research import (
    LicenseIn,
    LicenseOut,
    ResearchAction,
    SetProjectBudget,
    StartProject,
    StopProject,
    license_in,
    license_out,
    set_project_budget,
    start_project,
    stop_project,
)
from tst.sim.actions.scaleup import (
    AppointExecutive,
    RemoveExecutive,
    ScaleupAction,
    SetProductDivision,
    SetSharedServices,
    appoint_executive,
    remove_executive,
    set_product_division,
    set_shared_services,
)
from tst.sim.automation.actions import ACTION_TYPES as AUTOMATION_ACTION_TYPES
from tst.sim.automation.actions import (
    AcceptDeputies,
    AutomationAction,
    SetAreaOwner,
    SetAreaSettings,
    SetDeputy,
    SetHeadcountTarget,
    TakeBackArea,
    apply_automation,
    drop_seat_rows,
)
from tst.sim.contracts.termination import ACTION_TYPES as CONTRACT_ACTION_TYPES
from tst.sim.contracts.termination import TerminateContract, terminate
from tst.sim.data_models import Balance, GameData
from tst.sim.dynasty.lifetime import RetireFounder, retire_founder
from tst.sim.dynasty.mode import (
    ContinueDynasty,
    ContinueSandbox,
    EndCampaign,
    apply_mode_action,
    check_can_play,
)
from tst.sim.equipment.actions import ACTION_TYPES as EQUIPMENT_ACTION_TYPES
from tst.sim.equipment.actions import (
    EquipmentAction,
    OrderTools,
    PrepayOrder,
    SetLithoFunding,
    StartLitho,
    StopLitho,
    apply_equipment,
)
from tst.sim.errors import GameOverError, InvalidActionError
from tst.sim.exploration.pipeline import ACTION_TYPES as EXPLORATION_ACTION_TYPES
from tst.sim.exploration.pipeline import (
    ExplorationAction,
    OrderDrilling,
    RelinquishProject,
    RenewLicence,
    SellProject,
    StartDeskStudy,
    StartStage,
    TakeLicence,
    apply_exploration,
)
from tst.sim.fabs.actions import ACTION_TYPES as FAB_ACTION_TYPES
from tst.sim.fabs.actions import BuildFab, FabAction, UpgradeFab, apply_fab
from tst.sim.fabs.foundry import ACTION_TYPES as FOUNDRY_ACTION_TYPES
from tst.sim.fabs.foundry import SignFoundryContract
from tst.sim.fabs.foundry import sign as sign_foundry_contract
from tst.sim.finance.board_requests import ACTION_TYPES as BOARD_ACTION_TYPES
from tst.sim.finance.board_requests import AnswerBoardRequest, AskBoard, apply_board
from tst.sim.finserv.actions import ACTION_TYPES as FINSERV_ACTION_TYPES
from tst.sim.finserv.actions import (
    ApplyCharter,
    ApplyInsuranceLicence,
    BankCapital,
    FinservAction,
    InsurerCapital,
    LaunchNetwork,
    PartnerBank,
    SetBank,
    apply_finserv,
)
from tst.sim.fx.actions import ACTION_TYPES as FX_ACTION_TYPES
from tst.sim.fx.actions import BuyForward, FxAction, SetHedgeProgramme, apply_fx
from tst.sim.geo.cities import settle_home_cities
from tst.sim.geopolitics.actions import ACTION_TYPES as GEOPOLITICS_ACTION_TYPES
from tst.sim.geopolitics.actions import (
    GeopoliticsAction,
    LaunchVariant,
    RequestLicence,
    SetGreyRoute,
    TakeLocalPartner,
    apply_geopolitics,
)
from tst.sim.geopolitics.fabs import RequestToolLicence, request_tool_licence
from tst.sim.geopolitics.fabs import check_order as geo_check_order
from tst.sim.geopolitics.fabs import fab_country as geo_fab_country
from tst.sim.government.actions import ACTION_TYPES as GOVERNMENT_ACTION_TYPES
from tst.sim.government.actions import (
    GovernmentAction,
    PlaceBid,
    ProtestAward,
    RequestClearance,
    SponsorFacilityClearance,
    WithdrawBid,
    apply_government,
)
from tst.sim.group.actions import (
    AnswerGroupPitch,
    BuyOutMinorities,
    BuyStake,
    CarveOut,
    FormHolding,
    GroupAction,
    ReplaceSubsidiaryCeo,
    SellStake,
    SetMandate,
    SetTransferPrice,
    SpinOff,
    VentureInvest,
    apply_group,
)
from tst.sim.ledger import LedgerBalances, LedgerEntry
from tst.sim.log import LogItem
from tst.sim.media.actions import ACTION_TYPES as MEDIA_ACTION_TYPES
from tst.sim.media.actions import (
    CancelTitle,
    CutBudget,
    DivestRegion,
    GreenlightTitle,
    LicenseTitles,
    MediaAction,
    MoveRelease,
    OverruleLead,
    SetLiveService,
    SetMediaLine,
    SignLead,
    apply_media,
)
from tst.sim.medical.actions import ACTION_TYPES as MEDICAL_ACTION_TYPES
from tst.sim.medical.actions import (
    DesignDevice,
    MedicalAction,
    RequestCoverage,
    SetMedicalSupport,
    SetPlantQuality,
    StartStudy,
    SubmitDevice,
    apply_medical,
)
from tst.sim.meetings.actions import ACTION_TYPES as MEETING_ACTION_TYPES
from tst.sim.meetings.actions import MeetingOutcome, apply_meeting
from tst.sim.mining.actions import ACTION_TYPES as MINING_ACTION_TYPES
from tst.sim.mining.actions import (
    AnswerRivalBid,
    BuildMine,
    CareMaintenance,
    CloseMine,
    FoundSubsidiary,
    MiningAction,
    SetMineSafety,
    SetMineSales,
    SignMineSale,
    StaffMine,
    TransferAsset,
    apply_mining,
)
from tst.sim.mna.antitrust import AcceptRemedy
from tst.sim.mna.deals import AbandonDeal, BidForCompany, SetDealMode, StartDiligence
from tst.sim.mna.integration import SetDirective
from tst.sim.modes.serial import FoundAgain, Retire, found_again, retire
from tst.sim.negotiation.actions import ACTION_TYPES as NEGOTIATION_ACTION_TYPES
from tst.sim.negotiation.actions import (
    AgreeAcquisition,
    AgreeContractValue,
    AgreeRetention,
    AgreeSettlement,
    NegotiationAction,
    WalkAway,
    agree_acquisition,
    apply_negotiation,
)
from tst.sim.org import ceo_rules
from tst.sim.org.models import Proposal
from tst.sim.people.contracts import ACTION_TYPES as CAREER_CONTRACT_TYPES
from tst.sim.people.contracts import AgreeContract, apply_contract
from tst.sim.people.mentoring import ACTION_TYPES as MENTORING_ACTION_TYPES
from tst.sim.people.mentoring import AssignMentor, EndMentoring, apply_mentoring
from tst.sim.pharma.actions import ACTION_TYPES as PHARMA_ACTION_TYPES
from tst.sim.pharma.actions import PharmaAction, apply_pharma
from tst.sim.platforms.actions import ACTION_TYPES as PLATFORM_ACTION_TYPES
from tst.sim.platforms.actions import (
    AdoptStandard,
    ComplyListing,
    CreateDeveloperPlatform,
    OpenSourceProduct,
    PlatformAction,
    SetDevicePlatform,
    SetPlatformRules,
    SetSteering,
    apply_platforms,
)
from tst.sim.power.actions import ACTION_TYPES as POWER_ACTION_TYPES
from tst.sim.power.actions import BuildPlant, PowerAction, SignPpa, apply_power
from tst.sim.refining.actions import ACTION_TYPES as REFINING_ACTION_TYPES
from tst.sim.refining.actions import (
    BuildRefinery,
    RefiningAction,
    SignRefiningDeal,
    apply_refining,
)
from tst.sim.regulation.actions import ACTION_TYPES as REGULATION_ACTION_TYPES
from tst.sim.regulation.actions import (
    AnswerOrder,
    ComplyDuties,
    RegulationAction,
    apply_regulation,
)
from tst.sim.rng import RngFactory
from tst.sim.robotics.actions import ACTION_TYPES as ROBOTICS_ACTION_TYPES
from tst.sim.robotics.actions import (
    AddRobotaxis,
    BuildDepot,
    CloseZone,
    InstallRobots,
    OpenZone,
    RoboticsAction,
    SetHumanoidSpec,
    SetRidePrice,
    apply_robotics,
)
from tst.sim.scaleview.units import ACTION_TYPES as UNIT_ACTION_TYPES
from tst.sim.scaleview.units import SellBankStake, SellUnit, UnitAction, UnitDividend, apply_units
from tst.sim.space.actions import ACTION_TYPES as SPACE_ACTION_TYPES
from tst.sim.space.actions import (
    ApplyLicence,
    PlanConstellation,
    SetConstellationPlan,
    SetD2dPartner,
    SetLaunchSpec,
    SetTerminalPrice,
    SpaceAction,
    apply_space,
)
from tst.sim.state import GameState
from tst.sim.talent.actions import TALENT_TYPES as TALENT_SCOUT_TYPES
from tst.sim.talent.actions import (
    ApproachProspect,
    AssignScout,
    BookCourse,
    BuildTrainingCentre,
    DismissProspect,
    EndPartnership,
    EndScout,
    OfferPlace,
    SetTrainingBudget,
    Shortlist,
    SignPartnership,
    StopWatching,
    TakeIntern,
    TalentAction,
    Watch,
    apply_scouting,
)
from tst.sim.talks.actions import ACTION_TYPES as TALK_ACTION_TYPES
from tst.sim.talks.actions import TalkOutcome, apply_talk
from tst.sim.telecom.actions import ACTION_TYPES as TELECOM_ACTION_TYPES
from tst.sim.telecom.actions import (
    AddRadios,
    BidSpectrum,
    BuildCable,
    BuildFibre,
    BuildTowers,
    EndMvno,
    LeaseCitySpectrum,
    ReplaceRadios,
    SetTelecomLine,
    StartMvno,
    TelecomAction,
    apply_telecom,
)
from tst.sim.vehicles.actions import ACTION_TYPES as VEHICLE_ACTION_TYPES
from tst.sim.vehicles.actions import (
    BuildCellPlant,
    BuildChargingNetwork,
    SetChargingAccess,
    SetVehicleSpec,
    VehicleAction,
    apply_vehicles,
)
from tst.sim.wages import dated

type Action = (
    HiringAction
    | OrgAction
    | ProductAction
    | FinanceAction
    | ChooseEvent
    | ScaleupAction
    | SetAuthority
    | AnswerProposal
    | AnswerPitch
    | SetPitchPolicy
    | GeoAction
    | FacilityAction
    | ResearchAction
    | HardwareAction
    | SignCommodityContract  # M17
    | SignOfftake
    | PublicAction
    | MnaAction  # M14
    | FoundAgain  # M15b addendum 10
    | Retire
    | ContinueDynasty  # M37 (52.1)
    | ContinueSandbox  # M52 (66.3)
    | RetireFounder  # M37 (52.4)
    | EndCampaign
    | PressAction
    | ReplaceLeaver
    | FounderAction  # M24
    | InvestingAction  # M26
    | GroupAction  # M16
    | ExplorationAction  # M18
    | RefiningAction  # M20
    | FabAction  # M21
    | SignFoundryContract  # M23a
    | TerminateContract  # M23a
    | GeopoliticsAction  # M22
    | RequestToolLicence  # M22
    | MiningAction  # M19
    | AutomationAction  # M27a
    | FamilyAction  # M36
    | PlatformAction  # M31
    | PowerAction  # M32
    | RegulationAction  # M34
    | EquipmentAction  # M33
    | VehicleAction  # M38
    | MedicalAction  # M41
    | RoboticsAction  # M39
    | PharmaAction  # M42
    | SpaceAction  # M40
    | TelecomAction  # M53
    | UnitAction  # M78 (72.5)
    | FxAction  # M54 (64.4)
    | FinservAction  # M54 (64.1-64.3)
    | MediaAction  # M55
    | GovernmentAction  # M44
    | NegotiationAction  # M47
    | AgreeAcquisition  # M67r-B (review 11 item 19)
    | MeetingOutcome  # M48
    | TalkOutcome  # M49
    | AssignMentor  # M63
    | EndMentoring  # M63
    | AgreeContract  # M63 (68.6)
    | TalentAction  # M70 (69)
    | AnswerBoardRequest  # M77 (71.3)
    | AskBoard  # M77 (71.3)
)

ACTION_TYPES: dict[str, type[Any]] = {
    **INVESTING_ACTION_TYPES,  # M26 (37)
    **EXPLORATION_ACTION_TYPES,  # M18 (34.2)
    **REFINING_ACTION_TYPES,  # M20 (36.1)
    **FAB_ACTION_TYPES,  # M21 (38.2)
    **FOUNDRY_ACTION_TYPES,  # M23a
    **CONTRACT_ACTION_TYPES,  # M23a
    **GEOPOLITICS_ACTION_TYPES,  # M22 (39.3)
    **AUTOMATION_ACTION_TYPES,  # M27a (40)
    **FAMILY_ACTION_TYPES,  # M36 (45)
    "request_tool_licence": RequestToolLicence,  # M22 (39.3, the M21 merge)
    **MINING_ACTION_TYPES,  # M19 (35.1-35.3)
    **PLATFORM_ACTION_TYPES,  # M31 (44)
    **POWER_ACTION_TYPES,  # M32 (46)
    **REGULATION_ACTION_TYPES,  # M34 (48)
    **EQUIPMENT_ACTION_TYPES,  # M33 (47)
    **VEHICLE_ACTION_TYPES,  # M38 (49)
    **MEDICAL_ACTION_TYPES,  # M41 (50)
    **ROBOTICS_ACTION_TYPES,  # M39 (53)
    **PHARMA_ACTION_TYPES,  # M42 (55)
    **SPACE_ACTION_TYPES,  # M40 (56)
    **TELECOM_ACTION_TYPES,  # M53 (62)
    **UNIT_ACTION_TYPES,  # M78 (72.5)
    **FX_ACTION_TYPES,  # M54 (64.4)
    **FINSERV_ACTION_TYPES,  # M54 (64.1-64.3)
    **MEDIA_ACTION_TYPES,  # M55 (65)
    **GOVERNMENT_ACTION_TYPES,  # M44 (57)
    **NEGOTIATION_ACTION_TYPES,  # M47 (58.4)
    **MEETING_ACTION_TYPES,  # M48 (59)
    **TALK_ACTION_TYPES,  # M49 (61)
    **MENTORING_ACTION_TYPES,  # M63 (68.4)
    **CAREER_CONTRACT_TYPES,  # M63 (68.6)
    **BOARD_ACTION_TYPES,  # M77 (71.3)
    **TALENT_SCOUT_TYPES,  # M70 (69.1-69.3)
    "form_holding": FormHolding,  # M16 (31.2-31.7)
    "set_mandate": SetMandate,
    "replace_subsidiary_ceo": ReplaceSubsidiaryCeo,
    "answer_group_pitch": AnswerGroupPitch,
    "sell_stake": SellStake,
    "buy_out_minorities": BuyOutMinorities,
    "carve_out": CarveOut,
    "spin_off": SpinOff,
    "buy_stake": BuyStake,
    "venture_invest": VentureInvest,
    "set_transfer_price": SetTransferPrice,
    "sell_founder_shares": SellFounderShares,  # M24 (32.2-32.5)
    "create_foundation": CreateFoundation,
    "give_to_foundation": GiveToFoundation,
    "set_lobbying": SetLobbying,
    "make_promise": MakePromise,  # M14b
    "replace_leaver": ReplaceLeaver,
    "hire_banks": HireBanks,  # M13
    "set_guidance": SetGuidance,
    "buyback": Buyback,
    "declare_dividend": DeclareDividend,
    "secondary_offering": SecondaryOffering,
    "appoint_ceo": AppointCeo,
    "set_ceo_authority": SetCeoAuthority,
    "dismiss_ceo": DismissCeo,
    "override_ceo": OverrideCeo,
    "open_search": OpenSearch,
    "close_search": CloseSearch,
    "interview": Interview,
    "reference_check": ReferenceCheck,
    "make_offer": MakeOffer,
    "withdraw_offer": WithdrawOffer,
    "fire": Fire,
    "create_unit": CreateUnit,
    "dissolve_unit": DissolveUnit,
    "move_unit": MoveUnit,
    "rename_unit": RenameUnit,
    "set_leader": SetLeader,
    "move_person": MovePerson,
    "set_policy": SetPolicy,
    "give_raise": GiveRaise,
    "promote": Promote,
    "create_plan": CreatePlan,
    "update_plan": UpdatePlan,
    "close_plan": ClosePlan,
    "scout": Scout,
    "create_product": CreateProduct,
    "set_price": SetPrice,
    "add_segment": AddSegment,
    "assign_unit": AssignUnit,
    "unassign_unit": UnassignUnit,
    "set_marketing": SetMarketing,
    "launch_product": LaunchProduct,
    "sunset_product": SunsetProduct,
    "cancel_product": CancelProduct,
    "scout_search": ScoutSearch,
    "raise_safe": RaiseSafe,
    "start_round": StartRound,
    "accept_term_sheet": AcceptTermSheet,
    "accept_bridge": AcceptBridge,
    "name_nominee": NameNominee,
    "take_loan": TakeLoan,  # M10
    "repay_loan": RepayLoan,
    "choose_event": ChooseEvent,
    "set_product_division": SetProductDivision,  # M8
    "set_shared_services": SetSharedServices,
    "appoint_executive": AppointExecutive,
    "remove_executive": RemoveExecutive,
    "lease_office": LeaseOffice,  # M9
    "close_office": CloseOffice,
    "set_unit_office": SetUnitOffice,
    "launch_in_region": LaunchInRegion,
    "set_regional_price": SetRegionalPrice,
    "set_marketing_split": SetMarketingSplit,
    "set_authority": SetAuthority,
    "answer_proposal": AnswerProposal,
    "answer_pitch": AnswerPitch,  # M13b
    "set_pitch_policy": SetPitchPolicy,
    "build_facility": BuildFacility,  # M12a
    "sell_facility": SellFacility,
    "staff_facility": StaffFacility,
    "sign_contract": SignContract,
    "sell_capacity": SellCapacity,
    "sign_manufacturing_contract": SignManufacturingContract,  # M12b
    "sign_wafer_contract": SignWaferContract,
    "sell_plant_capacity": SellPlantCapacity,
    "sign_commodity_contract": SignCommodityContract,  # M17
    "sign_offtake": SignOfftake,
    "start_project": StartProject,  # M11
    "stop_project": StopProject,
    "set_project_budget": SetProjectBudget,
    "license_in": LicenseIn,
    "license_out": LicenseOut,
    **MNA_ACTION_TYPES,  # M14
    "found_again": FoundAgain,  # M15b addendum 10
    "retire": Retire,
    "continue_dynasty": ContinueDynasty,  # M37 (52.1)
    "continue_sandbox": ContinueSandbox,  # M52 (66.3)
    "end_campaign": EndCampaign,
    "retire_founder": RetireFounder,
}

__all__ = [
    "ACTION_TYPES",
    "AcceptBridge",
    "AcceptTermSheet",
    "Action",
    "ActionResult",
    "AddSegment",
    "AdoptStandard",
    "AnswerGroupPitch",
    "AnswerOrder",
    "AnswerPitch",
    "AnswerProposal",
    "AppointCeo",
    "AppointExecutive",
    "AssignUnit",
    "BackStartup",
    "BuildFab",
    "BuildFacility",
    "BuildPlant",
    "BuildRefinery",
    "BuyOutMinorities",
    "BuyStake",
    "Buyback",
    "CancelProduct",
    "CarveOut",
    "ChooseEvent",
    "CloseOffice",
    "ClosePlan",
    "CloseSearch",
    "ComplyDuties",
    "ComplyListing",
    "CreateDeveloperPlatform",
    "CreateFoundation",
    "CreatePlan",
    "CreateProduct",
    "CreateUnit",
    "DeclareDividend",
    "DismissCeo",
    "DissolveUnit",
    "Draws",
    "Fire",
    "FormFamilyOffice",
    "FormHolding",
    "GiveRaise",
    "GiveToFoundation",
    "HireBanks",
    "Interview",
    "JoinRound",
    "LaunchInRegion",
    "LaunchProduct",
    "LaunchVariant",
    "LeaseOffice",
    "LicenseIn",
    "LicenseOut",
    "MakeOffer",
    "MakePromise",
    "MoveFamilyOffice",
    "MovePerson",
    "MoveUnit",
    "NameNominee",
    "OpenSearch",
    "OpenSourceProduct",
    "OrderTools",
    "OverrideCeo",
    "PrepayOrder",
    "Promote",
    "RaiseSafe",
    "ReferenceCheck",
    "RemoveExecutive",
    "RenameUnit",
    "RepayLoan",
    "ReplaceLeaver",
    "ReplaceSubsidiaryCeo",
    "RequestLicence",
    "Scout",
    "ScoutSearch",
    "SecondaryOffering",
    "SellCapacity",
    "SellFacility",
    "SellFounderShares",
    "SellPlantCapacity",
    "SellStake",
    "SetAuthority",
    "SetCeoAuthority",
    "SetDevicePlatform",
    "SetGreyRoute",
    "SetGuidance",
    "SetLeader",
    "SetLithoFunding",
    "SetLobbying",
    "SetMandate",
    "SetMarketing",
    "SetMarketingSplit",
    "SetOfficeMandate",
    "SetPlatformRules",
    "SetPolicy",
    "SetPrice",
    "SetProductDivision",
    "SetProjectBudget",
    "SetRegionalPrice",
    "SetSharedServices",
    "SetSteering",
    "SetTransferPrice",
    "SetUnitOffice",
    "SignCommodityContract",
    "SignContract",
    "SignManufacturingContract",
    "SignOfftake",
    "SignPpa",
    "SignRefiningDeal",
    "SignWaferContract",
    "SpinOff",
    "StaffFacility",
    "StartLitho",
    "StartProject",
    "StartRound",
    "StopLitho",
    "StopProject",
    "SunsetProduct",
    "TakeLoan",
    "TakeLocalPartner",
    "TradeShares",
    "UnassignUnit",
    "UpdatePlan",
    "UpgradeFab",
    "VentureInvest",
    "WithdrawOffer",
    "action_from_payload",
    "action_payload",
    "apply_action",
]


def geo_fab_check(
    state: GameState, action: BuildFab | UpgradeFab, balance: Balance, data: GameData
) -> None:
    """M22 (39.3): a fab order whose tools the export controls forbid is refused."""
    if data.nodes is None or data.countries is None:
        return
    from tst.sim.actions.hiring import acting_company
    from tst.sim.fabs.actions import upgrade_quote
    from tst.sim.geopolitics.world import facility_country

    company = acting_company(state, action.actor_id)
    if isinstance(action, BuildFab):
        if action.company_id is not None:  # M23a: built for a group company, its licences
            company = action.company_id
        country = action.country or geo_fab_country(state, action.region, action.city, data)
        geo_check_order(state, company, country, action.node, action.duv, balance, data)
        return
    from tst.sim.group.assets import managed_facility

    # M23r (finding 2): a group fab's conversion is checked against its owner's licences
    facility = managed_facility(state, action.actor_id, action.facility_id, company)
    company = facility.company_id
    uq = upgrade_quote(state, company, action.facility_id, balance, data)
    if uq.new is None:
        return
    country = facility_country(state, facility, data)
    geo_check_order(state, company, country, uq.new, False, balance, data)


@dataclass(frozen=True, slots=True)
class ActionResult:
    new_state: GameState
    ledger_entries: tuple[LedgerEntry, ...]
    log_items: tuple[LogItem, ...]


def apply_action(
    state: GameState,
    action: Action,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    ledger_balances: LedgerBalances,
    *,
    seq: int,
    draws: Draws | None = None,
) -> ActionResult:
    """Apply one action. Raises a domain error, changing nothing, if it is not allowed.

    `draws` makes the generator for any randomness inside the action; by default it is
    stream `actions` keyed by `seq` (player actions).
    """
    data = dated(data, balance, state.turn)  # M72: the year's salary bands (tst/sim/wages.py)
    if isinstance(action, Retire):  # M15b addendum 10: the choices after an exit
        return ActionResult(retire(state), (), ())
    if isinstance(action, FoundAgain):
        new, entries, logs = found_again(
            state, action.company_name, action.keep_cents, rng, balance, data
        )
        return ActionResult(new, entries, logs)
    if isinstance(action, ContinueDynasty | EndCampaign | ContinueSandbox):  # M37, M52
        return ActionResult(apply_mode_action(state, action, balance), (), ())
    if state.ended:
        raise GameOverError(f"the game is over ({state.save_meta.game_state.replace('_', ' ')})")
    check_can_play(state, balance)  # M37 (52.1): at the standard end only the choice
    if state.mode is not None and state.mode.challenges:  # M51 (63.2): the game's rules
        from tst.sim.modes.challenges import check as check_challenges

        check_challenges(state, action, data)
    if isinstance(action, RetireFounder):  # M37 (52.4): dynasty years, no family
        return ActionResult(retire_founder(state, balance), (), ())
    if draws is None:
        turn = state.turn

        def draws() -> np.random.Generator:
            return rng.stream(turn, "actions", seq)

    if isinstance(action, AnswerProposal):  # 24.1 (M10c): the proposed action, as the actor
        company = acting_company(state, action.actor_id)
        proposal = pending_proposal(state, company, action.proposal_id)
        if not action.approve:
            return ActionResult(close_proposal(state, proposal, "declined"), (), ())
        inner = apply_action(
            state,
            auto_proposal_action(  # M27a (40.2): an owner's; M27b: a subsidiary's own staff
                proposal, proposal_actor(state, proposal, action.actor_id)
            )
            if proposal.kind == "auto"
            else proposal_action(proposal, action.actor_id),  # type: ignore[arg-type]
            rng,
            balance,
            data,
            ledger_balances,
            seq=seq,
            draws=draws,
        )
        closed = close_proposal(inner.new_state, proposal, "approved")
        return ActionResult(closed, inner.ledger_entries, inner.log_items)
    if isinstance(action, AnswerPitch):  # 27.1 (M13b): the move, as the executive
        from tst.sim.org import pitches
        from tst.sim.org.delegates import delegate_draws

        company = acting_company(state, action.actor_id)
        pitch = pending_pitch(state, company, action.pitch_id)
        if action.answer != "approve":
            closed = pitches.close(
                state, pitch, "declined" if action.answer == "decline" else "modified", balance
            )
            return ActionResult(closed, (), ())
        turn, holder = state.turn, pitch.person_id
        base = pitches.ANSWER_KEY + seq * pitches.ANSWER_STEPS

        def step(n: int) -> Callable[[], np.random.Generator]:
            return lambda: delegate_draws(rng, turn, holder, base + n)  # the executive acts

        approved = pitches.approve(
            state, pitch, action.actor_id, rng, balance, data, ledger_balances, step
        )
        return ActionResult(approved.state, tuple(approved.entries), tuple(approved.logs))
    if isinstance(action, OverrideCeo):  # 25.6 (M13): the decision's undo, as the Chair
        _, undo = override_target(state, action.actor_id, action.decision_id, balance)
        before = state.person_state(action.actor_id).energy
        inner = apply_action(
            state,
            ceo_rules.undo_action(undo, action.actor_id),
            rng,
            balance,
            data,
            ledger_balances,
            seq=seq,
            draws=draws,
        )
        done = mark_overridden(
            inner.new_state, action.decision_id, action.actor_id, before, balance
        )
        return ActionResult(done, inner.ledger_entries, inner.log_items)
    match action:
        case OpenSearch():
            out = open_search(state, action, balance, data, ledger_balances)
        case CloseSearch():
            out = close_search(state, action)
        case Interview():
            out = check_candidate(
                state, action.actor_id, action.candidate_id, "interview", draws, balance, data
            )
        case ReferenceCheck():
            out = check_candidate(
                state,
                action.actor_id,
                action.candidate_id,
                "reference_check",
                draws,
                balance,
                data,
            )
        case MakeOffer():
            out = make_offer(state, action, balance, data)
        case WithdrawOffer():
            out = withdraw_offer(state, action)
        case Fire():
            out = fire(state, action, balance, data)
        case CreateUnit():
            out = create_unit(state, action, balance)
        case DissolveUnit():
            out = dissolve_unit(state, action, balance)
        case MoveUnit():
            out = move_unit(state, action, balance)
        case RenameUnit():
            out = rename_unit(state, action)
        case SetLeader():
            out = set_leader(state, action, balance)
        case MovePerson():
            out = move_person(state, action, balance)
        case SetPolicy():
            out = set_policy(state, action, balance)
        case GiveRaise():
            out = give_raise(state, action, balance, data)
        case Promote():
            out = promote(state, action, balance, data)
        case CreatePlan():
            out = create_plan(state, action, balance, data)
        case UpdatePlan():
            out = update_plan(state, action, balance, data)
        case ClosePlan():
            out = close_plan(state, action)
        case Scout():
            out = scout(state, action, balance, data)
        case CreateProduct():
            out = create_product(state, action, balance, data)
        case SetPrice():
            out = set_price(state, action, balance)
        case AddSegment():
            out = add_segment(state, action, balance, data)
        case AssignUnit():
            out = assign_unit(state, action, balance)
        case UnassignUnit():
            out = unassign_unit(state, action, balance)
        case SetMarketing():
            out = set_marketing(state, action, balance)
        case LaunchProduct():
            out = launch_product(state, action, balance, data)
        case SunsetProduct():
            out = sunset_product(state, action, balance)
        case CancelProduct():
            out = cancel_product(state, action, balance)
        case ScoutSearch():
            out = scout_search(state, action, balance, data)
        case (
            RaiseSafe()
            | StartRound()
            | AcceptTermSheet()
            | AcceptBridge()
            | NameNominee()
            | TakeLoan()
            | RepayLoan()
        ):
            out = apply_finance(state, action, balance, data, ledger_balances)
        case ChooseEvent():
            out = choose_event(state, action, balance, data, ledger_balances)
        case MakePromise():  # M14b (29.2)
            out = make_promise(state, action, balance, data)
        case (
            SetFamilyTime()
            | EducateChild()
            | SetMentoring()
            | OfferFamilyJob()
            | NameSuccessor()
            | GiftShares()
            | FundTrust()
            | GiveSharesToFoundation()
            | RetireAdviser()
        ):  # M36 (45)
            out = apply_family(state, action, rng, ledger_balances, balance, data)
        case SellFounderShares() | CreateFoundation() | GiveToFoundation() | SetLobbying():
            out = apply_founder(state, action, balance, data)  # M24 (32)
        case (
            JoinRound()
            | BackStartup()
            | TradeShares()
            | FormFamilyOffice()
            | MoveFamilyOffice()
            | SetOfficeMandate()
        ):  # M26 (37)
            out = apply_investing(state, action, rng, draws, ledger_balances, balance, data)
        case (
            FormHolding()
            | SetMandate()
            | ReplaceSubsidiaryCeo()
            | AnswerGroupPitch()
            | SellStake()
            | BuyOutMinorities()
            | CarveOut()
            | SpinOff()
            | BuyStake()
            | VentureInvest()
            | SetTransferPrice()
        ):  # M16 (31)
            out = apply_group(state, action, rng, ledger_balances, balance, data)
        case (
            StartDeskStudy()
            | TakeLicence()
            | RenewLicence()
            | StartStage()
            | OrderDrilling()
            | SellProject()
            | RelinquishProject()
        ):  # M18 (34.2)
            out = apply_exploration(state, action, rng, ledger_balances, balance, data)
        case BuildRefinery() | SignRefiningDeal():  # M20 (36.1)
            out = apply_refining(state, action, ledger_balances, balance, data)
        case BuildFab() | UpgradeFab():  # M21 (38.2); M22 (39.3): export controls on tools
            geo_fab_check(state, action, balance, data)
            out = apply_fab(state, action, ledger_balances, balance, data)
        case SignFoundryContract():  # M23a
            out = sign_foundry_contract(state, action, balance, data)
        case TerminateContract():  # M23a
            out = terminate(state, action, ledger_balances, balance, data)
        case RequestToolLicence():  # M22 (39.3)
            out = request_tool_licence(state, action, balance, data)
        case RequestLicence() | SetGreyRoute() | LaunchVariant() | TakeLocalPartner():  # M22
            out = apply_geopolitics(state, action, balance, data)
        case (
            FoundSubsidiary()
            | TransferAsset()
            | BuildMine()
            | SetMineSales()
            | StaffMine()
            | SetMineSafety()
            | SignMineSale()
            | CareMaintenance()
            | CloseMine()
            | AnswerRivalBid()
        ):  # M19 (35)
            out = apply_mining(state, action, rng, ledger_balances, balance, data)
        case (
            SetDevicePlatform()
            | SetPlatformRules()
            | CreateDeveloperPlatform()
            | OpenSourceProduct()
            | SetSteering()
            | ComplyListing()
            | AdoptStandard()
        ):  # M31 (44)
            out = apply_platforms(state, action, balance, data)
        case BuildPlant() | SignPpa():  # M32 (46.2)
            out = apply_power(state, action, ledger_balances, balance, data)
        case SetVehicleSpec() | BuildCellPlant() | BuildChargingNetwork() | SetChargingAccess():
            out = apply_vehicles(state, action, ledger_balances, balance, data)  # M38 (49)
        case (
            InstallRobots()
            | SetHumanoidSpec()
            | OpenZone()
            | AddRobotaxis()
            | BuildDepot()
            | SetRidePrice()
            | CloseZone()
        ):
            out = apply_robotics(state, action, ledger_balances, balance, data)  # M39 (53)
        case (
            SetLaunchSpec()
            | PlanConstellation()
            | SetConstellationPlan()
            | ApplyLicence()
            | SetTerminalPrice()
            | SetD2dPartner()
        ):
            out = apply_space(state, action, ledger_balances, balance, data)  # M40 (56)
        case (
            BuildTowers()
            | AddRadios()
            | BuildFibre()
            | BuildCable()
            | BidSpectrum()
            | ReplaceRadios()
            | SetTelecomLine()
            | StartMvno()
            | EndMvno()
            | LeaseCitySpectrum()
        ):
            out = apply_telecom(state, action, ledger_balances, balance, data)  # M53 (62)
        case UnitDividend() | SellBankStake() | SellUnit():
            out = apply_units(state, action, ledger_balances, balance, data)  # M78 (72.5)
        case BuyForward() | SetHedgeProgramme():
            out = apply_fx(state, action, balance, data)  # M54 (64.4)
        case (
            ApplyCharter()
            | PartnerBank()
            | SetBank()
            | BankCapital()
            | LaunchNetwork()
            | ApplyInsuranceLicence()
            | InsurerCapital()
        ):
            out = apply_finserv(state, action, ledger_balances, balance, data)  # M54 (64.1-64.3)
        case (
            GreenlightTitle()
            | CancelTitle()
            | OverruleLead()
            | CutBudget()
            | MoveRelease()
            | SignLead()
            | LicenseTitles()
            | SetMediaLine()
            | SetLiveService()
            | DivestRegion()
        ):
            out = apply_media(state, action, rng, ledger_balances, balance, data)  # M55 (65)
        case (
            PlaceBid()
            | WithdrawBid()
            | ProtestAward()
            | RequestClearance()
            | SponsorFacilityClearance()
        ):
            out = apply_government(state, action, rng, ledger_balances, balance, data)  # M44 (57)
        case AgreeRetention() | AgreeContractValue() | AgreeSettlement() | WalkAway():  # M47
            out = apply_negotiation(state, action, balance, data, ledger_balances)
        case AgreeAcquisition():  # M67r-B: an acquisition agreed in talks
            out = agree_acquisition(state, action, rng, balance, data, ledger_balances)
        case MeetingOutcome():  # M48 (59)
            out = apply_meeting(state, action, balance, data)
        case TalkOutcome():  # M49 (61)
            out = apply_talk(state, action, rng, balance, data)
        case AssignMentor() | EndMentoring():  # M63 (68.4)
            out = apply_mentoring(state, action, balance, data)
        case AgreeContract():  # M63 (68.6)
            out = apply_contract(state, action, balance, data)
        case AnswerBoardRequest() | AskBoard():  # M77 (71.3)
            out = apply_board(state, action, rng, balance, data)
        case (
            AssignScout()
            | EndScout()
            | Shortlist()
            | DismissProspect()
            | Watch()
            | StopWatching()
            | ApproachProspect()
            | SignPartnership()
            | EndPartnership()
            | TakeIntern()
            | OfferPlace()
            | BookCourse()
            | SetTrainingBudget()
            | BuildTrainingCentre()
        ):  # M70 (69.1-69.3)
            out = apply_scouting(state, action, balance, data, ledger_balances)
        case ComplyDuties() | AnswerOrder():  # M34 (48)
            out = apply_regulation(state, action, ledger_balances, balance, data)
        case OrderTools() | PrepayOrder() | StartLitho() | SetLithoFunding() | StopLitho():
            out = apply_equipment(state, action, rng, ledger_balances, balance, data)  # M33 (47)
        case (
            DesignDevice()
            | SubmitDevice()
            | StartStudy()
            | RequestCoverage()
            | SetMedicalSupport()
            | SetPlantQuality()
        ):  # M41 (50)
            out = apply_medical(state, action, rng, balance, data)
        case _ if getattr(action, "kind", "") in PHARMA_ACTION_TYPES:  # M42 (55)
            out = apply_pharma(state, action, rng, balance, data)  # type: ignore[arg-type]
        case ReplaceLeaver():  # M14b (29.5)
            out = replace_leaver(state, action, balance, data, ledger_balances)
        case (
            HireBanks()
            | SetGuidance()
            | Buyback()
            | DeclareDividend()
            | SecondaryOffering()
            | AppointCeo()
            | SetCeoAuthority()
            | DismissCeo()
        ):
            out = apply_public(state, action, balance, data, ledger_balances)
        case SetProductDivision():
            out = set_product_division(state, action, balance)
        case SetSharedServices():
            out = set_shared_services(state, action, balance)
        case AppointExecutive():
            out = appoint_executive(state, action, balance, data)
        case RemoveExecutive():
            out = remove_executive(state, action, balance)
        case LeaseOffice():
            out = lease_office(state, action, balance, data, ledger_balances)
        case CloseOffice():
            out = close_office(state, action, balance, data)
        case SetUnitOffice():
            out = set_unit_office(state, action, balance, data)
        case LaunchInRegion():
            out = launch_in_region(state, action, balance, data, ledger_balances)
        case SetRegionalPrice():
            out = set_regional_price(state, action, balance, data)
        case SetMarketingSplit():
            out = set_marketing_split(state, action, balance, data)
        case SetAuthority():
            out = set_authority(state, action, balance, data)
            if not action.enabled:  # M27a (40.1): the seat's area goes with its authority
                company = acting_company(state, action.actor_id)
                out = replace(out, state=drop_seat_rows(out.state, company, action.seat))
        case (
            SetAreaOwner()
            | TakeBackArea()
            | SetAreaSettings()
            | SetHeadcountTarget()
            | SetDeputy()
            | AcceptDeputies()
        ):  # M27a (40.1-40.2); M27b's headcount targets; M76's deputies (70.1)
            out = apply_automation(state, action, balance, data, ledger_balances)
        case SetPitchPolicy():  # M13b (27.1)
            out = set_pitch_policy(state, action)
        case BuildFacility():  # M12a
            out = build_facility(state, action, balance, data, ledger_balances)
        case SellFacility():
            out = sell_facility(state, action, balance, data)
        case StaffFacility():
            out = staff_facility(state, action, balance)
        case SignContract():
            out = sign_contract(state, action, balance, data)
        case SellCapacity():
            out = sell_capacity(state, action, balance, data)
        case SignManufacturingContract():  # M12b
            out = sign_manufacturing_contract(state, action, balance, data)
        case SignWaferContract():
            out = sign_wafer_contract(state, action, balance, data)
        case SellPlantCapacity():
            out = sell_plant_capacity(state, action, balance, data)
        case SignCommodityContract():  # M17 (33.3)
            out = sign_commodity_contract(state, action, balance, data)
        case SignOfftake():
            out = sign_offtake(state, action, balance, data, ledger_balances)
        case StartProject():
            out = start_project(state, action, balance, data)
        case StopProject():
            out = stop_project(state, action, balance)
        case SetProjectBudget():
            out = set_project_budget(state, action, balance)
        case LicenseIn():
            out = license_in(state, action, balance, data, ledger_balances)
        case LicenseOut():
            out = license_out(state, action, balance, data)
        case (
            StartDiligence()
            | BidForCompany()
            | SetDealMode()
            | AbandonDeal()
            | AcceptRemedy()
            | SetDirective()
        ):  # M14
            out = apply_mna(state, action, rng, balance, data, ledger_balances)
    new_state = out.state
    actor = new_state.employment_of(action.actor_id) or state.employment_of(action.actor_id)
    if actor is not None:  # people live where they work (M9, 19.2)
        new_state = settle_home_cities(new_state, actor.company_id, balance, data)
    return ActionResult(new_state=new_state, ledger_entries=out.entries, log_items=out.log)


def proposal_actor(state: GameState, proposal: Proposal, founder_id: int) -> int:
    """Who carries out an approved automation proposal (M27b: tst.sim.automation.scope)."""
    from tst.sim.automation.scope import proposal_actor as actor

    return actor(state, proposal, founder_id) if proposal.kind == "auto" else founder_id


def auto_proposal_action(proposal: Proposal, actor_id: int) -> Action:
    """An area owner's proposal (40.2): the stored action, with the player as actor."""
    import json

    action = action_from_payload(json.loads(str(proposal.param("action"))))
    return replace(action, actor_id=actor_id)


def action_payload(action: Action) -> dict[str, Any]:
    """JSON-ready fields of an action, including its `kind` (stored in decision_log)."""
    return asdict(action)


def action_from_payload(payload: dict[str, Any]) -> Action:
    kind = payload.get("kind")
    cls = ACTION_TYPES.get(str(kind))
    if cls is None:
        raise InvalidActionError(f"unknown action kind {kind!r}")
    action: Action = cls(**payload)
    return action
