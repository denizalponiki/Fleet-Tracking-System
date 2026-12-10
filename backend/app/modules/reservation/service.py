"""Use cases of the reservation module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import api as identity_api
from app.modules.maintenance import api as maintenance_api
from app.modules.reservation.domain import (
    ClassifiedVehicle,
    Destination,
    Reason,
    VehicleCandidate,
    as_utc,
    classify_vehicle,
    validate_trip_window,
)
from app.modules.reservation.repository import has_overlap
from app.modules.reservation.repository import list_destinations as load_destinations
from app.modules.vehicle import api as vehicle_api


@dataclass(frozen=True, slots=True)
class Recommendation:
    start_at: datetime
    end_at: datetime
    seats: int
    estimated_km: int
    destination_id: UUID | None
    recommended: tuple[ClassifiedVehicle, ...]
    blocked: tuple[ClassifiedVehicle, ...]


def list_destinations() -> list[Destination]:
    """Destinations a staff member can choose, each with its distance from the main campus."""
    return load_destinations()


def recommend(
    *,
    session: Session,
    driver_id: UUID,
    start_at: datetime,
    end_at: datetime,
    seats: int,
    estimated_km: int,
    destination_id: UUID | None = None,
) -> Recommendation:
    """US-19: recommend vehicles that pass every rule, and list the others with reasons."""
    validate_trip_window(start_at, end_at)
    start_utc, end_utc = as_utc(start_at), as_utc(end_at)
    recommended: list[ClassifiedVehicle] = []
    blocked: list[ClassifiedVehicle] = []
    for summary in vehicle_api.list_vehicles(session):
        vehicle = VehicleCandidate(
            id=summary.id,
            plate=summary.plate,
            type=summary.type,
            seat_count=summary.seat_count,
            odometer_km=summary.odometer_km,
            status=summary.status,
            required_license_class=summary.required_license_class,
        )
        eligibility = identity_api.check_driver_eligibility(
            session,
            driver_id,
            vehicle.id,
            vehicle.required_license_class,
            end_utc,
        )
        maintenance = maintenance_api.assess_for_trip(session, vehicle.id, estimated_km, end_utc)
        classified = classify_vehicle(
            vehicle,
            seats=seats,
            overlaps=has_overlap(session, vehicle.id, start_utc, end_utc),
            eligible=eligibility.eligible,
            eligibility_reasons=tuple(Reason(reason.code, reason.message) for reason in eligibility.reasons),
            maintenance_blocks=tuple(Reason(finding.code, finding.message) for finding in maintenance.blocks),
            maintenance_warnings=tuple(
                Reason(finding.code, finding.message) for finding in maintenance.warnings
            ),
        )
        if classified.blocked:
            blocked.append(classified)
        else:
            recommended.append(classified)
    recommended.sort(key=lambda item: (-item.score, item.vehicle.plate))
    return Recommendation(
        start_at=start_at,
        end_at=end_at,
        seats=seats,
        estimated_km=estimated_km,
        destination_id=destination_id,
        recommended=tuple(recommended),
        blocked=tuple(blocked),
    )
