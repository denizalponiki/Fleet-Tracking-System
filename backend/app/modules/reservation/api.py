"""Public facade of the reservation module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.reservation.service import Recommendation
from app.modules.reservation.service import recommend as recommend_trip


def recommend(
    *,
    driver_id: UUID,
    start_at: datetime,
    end_at: datetime,
    seats: int,
    estimated_km: int,
    destination_id: UUID | None = None,
    session: Session | None = None,
) -> Recommendation:
    """US-19. Other modules ask here; they do not import the recommendation service."""
    return recommend_trip(
        driver_id=driver_id,
        start_at=start_at,
        end_at=end_at,
        seats=seats,
        estimated_km=estimated_km,
        destination_id=destination_id,
        session=session,
    )
