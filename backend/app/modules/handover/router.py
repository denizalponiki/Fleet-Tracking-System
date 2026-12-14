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
from app.modules.handover.domain import ChecklistItemResult, ChecklistTemplate
from app.modules.handover.repository import HandoverRepository
from app.modules.handover.schemas import (
    ChecklistItemResultResponse,
    ChecklistTemplateItemResponse,
    ChecklistTemplateResponse,
    HandoverRecordResponse,
    PickupRequest,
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
