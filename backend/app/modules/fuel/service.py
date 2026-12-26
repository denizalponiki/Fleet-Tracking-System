"""Use cases of the fuel module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Protocol
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.modules.fuel import domain, schemas
from app.modules.fuel.models import Expense, FuelAnomaly, FuelReceipt
from app.shared.problems import DomainError

LOCAL_ZONE = ZoneInfo("Europe/Istanbul")
CONSUMPTION_SPIKE = "CONSUMPTION_SPIKE"
OUTSIDE_RESERVATION = "OUTSIDE_RESERVATION"


@dataclass(frozen=True)
class VehicleFuelInfo:
    """What the fuel module needs from the vehicle module."""

    id: UUID
    plate: str
    tank_capacity_liters: Decimal
    odometer_km: int = 0


@dataclass(frozen=True)
class UserInfo:
    """What the fuel module needs from the identity module."""

    id: UUID
    full_name: str


VehicleLookup = Callable[[UUID], VehicleFuelInfo | None]
UserLookup = Callable[[UUID], UserInfo]
ReservationCheck = Callable[[UUID, datetime], bool]
"""True when a non-cancelled reservation of the vehicle covers the moment (reservation facade, #371)."""
ReservationExistsCheck = Callable[[UUID], bool]
"""True when the given reservation id exists (reservation facade)."""


class ReceiptStore(Protocol):
    def add(self, receipt: FuelReceipt) -> FuelReceipt: ...
    def add_anomaly(self, anomaly: FuelAnomaly) -> FuelAnomaly: ...
    def for_vehicle(self, vehicle_id: UUID) -> list[FuelReceipt]: ...
    def last_odometer_km(self, vehicle_id: UUID) -> int | None: ...
    def find_duplicate(
        self, vehicle_id: UUID, odometer_km: int, liters: Decimal, total_price: Decimal
    ) -> FuelReceipt | None: ...
    def in_period(self, vehicle_id: UUID, start: datetime, end: datetime) -> list[FuelReceipt]: ...
    def anomalies_for(self, receipt_ids: list[UUID]) -> dict[UUID, FuelAnomaly]: ...
    def anomalies_in_period(
        self, start: datetime, end: datetime, vehicle_id: UUID | None = None
    ) -> list[tuple[FuelAnomaly, FuelReceipt]]: ...


class ExpenseStore(Protocol):
    def add(self, expense: Expense) -> Expense: ...
    def in_period(
        self,
        start: datetime,
        end: datetime,
        *,
        vehicle_id: UUID | None = None,
        category: str | None = None,
    ) -> list[Expense]: ...


# ------------------------------------------------------------------ US-29, US-31 · record a receipt


def record_fuel_receipt(
    data: schemas.NewFuelReceipt,
    recorded_by: UUID,
    receipts: ReceiptStore,
    find_vehicle: VehicleLookup,
    find_user: UserLookup,
    has_reservation_at: ReservationCheck | None = None,
    now: datetime | None = None,
) -> schemas.FuelReceipt:
    """Validate and save a fuel receipt, flag it if it is anomalous, and return it with its unit price."""
    vehicle = _vehicle_or_404(data.vehicleId, find_vehicle)

    liters = Decimal(str(data.liters))
    total_price = Decimal(str(data.totalPrice))
    domain.check_tank_capacity(liters, vehicle.tank_capacity_liters, vehicle.plate)
    duplicate = receipts.find_duplicate(vehicle.id, data.odometerKm, liters, total_price)
    if duplicate is not None:
        raise DomainError(
            409,
            "DUPLICATE_FUEL_RECEIPT",
            f"This receipt is already recorded for {vehicle.plate}: {_litres(liters)} L for "
            f"{total_price:,.2f} TL at {data.odometerKm:,} km, filled at {_local(duplicate.filled_at)}.",
        )
    domain.check_odometer(data.odometerKm, vehicle.odometer_km, receipts.last_odometer_km(vehicle.id))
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
    anomaly = _detect_anomaly(receipt, receipts, has_reservation_at, now or datetime.now(UTC))
    if anomaly is not None:
        receipts.add_anomaly(anomaly)
    return _to_schema(receipt, user, _anomaly_schema(anomaly, receipt, vehicle.plate))


def _detect_anomaly(
    receipt: FuelReceipt,
    receipts: ReceiptStore,
    has_reservation_at: ReservationCheck | None,
    now: datetime,
) -> FuelAnomaly | None:
    """One anomaly per receipt (fuel_anomaly's key is the receipt). A spike wins over OUTSIDE_RESERVATION,
    because a spike must also leave the interval out of the baseline (TC-FUEL-12)."""
    if receipt.full_tank:
        history = receipts.for_vehicle(receipt.vehicle_id)
        completed = domain.intervals(_fill(r) for r in history)
        if completed and completed[-1].end_receipt_id == receipt.id:
            spike = domain.detect_spike(completed[-1], completed[:-1], _spike_ids(receipts, history))
            if spike is not None:
                return FuelAnomaly(
                    receipt_id=receipt.id,
                    type=CONSUMPTION_SPIKE,
                    measured_l_per_100km=spike.measured,
                    baseline_l_per_100km=spike.baseline,
                    deviation_percent=spike.deviation_percent,
                    detected_at=now,
                )
    if has_reservation_at is not None and not has_reservation_at(receipt.vehicle_id, receipt.filled_at):
        return FuelAnomaly(receipt_id=receipt.id, type=OUTSIDE_RESERVATION, detected_at=now)
    return None


# ------------------------------------------------------------------ US-30 · receipts and consumption


def list_receipts(
    vehicle_id: UUID,
    start: date | None,
    end: date | None,
    receipts: ReceiptStore,
    find_vehicle: VehicleLookup,
    find_user_name: Callable[[UUID], str],
    today: date | None = None,
) -> list[schemas.FuelReceipt]:
    """US-30 AC1: the vehicle's receipts in the period, newest first, each with its anomaly."""
    vehicle = _vehicle_or_404(vehicle_id, find_vehicle)
    first, last = domain.resolve_period(start, end, today or _today())
    rows = receipts.in_period(vehicle.id, *_bounds(first, last))
    anomalies = receipts.anomalies_for([r.id for r in rows])
    names: dict[UUID, str] = {}
    result = []
    for row in rows:
        if row.recorded_by not in names:
            names[row.recorded_by] = find_user_name(row.recorded_by)
        user = UserInfo(id=row.recorded_by, full_name=names[row.recorded_by])
        result.append(_to_schema(row, user, _anomaly_schema(anomalies.get(row.id), row, vehicle.plate)))
    return result


def consumption(
    vehicle_id: UUID,
    start: date | None,
    end: date | None,
    receipts: ReceiptStore,
    find_vehicle: VehicleLookup,
) -> schemas.ConsumptionSummary:
    """US-30 AC2, AC3: L/100 km between full tanks in the period, and the all-time baseline."""
    vehicle = _vehicle_or_404(vehicle_id, find_vehicle)
    if start and end and end < start:
        raise DomainError(400, "VALIDATION_ERROR", "`to` cannot be before `from`.")
    history = receipts.for_vehicle(vehicle.id)
    completed = domain.intervals(_fill(r) for r in history)
    spikes = _spike_ids(receipts, history)
    filled_on = {r.id: _local_date(r.filled_at) for r in history}
    shown = [
        i
        for i in completed
        if (start is None or filled_on[i.end_receipt_id] >= start)
        and (end is None or filled_on[i.end_receipt_id] <= end)
    ]
    total_liters = sum((i.liters for i in shown), Decimal(0))
    total_km = sum(i.km for i in shown)
    base = domain.baseline(completed, spikes)
    return schemas.ConsumptionSummary(
        vehicleId=vehicle.id,
        from_=start,
        to=end,
        totalLiters=float(total_liters),
        totalKm=total_km,
        averageLPer100Km=float(domain.round2(total_liters * 100 / total_km)) if total_km else None,
        baselineLPer100Km=float(domain.round2(base)) if base is not None else None,
        segments=[
            schemas.ConsumptionSegment(
                fromKm=i.from_km,
                toKm=i.to_km,
                liters=float(i.liters),
                lPer100Km=float(domain.round2(i.l_per_100km)),
                anomalous=i.end_receipt_id in spikes,
            )
            for i in shown
        ],
    )


# ------------------------------------------------------------------ US-31 · anomaly list


def list_anomalies(
    start: date | None,
    end: date | None,
    vehicle_id: UUID | None,
    receipts: ReceiptStore,
    find_vehicle: VehicleLookup,
    today: date | None = None,
) -> list[schemas.FuelAnomaly]:
    """US-31: flagged receipts of the fleet (or of one vehicle) in the period, newest first."""
    first, last = domain.resolve_period(start, end, today or _today())
    plates: dict[UUID, str] = {}
    result = []
    for anomaly, receipt in receipts.anomalies_in_period(*_bounds(first, last), vehicle_id=vehicle_id):
        if receipt.vehicle_id not in plates:
            vehicle = find_vehicle(receipt.vehicle_id)
            plates[receipt.vehicle_id] = vehicle.plate if vehicle else "?"
        schema = _anomaly_schema(anomaly, receipt, plates[receipt.vehicle_id])
        if schema is not None:
            result.append(schema)
    return result


# ------------------------------------------------------------------ US-32 · trip expenses


def record_expense(
    data: schemas.NewExpense,
    recorded_by: UUID,
    expenses: ExpenseStore,
    find_vehicle: VehicleLookup,
    find_user: UserLookup,
    reservation_exists: ReservationExistsCheck | None = None,
    now: datetime | None = None,
) -> schemas.Expense:
    """US-32 AC1, AC2 · Validate and save a non-fuel trip expense."""
    spent_at_utc = data.spentAt.astimezone(UTC)
    if spent_at_utc > (now or datetime.now(UTC)):
        message = "spentAt cannot be in the future."
        raise DomainError(
            400,
            "VALIDATION_ERROR",
            message,
            errors=[{"field": "spentAt", "message": message}],
        )
    vehicle = _vehicle_or_404(data.vehicleId, find_vehicle)
    if (
        data.reservationId is not None
        and reservation_exists is not None
        and not reservation_exists(data.reservationId)
    ):
        raise DomainError(404, "NOT_FOUND", f"Reservation {data.reservationId} was not found.")
    user = find_user(recorded_by)
    expense = expenses.add(
        Expense(
            id=uuid4(),
            vehicle_id=vehicle.id,
            reservation_id=data.reservationId,
            category=data.category,
            amount=domain.round2(Decimal(str(data.amount))),
            spent_at=spent_at_utc,
            description=data.description,
            recorded_by=recorded_by,
        )
    )
    return _expense_to_schema(expense, user)


def list_expenses(
    start: date | None,
    end: date | None,
    vehicle_id: UUID | None,
    category: schemas.ExpenseCategory | None,
    expenses: ExpenseStore,
    find_user_name: Callable[[UUID], str],
    today: date | None = None,
) -> list[schemas.Expense]:
    """US-32 · Non-fuel expenses in the period, filtered by vehicle and/or category, newest first."""
    first, last = domain.resolve_period(start, end, today or _today())
    start_utc, end_utc = (bound.astimezone(UTC) for bound in _bounds(first, last))
    rows = expenses.in_period(start_utc, end_utc, vehicle_id=vehicle_id, category=category)
    names: dict[UUID, str] = {}
    result = []
    for row in rows:
        if row.recorded_by not in names:
            names[row.recorded_by] = find_user_name(row.recorded_by)
        user = UserInfo(id=row.recorded_by, full_name=names[row.recorded_by])
        result.append(_expense_to_schema(row, user))
    return result


# ------------------------------------------------------------------ helpers


def _vehicle_or_404(vehicle_id: UUID, find_vehicle: VehicleLookup) -> VehicleFuelInfo:
    vehicle = find_vehicle(vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", f"Vehicle {vehicle_id} was not found.")
    return vehicle


def _fill(receipt: FuelReceipt) -> domain.Fill:
    return domain.Fill(receipt.id, receipt.odometer_km, Decimal(receipt.liters), receipt.full_tank)


def _spike_ids(receipts: ReceiptStore, history: list[FuelReceipt]) -> set[UUID]:
    found = receipts.anomalies_for([r.id for r in history])
    return {receipt_id for receipt_id, a in found.items() if a.type == CONSUMPTION_SPIKE}


def _today() -> date:
    return datetime.now(LOCAL_ZONE).date()


def _local_date(moment: datetime) -> date:
    return _as_aware(moment).astimezone(LOCAL_ZONE).date()


def _local(moment: datetime) -> str:
    return _as_aware(moment).astimezone(LOCAL_ZONE).strftime("%d %b %Y, %H:%M")


def _as_aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _bounds(first: date, last: date) -> tuple[datetime, datetime]:
    """Local calendar days [first, last] as a half-open range of instants."""
    return (
        datetime.combine(first, time.min, LOCAL_ZONE),
        datetime.combine(last + timedelta(days=1), time.min, LOCAL_ZONE),
    )


def _litres(value: Decimal) -> str:
    return f"{value.normalize():f}"


def _optional(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def _anomaly_schema(
    anomaly: FuelAnomaly | None, receipt: FuelReceipt, plate: str
) -> schemas.FuelAnomaly | None:
    if anomaly is None:
        return None
    return schemas.FuelAnomaly(
        receiptId=receipt.id,
        vehicleId=receipt.vehicle_id,
        plate=plate,
        type=anomaly.type,  # type: ignore[arg-type]
        measuredLPer100Km=_optional(anomaly.measured_l_per_100km),
        baselineLPer100Km=_optional(anomaly.baseline_l_per_100km),
        deviationPercent=_optional(anomaly.deviation_percent),
        detectedAt=anomaly.detected_at,
    )


def _expense_to_schema(expense: Expense, user: UserInfo) -> schemas.Expense:
    return schemas.Expense(
        id=expense.id,
        vehicleId=expense.vehicle_id,
        reservationId=expense.reservation_id,
        category=expense.category,  # type: ignore[arg-type]
        amount=float(expense.amount),
        spentAt=expense.spent_at,
        description=expense.description,
        recordedBy=schemas.UserSummary(id=user.id, fullName=user.full_name),
    )


def _to_schema(
    receipt: FuelReceipt, user: UserInfo, anomaly: schemas.FuelAnomaly | None = None
) -> schemas.FuelReceipt:
    return schemas.FuelReceipt(
        id=receipt.id,
        vehicleId=receipt.vehicle_id,
        reservationId=receipt.reservation_id,
        liters=float(receipt.liters),
        totalPrice=float(receipt.total_price),
        unitPrice=float(domain.unit_price(Decimal(receipt.liters), Decimal(receipt.total_price))),
        odometerKm=receipt.odometer_km,
        fullTank=receipt.full_tank,
        station=receipt.station,
        filledAt=receipt.filled_at,
        recordedBy=schemas.UserSummary(id=user.id, fullName=user.full_name),
        anomaly=anomaly,
    )
