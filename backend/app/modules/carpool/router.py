"""HTTP routes of the carpool module (OpenAPI tags: carpool)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.modules.reservation import api as reservation_api
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["carpool"])


@router.delete(
    "/reservations/{reservationId}/passengers/{userId}",
    operation_id="leaveRide",
    status_code=204,
)
def leave_ride(
    reservationId: UUID,
    userId: UUID,
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    reservation_api.remove_passenger(
        session,
        reservation_id=reservationId,
        passenger_id=userId,
        actor_id=user.id,
        actor_role=user.role,
    )
    return Response(status_code=204)
