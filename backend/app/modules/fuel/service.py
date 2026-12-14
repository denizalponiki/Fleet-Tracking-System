"""Use cases of the fuel module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol
from uuid import UUID, uuid4

from app.modules.fuel import domain, schemas
from app.modules.fuel.models import FuelReceipt
from app.shared.problems import DomainError


@dataclass(frozen=True)
class VehicleFuelInfo:
    """What the fuel module needs from the vehicle module."""

    id: UUID
    plate: str
    tank_capacity_liters: Decimal


@dataclass(frozen=True)
class UserInfo:
    """What the fuel module needs from the identity module."""

    id: UUID
    full_name: str


VehicleLookup = Callable[[UUID], VehicleFuelInfo | None]
UserLookup = Callable[[UUID], UserInfo]


class ReceiptStore(Protocol):
    def add(self, receipt: FuelReceipt) -> FuelReceipt: ...


def record_fuel_receipt(
    data: schemas.NewFuelReceipt,
    recorded_by: UUID,
    receipts: ReceiptStore,
    find_vehicle: VehicleLookup,
    find_user: UserLookup,
) -> schemas.FuelReceipt:
    """US-29: validate and save a fuel receipt, and return it with its unit price."""
    vehicle = find_vehicle(data.vehicleId)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"Vehicle {data.vehicleId} was not found.")

    liters = Decimal(str(data.liters))
    total_price = Decimal(str(data.totalPrice))
    domain.check_tank_capacity(liters, vehicle.tank_capacity_liters, vehicle.plate)
    user = find_user(recorded_by)  # before saving, so an unknown user saves nothing

    receipt = receipts.add(
        FuelReceipt(
            id=uuid4(),  # assigned here, not at flush, so the response always has it
            vehicle_id=vehicle.id,
            reservation_id=data.reservationId,
            liters=liters,
            total_price=total_price,
            odometer_km=data.odometerKm,
            full_tank=data.fullTank,
            station=data.station,
            filled_at=data.filledAt,
            recorded_by=recorded_by,
        )
    )
    return _to_schema(receipt, user)


def _to_schema(receipt: FuelReceipt, user: UserInfo) -> schemas.FuelReceipt:
    return schemas.FuelReceipt(
        id=receipt.id,
        vehicleId=receipt.vehicle_id,
        reservationId=receipt.reservation_id,
        liters=float(receipt.liters),
        totalPrice=float(receipt.total_price),
        unitPrice=float(domain.unit_price(receipt.liters, receipt.total_price)),
        odometerKm=receipt.odometer_km,
        fullTank=receipt.full_tank,
        station=receipt.station,
        filledAt=receipt.filled_at,
        recordedBy=schemas.UserSummary(id=user.id, fullName=user.full_name),
    )
