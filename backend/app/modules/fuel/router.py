"""HTTP routes of the fuel module (OpenAPI tags: fuel).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.modules.fuel import schemas, service
from app.modules.fuel.repository import ExpenseRepository, FuelReceiptRepository
from app.modules.identity import api as identity_api
from app.modules.reservation import api as reservation_api
from app.modules.vehicle import api as vehicle_api
from app.shared.db import get_session
from app.shared.problems import DomainError
from app.shared.security import CurrentUser, Role, current_user, require_role

router = APIRouter(tags=["fuel"])


# ------------------------------------------------------------------ dependencies


def get_repository(session: Annotated[Session, Depends(get_session)]) -> FuelReceiptRepository:
    return FuelReceiptRepository(session)


def get_expense_repository(session: Annotated[Session, Depends(get_session)]) -> ExpenseRepository:
    return ExpenseRepository(session)


def get_vehicle_lookup(session: Annotated[Session, Depends(get_session)]) -> service.VehicleLookup:
    """Plate and tank capacity of the vehicle, read through the vehicle facade (ADR-002)."""

    def _lookup(vehicle_id: UUID) -> service.VehicleFuelInfo | None:
        vehicle = vehicle_api.get_vehicle(session, vehicle_id)
        tank_capacity = vehicle_api.get_tank_capacity_liters(session, vehicle_id)
        if vehicle is None or tank_capacity is None:
            return None
        return service.VehicleFuelInfo(
            id=vehicle.id,
            plate=vehicle.plate,
            tank_capacity_liters=tank_capacity,
            odometer_km=vehicle.odometer_km,
        )

    return _lookup


def get_user_lookup(session: Annotated[Session, Depends(get_session)]) -> service.UserLookup:
    """Name of the user who records the receipt, read through the identity facade (ADR-002)."""

    def _lookup(user_id: UUID) -> service.UserInfo:
        user = identity_api.get_user_summary(session, user_id)
        if user is None:
            # The token is valid but the account it names no longer exists.
            raise DomainError(401, "UNAUTHORIZED", "The signed-in user no longer exists.")
        return service.UserInfo(id=user.id, full_name=user.full_name)

    return _lookup


def get_user_name_lookup(session: Annotated[Session, Depends(get_session)]) -> Callable[[UUID], str]:
    """Name of the user who recorded a listed receipt. A deleted account must not hide the receipt."""

    def _lookup(user_id: UUID) -> str:
        user = identity_api.get_user_summary(session, user_id)
        return user.full_name if user is not None else "Unknown user"

    return _lookup


def get_reservation_check(session: Annotated[Session, Depends(get_session)]) -> service.ReservationCheck:
    """Whether a reservation covers the fill-up, read through the reservation facade (US-31, #371)."""

    def _check(vehicle_id: UUID, at: datetime) -> bool:
        return reservation_api.has_reservation_at(session, vehicle_id, at)

    return _check


def get_reservation_exists(session: Annotated[Session, Depends(get_session)]) -> service.ReservationExistsCheck:
    """Whether a reservation id exists, read through the reservation facade (US-32)."""

    def _exists(reservation_id: UUID) -> bool:
        return reservation_api.get_reservation(session, reservation_id) is not None

    return _exists


FromDate = Annotated[date | None, Query(alias="from")]
ToDate = Annotated[date | None, Query(alias="to")]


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
    has_reservation_at: Annotated[service.ReservationCheck, Depends(get_reservation_check)],
) -> schemas.FuelReceipt:
    """US-29, US-31 · Record a fuel receipt and flag it if it is anomalous."""
    return service.record_fuel_receipt(body, user.id, receipts, find_vehicle, find_user, has_reservation_at)


@router.get(
    "/vehicles/{vehicleId}/fuel-receipts",
    operation_id="listFuelReceipts",
    response_model=list[schemas.FuelReceipt],
)
def list_fuel_receipts(
    vehicleId: UUID,
    _: Annotated[CurrentUser, Depends(current_user)],
    receipts: Annotated[FuelReceiptRepository, Depends(get_repository)],
    find_vehicle: Annotated[service.VehicleLookup, Depends(get_vehicle_lookup)],
    find_user_name: Annotated[Callable[[UUID], str], Depends(get_user_name_lookup)],
    start: FromDate = None,
    end: ToDate = None,
) -> list[schemas.FuelReceipt]:
    """US-30 · The vehicle's fuel receipts in the period, newest first."""
    return service.list_receipts(vehicleId, start, end, receipts, find_vehicle, find_user_name)


@router.get(
    "/vehicles/{vehicleId}/consumption",
    operation_id="getFuelConsumption",
    response_model=schemas.ConsumptionSummary,
)
def get_fuel_consumption(
    vehicleId: UUID,
    _: Annotated[CurrentUser, Depends(current_user)],
    receipts: Annotated[FuelReceiptRepository, Depends(get_repository)],
    find_vehicle: Annotated[service.VehicleLookup, Depends(get_vehicle_lookup)],
    start: FromDate = None,
    end: ToDate = None,
) -> schemas.ConsumptionSummary:
    """US-30 · L/100 km between full tanks and the vehicle's baseline."""
    return service.consumption(vehicleId, start, end, receipts, find_vehicle)


@router.get(
    "/fuel/anomalies",
    operation_id="listFuelAnomalies",
    response_model=list[schemas.FuelAnomaly],
)
def list_fuel_anomalies(
    _: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    receipts: Annotated[FuelReceiptRepository, Depends(get_repository)],
    find_vehicle: Annotated[service.VehicleLookup, Depends(get_vehicle_lookup)],
    vehicleId: UUID | None = None,
    start: FromDate = None,
    end: ToDate = None,
) -> list[schemas.FuelAnomaly]:
    """US-31 · Flagged fuel receipts (fleet manager only)."""
    return service.list_anomalies(start, end, vehicleId, receipts, find_vehicle)


@router.post(
    "/expenses",
    operation_id="createExpense",
    status_code=status.HTTP_201_CREATED,
    response_model=schemas.Expense,
)
def create_expense(
    body: schemas.NewExpense,
    user: Annotated[CurrentUser, Depends(current_user)],
    expenses: Annotated[ExpenseRepository, Depends(get_expense_repository)],
    find_vehicle: Annotated[service.VehicleLookup, Depends(get_vehicle_lookup)],
    find_user: Annotated[service.UserLookup, Depends(get_user_lookup)],
    reservation_exists: Annotated[service.ReservationExistsCheck, Depends(get_reservation_exists)],
) -> schemas.Expense:
    """US-32 · Record a non-fuel trip expense (tolls, parking, bridge fees, car washes)."""
    return service.record_expense(body, user.id, expenses, find_vehicle, find_user, reservation_exists)


@router.get(
    "/expenses",
    operation_id="listExpenses",
    response_model=list[schemas.Expense],
)
def list_expenses(
    _: Annotated[CurrentUser, Depends(current_user)],
    expenses: Annotated[ExpenseRepository, Depends(get_expense_repository)],
    find_user_name: Annotated[Callable[[UUID], str], Depends(get_user_name_lookup)],
    vehicleId: UUID | None = None,
    category: schemas.ExpenseCategory | None = None,
    start: FromDate = None,
    end: ToDate = None,
) -> list[schemas.Expense]:
    """US-32 · List non-fuel expenses in the period, newest first."""
    return service.list_expenses(start, end, vehicleId, category, expenses, find_user_name)
