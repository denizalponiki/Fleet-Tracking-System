"""Entities, value objects and business rules of the identity module."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from uuid import UUID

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


def validate_license_dates(issued_at: date, expires_at: date, today: date | None = None) -> None:
    reference_today = today or datetime.now(UTC).date()
    errors: list[dict[str, str]] = []
    if expires_at <= issued_at:
        errors.append({"field": "expiresAt", "message": "expiresAt must be after issuedAt."})
    if expires_at < reference_today:
        errors.append({"field": "expiresAt", "message": "expiresAt must not be in the past."})
    if errors:
        detail = f"{len(errors)} field{'s are' if len(errors) != 1 else ' is'} invalid."
        raise DomainError(400, "VALIDATION_ERROR", detail, errors=errors)
