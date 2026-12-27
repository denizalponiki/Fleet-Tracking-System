"""SQLAlchemy queries for the fuel module's own tables (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.fuel.models import Expense, FuelAnomaly, FuelReceipt


class FuelReceiptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, receipt: FuelReceipt) -> FuelReceipt:
        """Stage the receipt; the request's unit of work commits it (ADR-002 rule 5)."""
        self._session.add(receipt)
        self._session.flush()
        return receipt

    def add_anomaly(self, anomaly: FuelAnomaly) -> FuelAnomaly:
        self._session.add(anomaly)
        self._session.flush()
        return anomaly

    def for_vehicle(self, vehicle_id: UUID) -> list[FuelReceipt]:
        """Every receipt of the vehicle in mileage order: the consumption rules need its whole history."""
        return list(
            self._session.scalars(
                select(FuelReceipt)
                .where(FuelReceipt.vehicle_id == vehicle_id)
                .order_by(FuelReceipt.odometer_km, FuelReceipt.filled_at)
            )
        )

    def last_odometer_km(self, vehicle_id: UUID) -> int | None:
        return self._session.scalar(
            select(func.max(FuelReceipt.odometer_km)).where(FuelReceipt.vehicle_id == vehicle_id)
        )

    def find_duplicate(
        self, vehicle_id: UUID, odometer_km: int, liters: Decimal, total_price: Decimal
    ) -> FuelReceipt | None:
        return self._session.scalars(
            select(FuelReceipt).where(
                FuelReceipt.vehicle_id == vehicle_id,
                FuelReceipt.odometer_km == odometer_km,
                FuelReceipt.liters == liters,
                FuelReceipt.total_price == total_price,
            )
        ).first()

    def in_period(self, vehicle_id: UUID, start: datetime, end: datetime) -> list[FuelReceipt]:
        """Receipts filled in [start, end), newest first."""
        return list(
            self._session.scalars(
                select(FuelReceipt)
                .where(
                    FuelReceipt.vehicle_id == vehicle_id,
                    FuelReceipt.filled_at >= start,
                    FuelReceipt.filled_at < end,
                )
                .order_by(FuelReceipt.filled_at.desc())
            )
        )

    def anomalies_for(self, receipt_ids: list[UUID]) -> dict[UUID, FuelAnomaly]:
        if not receipt_ids:
            return {}
        rows = self._session.scalars(select(FuelAnomaly).where(FuelAnomaly.receipt_id.in_(receipt_ids)))
        return {row.receipt_id: row for row in rows}

    def anomalies_in_period(
        self, start: datetime, end: datetime, vehicle_id: UUID | None = None
    ) -> list[tuple[FuelAnomaly, FuelReceipt]]:
        """Anomalies whose receipt was filled in [start, end), newest first."""
        query = (
            select(FuelAnomaly, FuelReceipt)
            .join(FuelReceipt, FuelReceipt.id == FuelAnomaly.receipt_id)
            .where(FuelReceipt.filled_at >= start, FuelReceipt.filled_at < end)
            .order_by(FuelReceipt.filled_at.desc())
        )
        if vehicle_id is not None:
            query = query.where(FuelReceipt.vehicle_id == vehicle_id)
        return [(anomaly, receipt) for anomaly, receipt in self._session.execute(query)]


class ExpenseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, expense: Expense) -> Expense:
        """Stage the expense; the request's unit of work commits it (ADR-002 rule 5)."""
        self._session.add(expense)
        self._session.flush()
        return expense

    def in_period(
        self,
        start: datetime,
        end: datetime,
        *,
        vehicle_id: UUID | None = None,
        category: str | None = None,
    ) -> list[Expense]:
        """Expenses spent in [start, end), newest first."""
        query = (
            select(Expense)
            .where(Expense.spent_at >= start, Expense.spent_at < end)
            .order_by(Expense.spent_at.desc())
        )
        if vehicle_id is not None:
            query = query.where(Expense.vehicle_id == vehicle_id)
        if category is not None:
            query = query.where(Expense.category == category)
        return list(self._session.scalars(query))
