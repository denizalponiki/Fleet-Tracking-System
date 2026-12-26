"""Public facade of the handover module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from collections import defaultdict
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.modules.handover.events import TripCompletedEvent
from app.modules.handover.models import HandoverRecordModel
from app.modules.reservation.api import vehicles_for_trips

__all__ = ["TripCompletedEvent", "completed_distances"]


def completed_distances(
    session: Session, start: datetime, end: datetime
) -> tuple[dict[UUID, int], dict[UUID, int]]:
    """Actual kilometres attributed to the date of return, by vehicle and reservation."""
    pickup = aliased(HandoverRecordModel)
    ret = HandoverRecordModel
    query = (
        select(ret.reservation_id, ret.odometer_km - pickup.odometer_km)
        .join(pickup, pickup.reservation_id == ret.reservation_id)
        .where(ret.type == "RETURN", pickup.type == "PICKUP", ret.recorded_at >= start, ret.recorded_at < end)
    )
    distances = dict(session.execute(query).all())
    totals = defaultdict(int)
    if distances:
        for trip, vehicle in vehicles_for_trips(session, list(distances)).items():
            totals[vehicle] += distances[trip]
    return dict(totals), distances
