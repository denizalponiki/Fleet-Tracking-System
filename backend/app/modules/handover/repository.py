"""SQLAlchemy queries for the handover module's own tables (docs/uml/er_diagram.md §3)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.handover.models import DamageReportModel, HandoverRecordModel


class HandoverRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, record: HandoverRecordModel) -> HandoverRecordModel:
        """Stage the record and its items; the request's unit of work commits them (ADR-002 rule 5)."""
        self._session.add(record)
        self._session.flush()
        return record

    def find(self, reservation_id: UUID, handover_type: str) -> HandoverRecordModel | None:
        """The PICKUP or RETURN record of a reservation; UNIQUE (reservation_id, type) allows one."""
        query = select(HandoverRecordModel).where(
            HandoverRecordModel.reservation_id == reservation_id, HandoverRecordModel.type == handover_type
        )
        return self._session.scalars(query).one_or_none()

    def add_damage(self, damage: DamageReportModel) -> DamageReportModel:
        """Stage a damage reported outside a handover (US-28)."""
        self._session.add(damage)
        self._session.flush()
        return damage

    def list_damages(self, vehicle_id: UUID) -> list[DamageReportModel]:
        """Every damage of the vehicle, reported on its own or in a return, newest first (US-28 AC2)."""
        query = (
            select(DamageReportModel)
            .where(DamageReportModel.vehicle_id == vehicle_id)
            .order_by(DamageReportModel.reported_at.desc(), DamageReportModel.id)
        )
        return list(self._session.scalars(query))

    def has_severe_damage_since(self, vehicle_id: UUID, since: datetime) -> bool:
        """True if a SEVERE damage was reported for the vehicle at or after `since` (SM-1)."""
        query = (
            select(DamageReportModel.id)
            .where(
                DamageReportModel.vehicle_id == vehicle_id,
                DamageReportModel.severity == "SEVERE",
                DamageReportModel.reported_at >= since,
            )
            .limit(1)
        )
        return self._session.scalar(query) is not None
