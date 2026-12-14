"""Connects handover to the other modules, only through their api.py (ADR-002 rule 2).

The reservation functions (`get_reservation`, `activate_reservation`) and the vehicle functions
(`change_vehicle_status`, `update_odometer`) were agreed with their owners but are not merged yet.
They are looked up when called, so this module imports cleanly today and works as soon as they land.
Tests replace this class with a fake through the `get_other_modules` dependency.
"""

from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.handover.service import ReservationInfo, UserInfo, VehicleInfo
from app.modules.identity import api as identity_api
from app.modules.reservation import api as reservation_api
from app.modules.vehicle import api as vehicle_api
from app.shared.problems import DomainError


class ModuleAdapters:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_reservation(self, reservation_id: UUID) -> ReservationInfo | None:
        dto = reservation_api.get_reservation(self._session, reservation_id)
        if dto is None:
            return None
        return ReservationInfo(
            id=dto.id,
            vehicle_id=dto.vehicle_id,
            requester_id=dto.requester_id,
            status=str(dto.status),
            estimated_km=dto.estimated_km,
        )

    def activate_reservation(self, reservation_id: UUID) -> None:
        reservation_api.activate_reservation(self._session, reservation_id)

    def get_vehicle(self, vehicle_id: UUID) -> VehicleInfo | None:
        dto = vehicle_api.get_vehicle(self._session, vehicle_id)
        return (
            None
            if dto is None
            else VehicleInfo(id=dto.id, odometer_km=dto.odometer_km, status=str(dto.status))
        )

    def change_vehicle_status(
        self, vehicle_id: UUID, to_status: str, *, reason: str, changed_by: UUID
    ) -> None:
        vehicle_api.change_vehicle_status(
            self._session, vehicle_id, to_status, reason=reason, changed_by=changed_by
        )

    def update_odometer(self, vehicle_id: UUID, odometer_km: int) -> None:
        vehicle_api.update_odometer(self._session, vehicle_id, odometer_km)

    def get_user(self, user_id: UUID) -> UserInfo:
        user = identity_api.get_user_summary(self._session, user_id)
        if user is None:
            raise DomainError(404, "NOT_FOUND", f"No user with id {user_id}.")
        return UserInfo(id=user.id, full_name=user.full_name)
