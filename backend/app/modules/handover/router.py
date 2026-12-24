"""HTTP routes of the handover module (OpenAPI tags: handover).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.modules.handover import service
from app.modules.handover.adapters import ModuleAdapters
from app.modules.handover.domain import ChecklistItemResult, ChecklistTemplate, NewDamage
from app.modules.handover.repository import HandoverRepository
from app.modules.handover.schemas import (
    ChecklistItemResultResponse,
    ChecklistTemplateItemResponse,
    ChecklistTemplateResponse,
    DamageReportResponse,
    HandoverRecordResponse,
    MaintenanceAlertResponse,
    NewDamageReportRequest,
    PickupRequest,
    ReturnRequest,
    ReturnResultResponse,
    UserSummaryResponse,
)
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["handover"])


# ------------------------------------------------------------------ dependencies


def get_store(session: Annotated[Session, Depends(get_session)]) -> service.HandoverStore:
    return HandoverRepository(session)


def get_other_modules(session: Annotated[Session, Depends(get_session)]) -> service.OtherModules:
    return ModuleAdapters(session)


# ------------------------------------------------------------------ mappers


def _template_response(template: ChecklistTemplate) -> ChecklistTemplateResponse:
    return ChecklistTemplateResponse(
        type=template.type,
        items=[
            ChecklistTemplateItemResponse(code=item.code, label=item.label, required=item.required)
            for item in template.items
        ],
    )


def _record_response(view: service.HandoverRecordView) -> HandoverRecordResponse:
    record = view.record
    return HandoverRecordResponse(
        id=record.id,
        reservation_id=record.reservation_id,
        type=record.type,
        odometer_km=record.odometer_km,
        fuel_level_percent=record.fuel_level_percent,
        items=[ChecklistItemResultResponse(code=i.code, ok=i.ok, note=i.note) for i in record.items],
        notes=record.notes,
        recorded_by=UserSummaryResponse(id=view.recorded_by.id, full_name=view.recorded_by.full_name),
        recorded_at=record.recorded_at,
    )


def _return_response(view: service.ReturnView) -> ReturnResultResponse:
    return ReturnResultResponse(
        handover=_record_response(view.handover),
        trip_km=view.trip_km,
        km_limit_exceeded=view.km_limit_exceeded,
        vehicle_status=view.vehicle_status,
        maintenance_alerts=[
            MaintenanceAlertResponse(
                id=a.id,
                vehicle_id=a.vehicle_id,
                plate=a.plate,
                rule_code=a.rule_code,
                level=a.level,
                status=a.status,
                message=a.message,
                odometer_km_at_alert=a.odometer_km_at_alert,
                created_at=a.created_at,
                resolved_at=a.resolved_at,
            )
            for a in view.maintenance_alerts
        ],
    )


def _damage_response(view: service.DamageView) -> DamageReportResponse:
    report = view.report
    return DamageReportResponse(
        id=report.id,
        vehicle_id=report.vehicle_id,
        reservation_id=report.reservation_id,
        area=report.area,
        severity=report.severity,
        description=report.description,
        photo_url=report.photo_url,
        reported_by=UserSummaryResponse(id=view.reported_by.id, full_name=view.reported_by.full_name),
        reported_at=report.reported_at,
    )


# ------------------------------------------------------------------ routes


@router.get(
    "/checklist-templates",
    operation_id="listChecklistTemplates",
    response_model=list[ChecklistTemplateResponse],
    summary="Return the pickup and return checklist templates",
)
def list_checklist_templates(
    _user: Annotated[CurrentUser, Depends(current_user)],
) -> list[ChecklistTemplateResponse]:
    return [_template_response(t) for t in service.list_checklist_templates()]


@router.post(
    "/reservations/{reservationId}/pickup",
    operation_id="recordPickup",
    status_code=status.HTTP_201_CREATED,
    response_model=HandoverRecordResponse,
    response_model_exclude_none=True,
    summary="Pick up the vehicle (checklist); sets the reservation to ACTIVE and the vehicle to IN_USE",
)
def record_pickup(
    reservation_id: Annotated[UUID, Path(alias="reservationId")],
    body: PickupRequest,
    user: Annotated[CurrentUser, Depends(current_user)],
    store: Annotated[service.HandoverStore, Depends(get_store)],
    modules: Annotated[service.OtherModules, Depends(get_other_modules)],
) -> HandoverRecordResponse:
    """US-26 · T-26.2 (#203)."""
    data = service.PickupInput(
        odometer_km=body.odometer_km,
        fuel_level_percent=body.fuel_level_percent,
        items=[ChecklistItemResult(code=i.code, ok=i.ok, note=i.note) for i in body.items],
        notes=body.notes,
    )
    return _record_response(service.record_pickup(reservation_id, data, user, store, modules))


@router.post(
    "/reservations/{reservationId}/return",
    operation_id="recordReturn",
    status_code=status.HTTP_201_CREATED,
    response_model=ReturnResultResponse,
    response_model_exclude_none=True,
    summary="Return the vehicle, update its mileage and run the maintenance rule engine",
)
def record_return(
    reservation_id: Annotated[UUID, Path(alias="reservationId")],
    body: ReturnRequest,
    user: Annotated[CurrentUser, Depends(current_user)],
    store: Annotated[service.HandoverStore, Depends(get_store)],
    modules: Annotated[service.OtherModules, Depends(get_other_modules)],
) -> ReturnResultResponse:
    """US-27 · T-27.1 (#205), T-27.2 (#206), T-27.3 (#207)."""
    data = service.ReturnInput(
        odometer_km=body.odometer_km,
        fuel_level_percent=body.fuel_level_percent,
        items=[ChecklistItemResult(code=i.code, ok=i.ok, note=i.note) for i in body.items],
        damages=[
            NewDamage(area=d.area, severity=d.severity, description=d.description, photo_url=d.photo_url)
            for d in body.damages
        ],
        notes=body.notes,
    )
    return _return_response(service.record_return(reservation_id, data, user, store, modules))


@router.post(
    "/damage-reports",
    operation_id="createDamageReport",
    status_code=status.HTTP_201_CREATED,
    response_model=DamageReportResponse,
    response_model_exclude_none=True,
    summary="Report damage outside a handover",
)
def create_damage_report(
    body: NewDamageReportRequest,
    user: Annotated[CurrentUser, Depends(current_user)],
    store: Annotated[service.HandoverStore, Depends(get_store)],
    modules: Annotated[service.OtherModules, Depends(get_other_modules)],
) -> DamageReportResponse:
    """US-28 · T-28.1 (#208)."""
    data = service.DamageInput(
        vehicle_id=body.vehicle_id,
        reservation_id=body.reservation_id,
        damage=NewDamage(
            area=body.area, severity=body.severity, description=body.description, photo_url=body.photo_url
        ),
    )
    return _damage_response(service.report_damage(data, user, store, modules))


@router.get(
    "/vehicles/{vehicleId}/damage-reports",
    operation_id="listDamageReports",
    response_model=list[DamageReportResponse],
    response_model_exclude_none=True,
    summary="List a vehicle's damage history",
)
def list_damage_reports(
    vehicle_id: Annotated[UUID, Path(alias="vehicleId")],
    _user: Annotated[CurrentUser, Depends(current_user)],
    store: Annotated[service.HandoverStore, Depends(get_store)],
    modules: Annotated[service.OtherModules, Depends(get_other_modules)],
) -> list[DamageReportResponse]:
    """US-28 · T-28.2 (#209)."""
    return [_damage_response(v) for v in service.list_vehicle_damages(vehicle_id, store, modules)]
