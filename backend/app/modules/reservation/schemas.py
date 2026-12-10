"""Pydantic request/response models of the reservation module. They must match docs/openapi.yaml (tags: reservations, locations)."""

from uuid import UUID

from pydantic import BaseModel


class Location(BaseModel):
    """Location schema: id, name, city, distanceKmFromBase."""

    id: UUID
    name: str
    city: str
    distanceKmFromBase: int
