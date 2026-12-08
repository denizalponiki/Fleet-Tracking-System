"""HTTP routes of the reservation module (OpenAPI tags: reservations, locations).

Each route uses the operationId from docs/openapi.yaml and is guarded with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.reservation.api import list_locations as list_location_views
from app.modules.reservation.schemas import Location
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["reservations", "locations"])


@router.get(
    "/locations",
    operation_id="listLocations",
    summary="List trip destinations and their distance from the main campus",
    response_model=list[Location],
)
def list_locations(_user: Annotated[CurrentUser, Depends(current_user)]) -> list[Location]:
    return [
        Location(
            id=item.id,
            name=item.name,
            city=item.city,
            distanceKmFromBase=item.distance_km_from_base,
        )
        for item in list_location_views()
    ]
