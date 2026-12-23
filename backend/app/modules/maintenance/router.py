"""HTTP routes of the maintenance module (OpenAPI tags: maintenance).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

import math
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.modules.maintenance import service
from app.modules.maintenance.domain import (
    AlertLevel,
    AlertStatus,
    MaintenanceAlertDTO,
    MaintenanceRecordResult,
    NewMaintenanceRecord,
)
from app.modules.maintenance.models import MaintenanceRuleModel
from app.modules.maintenance.schemas import (
    CalendarEntryResponse,
    MaintenanceAlertPage,
    MaintenanceAlertResponse,
    MaintenanceRecordResponse,
    MaintenanceRuleResponse,
    MaintenanceRuleUpdateRequest,
    NewMaintenanceRecordRequest,
    PageMeta,
    RuleEvaluationResponse,
    UserSummary,
    VehicleMaintenanceStatusResponse,
)
from app.shared.db import get_session
from app.shared.security import CurrentUser, Role, current_user, require_role

router = APIRouter(tags=["maintenance"])


@router.get(
    "/vehicles/{vehicleId}/maintenance-status",
    operation_id="getMaintenanceStatus",
    response_model=VehicleMaintenanceStatusResponse,
    summary="Return remaining km / days and status for every maintenance rule of a vehicle",
)
def get_maintenance_status(
    vehicleId: UUID,
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> VehicleMaintenanceStatusResponse:
    result = service.get_maintenance_status(session, vehicleId, datetime.now(UTC))
    return VehicleMaintenanceStatusResponse(
        vehicleId=result.vehicle_id,
        plate=result.plate,
        odometerKm=result.odometer_km,
        overallStatus=result.overall_status,
        evaluations=[
            RuleEvaluationResponse(
                ruleCode=item.rule_code,
                ruleName=item.rule_name,
                lastServiceKm=item.last_service_km,
                lastServiceDate=item.last_service_date,
                nextDueKm=item.next_due_km,
                nextDueDate=item.next_due_date,
                remainingKm=item.remaining_km,
                remainingDays=item.remaining_days,
                status=item.status,
            )
            for item in result.evaluations
        ],
    )


@router.get(
    "/maintenance/rules",
    operation_id="listMaintenanceRules",
    response_model=list[MaintenanceRuleResponse],
    summary="List maintenance rules",
)
def list_maintenance_rules(
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> list[MaintenanceRuleResponse]:
    """US-10 · T-10.1 (#192), read part."""
    return [_rule_response(rule) for rule in service.list_rules(session)]


def _rule_response(rule: MaintenanceRuleModel) -> MaintenanceRuleResponse:
    return MaintenanceRuleResponse(
        id=rule.id,
        code=rule.code,
        name=rule.name,
        intervalKm=rule.interval_km,
        intervalMonths=rule.interval_months,
        warnKm=rule.warn_km,
        warnDays=rule.warn_days,
        active=rule.active,
    )


_RULE_COLUMNS = {
    "intervalKm": "interval_km",
    "intervalMonths": "interval_months",
    "warnKm": "warn_km",
    "warnDays": "warn_days",
    "active": "active",
}


@router.put(
    "/maintenance/rules/{ruleId}",
    operation_id="updateMaintenanceRule",
    response_model=MaintenanceRuleResponse,
    summary="Update a maintenance rule's intervals",
)
def update_maintenance_rule(
    ruleId: UUID,
    body: MaintenanceRuleUpdateRequest,
    _manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
) -> MaintenanceRuleResponse:
    """US-10 · T-10.1 (#192)."""
    changes = {_RULE_COLUMNS[name]: value for name, value in body.model_dump(exclude_unset=True).items()}
    return _rule_response(service.update_rule(session, ruleId, changes, datetime.now(UTC)))


def get_driven_km(request: Request) -> service.DrivenKmLookup:
    """Km driven per vehicle. Set in app.main, because maintenance must not import handover (ADR-002)."""
    return request.app.state.driven_km


@router.get(
    "/maintenance/calendar",
    operation_id="getMaintenanceCalendar",
    response_model=list[CalendarEntryResponse],
    summary="Return expected maintenance in a date range for the calendar view",
)
def get_maintenance_calendar(
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    start: Annotated[date, Query(alias="from")],
    end: Annotated[date, Query(alias="to")],
    driven_km: Annotated[service.DrivenKmLookup, Depends(get_driven_km)],
) -> list[CalendarEntryResponse]:
    """US-16 · T-16.1 (#198)."""
    return [
        CalendarEntryResponse(
            vehicleId=entry.vehicle_id,
            plate=entry.plate,
            ruleCode=entry.rule_code,
            expectedDate=entry.expected_date,
            expectedKm=entry.expected_km,
            estimated=entry.estimated,
            status=entry.status,
        )
        for entry in service.get_calendar(session, start, end, datetime.now(UTC), driven_km)
    ]


@router.get(
    "/maintenance/alerts",
    operation_id="listMaintenanceAlerts",
    response_model=MaintenanceAlertPage,
    summary="List maintenance alerts",
)
def list_maintenance_alerts(
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    alert_status: Annotated[AlertStatus | None, Query(alias="status")] = None,
    level: AlertLevel | None = None,
    vehicleId: UUID | None = None,
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> MaintenanceAlertPage:
    """US-14 · T-14.1 (#194). Also the in-app notification badge (ADR-006)."""
    alerts, total = service.list_alerts(session, alert_status, level, vehicleId, page, size)
    return MaintenanceAlertPage(
        content=[alert_response(alert) for alert in alerts],
        page=PageMeta(page=page, size=size, totalElements=total, totalPages=math.ceil(total / size)),
    )


def alert_response(alert: MaintenanceAlertDTO) -> MaintenanceAlertResponse:
    return MaintenanceAlertResponse(
        id=alert.id,
        vehicleId=alert.vehicle_id,
        plate=alert.plate,
        ruleCode=alert.rule_code,
        level=alert.level,
        status=alert.status,
        message=alert.message,
        odometerKmAtAlert=alert.odometer_km_at_alert,
        createdAt=alert.created_at,
        resolvedAt=alert.resolved_at,
    )


def get_user_names(request: Request) -> service.UserNameLookup:
    """Full name of a user. Set in app.main, because maintenance must not import identity (ADR-002)."""
    return request.app.state.user_names


@router.post(
    "/maintenance/records",
    operation_id="createMaintenanceRecord",
    status_code=status.HTTP_201_CREATED,
    response_model=MaintenanceRecordResponse,
    summary="Record completed maintenance, resolve related alerts and release the vehicle",
)
def create_maintenance_record(
    body: NewMaintenanceRecordRequest,
    user: Annotated[CurrentUser, Depends(require_role(Role.MAINTENANCE_OFFICER))],
    session: Annotated[Session, Depends(get_session)],
    user_names: Annotated[service.UserNameLookup, Depends(get_user_names)],
) -> MaintenanceRecordResponse:
    """US-15 · T-15.1 (#196)."""
    new = NewMaintenanceRecord(
        vehicle_id=body.vehicleId,
        rule_codes=tuple(body.ruleCodes),
        odometer_km=body.odometerKm,
        performed_at=body.performedAt,
        cost=None if body.cost is None else Decimal(str(body.cost)),
        workshop=body.workshop,
        notes=body.notes,
    )
    return _record_response(service.record_maintenance(session, new, user.id, user_names))


@router.get(
    "/vehicles/{vehicleId}/maintenance-records",
    operation_id="listMaintenanceRecords",
    response_model=list[MaintenanceRecordResponse],
    summary="List a vehicle's maintenance history",
)
def list_maintenance_records(
    vehicleId: UUID,
    _user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
    user_names: Annotated[service.UserNameLookup, Depends(get_user_names)],
) -> list[MaintenanceRecordResponse]:
    """US-17 · T-17.1 (#200)."""
    return [_record_response(result) for result in service.list_records(session, vehicleId, user_names)]


def _record_response(result: MaintenanceRecordResult) -> MaintenanceRecordResponse:
    new = result.record
    return MaintenanceRecordResponse(
        id=result.id,
        vehicleId=new.vehicle_id,
        ruleCodes=list(new.rule_codes),
        odometerKm=new.odometer_km,
        performedAt=new.performed_at,
        cost=None if new.cost is None else float(new.cost),
        workshop=new.workshop,
        notes=new.notes,
        recordedBy=UserSummary(id=result.recorded_by_id, fullName=result.recorded_by_name),
        resolvedAlertIds=list(result.resolved_alert_ids),
        vehicleStatus=result.vehicle_status,
    )
