"""Use cases of the reservation module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.maintenance import api as maintenance_api
from app.modules.reservation.domain import Destination, as_utc, validate_reservation_window
from app.modules.reservation.models import ReservationModel
from app.modules.reservation.repository import (
    add_reservation,
    find_overlap,
    get_destination,
    get_reservation,
)
from app.modules.reservation.repository import list_destinations as load_destinations
from app.modules.vehicle import api as vehicle_api
from app.shared.problems import DomainError


@dataclass(frozen=True, slots=True)
class CreatedReservation:
    reservation: ReservationModel
    plate: str
    seat_count: int
    vehicle_type: str
    odometer_km: int
    vehicle_status: str
    requester_name: str
    destination_name: str
    destination_city: str
    distance_km_from_base: int


def _is_overlap_exclusion_error(exc: IntegrityError) -> bool:
    orig = getattr(exc, "orig", None)
    sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    if sqlstate == "23P01":
        return True
    return "ex_reservation_no_overlap" in str(exc)


def list_destinations() -> list[Destination]:
    """Destinations a staff member can choose, each with its distance from the main campus."""
    return load_destinations()


def create_reservation(
    session: Session,
    *,
    requester_id: UUID,
    vehicle_id: UUID,
    destination_id: UUID,
    purpose: str,
    start_at: datetime,
    end_at: datetime,
    estimated_km: int,
    seats_needed: int,
    allow_ride_sharing: bool,
) -> CreatedReservation:
    """US-20. The server repeats the safety checks and does not trust the client's choice."""
    start_at, end_at = as_utc(start_at), as_utc(end_at)
    validate_reservation_window(start_at, end_at)
    destination = get_destination(session, destination_id)
    if destination is None:
        raise DomainError(404, "NOT_FOUND", "No destination exists with this id.")
    vehicle = vehicle_api.get_vehicle(session, vehicle_id)
    if vehicle is None:
        raise DomainError(404, "NOT_FOUND", "No vehicle exists with this id.")
    requester = identity_api.get_user_summary(session, requester_id)
    if requester is None:
        raise DomainError(404, "NOT_FOUND", "No user exists with this id.")
    if seats_needed > vehicle.seat_count:
        raise DomainError(
            422,
            "SEAT_CAPACITY_EXCEEDED",
            f"{vehicle.plate} has {vehicle.seat_count} seats; {seats_needed} are needed.",
        )
    eligibility = identity_api.check_driver_eligibility(
        session, requester_id, vehicle_id, vehicle.required_license_class, end_at
    )
    if not eligibility.eligible:
        if eligibility.reasons:
            reason = eligibility.reasons[0]
            raise DomainError(422, reason.code, reason.message)
        raise DomainError(422, "LICENSE_CLASS_MISMATCH", "The driver is not eligible for this vehicle.")
    maintenance = maintenance_api.assess_for_trip(session, vehicle_id, estimated_km, end_at)
    if maintenance.blocks:
        raise DomainError(409, "VEHICLE_MAINTENANCE_DUE", maintenance.blocks[0].message)
    if find_overlap(session, vehicle_id, start_at, end_at) is not None:
        raise DomainError(409, "RESERVATION_CONFLICT", f"{vehicle.plate} is already reserved in this period.")
    if vehicle.status != "AVAILABLE":
        raise DomainError(409, "VEHICLE_UNAVAILABLE", f"{vehicle.plate} is {vehicle.status}.")
    reservation = ReservationModel(
        id=uuid4(),
        vehicle_id=vehicle_id,
        requester_id=requester_id,
        destination_id=destination_id,
        purpose=purpose,
        start_at=start_at,
        end_at=end_at,
        estimated_km=estimated_km,
        seats_needed=seats_needed,
        allow_ride_sharing=allow_ride_sharing,
        status="CONFIRMED",
        created_at=datetime.now(UTC),
    )
    try:
        add_reservation(session, reservation)
    except IntegrityError as exc:
        if _is_overlap_exclusion_error(exc):
            raise DomainError(
                409, "RESERVATION_CONFLICT", f"{vehicle.plate} is already reserved in this period."
            ) from exc
        raise
    return CreatedReservation(
        reservation=reservation,
        plate=vehicle.plate,
        seat_count=vehicle.seat_count,
        vehicle_type=vehicle.type,
        odometer_km=vehicle.odometer_km,
        vehicle_status=vehicle.status,
        requester_name=requester.full_name,
        destination_name=destination.name,
        destination_city=destination.city,
        distance_km_from_base=destination.distance_km_from_base,
    )


def find_reservation(session: Session, reservation_id: UUID) -> ReservationModel | None:
    return get_reservation(session, reservation_id)


def activate_reservation(session: Session, reservation_id: UUID) -> ReservationModel:
    """US-26 (SD-5): move a CONFIRMED reservation to ACTIVE at pickup."""
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", f"No reservation with id {reservation_id}.")
    if reservation.status != "CONFIRMED":
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            f"Only a CONFIRMED reservation can be activated; current status is {reservation.status}.",
        )
    reservation.status = "ACTIVE"
    session.flush()
    return reservation


def complete_reservation(session: Session, reservation_id: UUID) -> ReservationModel:
    """US-27 (SD-6): move an ACTIVE reservation to COMPLETED at return."""
    reservation = get_reservation(session, reservation_id)
    if reservation is None:
        raise DomainError(404, "NOT_FOUND", f"No reservation with id {reservation_id}.")
    if reservation.status != "ACTIVE":
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            f"Only an ACTIVE reservation can be completed; current status is {reservation.status}.",
        )
    reservation.status = "COMPLETED"
    session.flush()
    return reservation
