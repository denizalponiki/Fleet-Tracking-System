
"""Entities, value objects and business rules of the identity module."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from uuid import UUID
from zoneinfo import ZoneInfo

from app.shared.problems import DomainError
from app.shared.security import Role


class LicenseClass(StrEnum):
    B = "B"
    BE = "BE"
    C1 = "C1"
    C = "C"
    D1 = "D1"
    D = "D"


@dataclass(frozen=True)
class UserDTO:
    id: UUID
    email: str
    full_name: str
    role: Role
    department: str | None = None


@dataclass(frozen=True)
class LicenseDTO:
    id: UUID
    driver_id: UUID
    license_class: LicenseClass
    license_number: str
    issued_at: date
    expires_at: date
    verified: bool
    verified_by: UUID | None = None
    verified_at: datetime | None = None


@dataclass(frozen=True)
class DriverProfileDTO:
    user_id: UUID
    full_name: str
    phone: str | None = None
    employee_no: str | None = None
    licenses: list[LicenseDTO] = field(default_factory=list)

    @property
    def can_drive(self) -> bool:
        today = datetime.now(UTC).date()
        return any(lic.verified and lic.expires_at >= today for lic in self.licenses)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_license_number(license_number: str) -> str:
    return license_number.strip().upper()


def invalid_credentials_error() -> DomainError:
    return DomainError(401, "INVALID_CREDENTIALS", "The email or password is incorrect.")


def duplicate_email_error(email: str) -> DomainError:
    return DomainError(409, "DUPLICATE_EMAIL", f"A user with {email} already exists.")


def duplicate_license_number_error(license_number: str) -> DomainError:
    return DomainError(
        409,
        "DUPLICATE_LICENSE",
        f"Licence number {license_number} is already registered.",
    )


def duplicate_license_class_error(license_class: LicenseClass, expires_at: date) -> DomainError:
    return DomainError(
        409,
        "DUPLICATE_LICENSE",
        f"The driver already has a valid class {license_class.value} licence on file (expires {expires_at.isoformat()}).",
    )


MIN_LICENSE_YEAR = 1950
MAX_LICENSE_YEAR = 2100


def validate_license_dates(issued_at: date, expires_at: date, today: date | None = None) -> None:
    reference_today = today or datetime.now(UTC).date()
    errors: list[dict[str, str]] = []
    if issued_at.year < MIN_LICENSE_YEAR or issued_at.year > MAX_LICENSE_YEAR:
        errors.append(
            {
                "field": "issuedAt",
                "message": f"issuedAt year must be between {MIN_LICENSE_YEAR} and {MAX_LICENSE_YEAR}.",
            }
        )
    if expires_at.year < MIN_LICENSE_YEAR or expires_at.year > MAX_LICENSE_YEAR:
        errors.append(
            {
                "field": "expiresAt",
                "message": f"expiresAt year must be between {MIN_LICENSE_YEAR} and {MAX_LICENSE_YEAR}.",
            }
        )
    if expires_at <= issued_at:
        errors.append({"field": "expiresAt", "message": "expiresAt must be after issuedAt."})
    if expires_at < reference_today:
        errors.append({"field": "expiresAt", "message": "expiresAt must not be in the past."})
    if errors:
        detail = f"{len(errors)} field{'s are' if len(errors) != 1 else ' is'} invalid."
        raise DomainError(400, "VALIDATION_ERROR", detail, errors=errors)


LICENSE_COVERAGE: dict[LicenseClass, set[LicenseClass]] = {
    LicenseClass.B: {LicenseClass.B},
    LicenseClass.BE: {LicenseClass.B, LicenseClass.BE},
    LicenseClass.C1: {LicenseClass.B, LicenseClass.C1},
    LicenseClass.C: {LicenseClass.B, LicenseClass.C1, LicenseClass.C},
    LicenseClass.D1: {LicenseClass.B, LicenseClass.D1},
    LicenseClass.D: {LicenseClass.B, LicenseClass.D1, LicenseClass.D},
}


@dataclass(frozen=True)
class EligibilityReasonDTO:
    code: str
    message: str


@dataclass(frozen=True)
class DriverEligibilityDTO:
    driver_id: UUID
    vehicle_id: UUID
    eligible: bool
    reasons: list[EligibilityReasonDTO] = field(default_factory=list)


def license_covers_class(held: LicenseClass, required: LicenseClass) -> bool:
    return required in LICENSE_COVERAGE.get(held, {held})


def evaluate_driver_eligibility(
    driver_id: UUID,
    vehicle_id: UUID,
    required_class: LicenseClass,
    end_at: datetime,
    licenses: list[LicenseDTO],
) -> DriverEligibilityDTO:
    trip_end_date = (end_at.astimezone(ZoneInfo("Europe/Istanbul")) if end_at.tzinfo is not None else end_at).date()
    verified_licenses = [lic for lic in licenses if lic.verified]

    if not verified_licenses:
        return DriverEligibilityDTO(
            driver_id=driver_id,
            vehicle_id=vehicle_id,
            eligible=False,
            reasons=[
                EligibilityReasonDTO(
                    code="LICENSE_CLASS_MISMATCH",
                    message=f"No verified class {required_class.value} licence is on file for this driver.",
                )
            ],
        )

    matching_class = [lic for lic in verified_licenses if license_covers_class(lic.license_class, required_class)]
    if not matching_class:
        return DriverEligibilityDTO(
            driver_id=driver_id,
            vehicle_id=vehicle_id,
            eligible=False,
            reasons=[
                EligibilityReasonDTO(
                    code="LICENSE_CLASS_MISMATCH",
                    message=f"The vehicle requires a verified class {required_class.value} licence.",
                )
            ],
        )

    if any(lic.expires_at >= trip_end_date for lic in matching_class):
        return DriverEligibilityDTO(
            driver_id=driver_id,
            vehicle_id=vehicle_id,
            eligible=True,
            reasons=[],
        )

    latest = max(matching_class, key=lambda lic: lic.expires_at)
    return DriverEligibilityDTO(
        driver_id=driver_id,
        vehicle_id=vehicle_id,
        eligible=False,
        reasons=[
            EligibilityReasonDTO(
                code="LICENSE_EXPIRED",
                message=(
                    f"The class {latest.license_class.value} licence expires on "
                    f"{latest.expires_at.isoformat()}; the trip ends on {trip_end_date.isoformat()}."
                ),
            )
        ],
    )
