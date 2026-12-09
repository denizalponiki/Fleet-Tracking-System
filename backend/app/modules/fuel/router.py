"""HTTP routes of the fuel module (OpenAPI tags: fuel).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.modules.fuel import schemas, service
from app.modules.fuel.repository import FuelReceiptRepository
from app.modules.identity import api as identity_api
from app.shared.db import get_session
from app.shared.problems import DomainError
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["fuel"])


# ------------------------------------------------------------------ dependencies


def get_repository(session: Annotated[Session, Depends(get_session)]) -> FuelReceiptRepository:
    return FuelReceiptRepository(session)


def get_vehicle_lookup() -> service.VehicleLookup:
    # TEMPORARY (Sprint 3 plan, "work without waiting"): fixed value until US-07 adds a lookup to
    # app.modules.vehicle.api. Replace with a call to that facade and delete this stub.
    def _stub(vehicle_id: UUID) -> service.VehicleFuelInfo:
        return service.VehicleFuelInfo(id=vehicle_id, plate="06 FS 102", tank_capacity_liters=Decimal("90"))

    return _stub


def get_user_lookup(session: Annotated[Session, Depends(get_session)]) -> service.UserLookup:
    """Name of the user who records the receipt, read through the identity facade (ADR-002)."""

    def _lookup(user_id: UUID) -> service.UserInfo:
        user = identity_api.get_user_summary(session, user_id)
        if user is None:
            # The token is valid but the account it names no longer exists.
            raise DomainError(401, "UNAUTHORIZED", "The signed-in user no longer exists.")
        return service.UserInfo(id=user.id, full_name=user.full_name)

    return _lookup


# ------------------------------------------------------------------ routes


@router.post(
    "/fuel-receipts",
    operation_id="createFuelReceipt",
    status_code=status.HTTP_201_CREATED,
    response_model=schemas.FuelReceipt,
)
def create_fuel_receipt(
    body: schemas.NewFuelReceipt,
    user: Annotated[CurrentUser, Depends(current_user)],
    receipts: Annotated[FuelReceiptRepository, Depends(get_repository)],
    find_vehicle: Annotated[service.VehicleLookup, Depends(get_vehicle_lookup)],
    find_user: Annotated[service.UserLookup, Depends(get_user_lookup)],
) -> schemas.FuelReceipt:
    """US-29 · Record a fuel receipt."""
    return service.record_fuel_receipt(body, user.id, receipts, find_vehicle, find_user)
