"""Public facade of the identity module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import service
from app.modules.identity.domain import (
    DriverEligibilityDTO,
    EligibilityReasonDTO,
    LicenseClass,
    UserDTO,
)


def get_user_summary(session: Session, user_id: UUID) -> UserDTO | None:
    """Return a plain UserDTO for cross-module read access, or None if not found."""
    return service.find_user_by_id(session, user_id)


def check_driver_eligibility(
    session: Session,
    driver_id: UUID,
    vehicle_id: UUID,
    required_license_class: LicenseClass | str,
    end_at: datetime,
) -> DriverEligibilityDTO:
    """Cross-module eligibility check used by reservation (US-19, US-20)."""
    return service.evaluate_eligibility_for_class(
        session=session,
        driver_id=driver_id,
        vehicle_id=vehicle_id,
        required_license_class=required_license_class,
        end_at=end_at,
    )


__all__ = [
    "DriverEligibilityDTO",
    "EligibilityReasonDTO",
    "LicenseClass",
    "UserDTO",
    "check_driver_eligibility",
    "get_user_summary",
]
