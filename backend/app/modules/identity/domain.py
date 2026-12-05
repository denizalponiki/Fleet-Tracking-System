"""Entities, value objects and business rules of the identity module."""

from dataclasses import dataclass
from uuid import UUID

from app.shared.problems import DomainError
from app.shared.security import Role


@dataclass(frozen=True)
class UserDTO:
    id: UUID
    email: str
    full_name: str
    role: Role
    department: str | None = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def invalid_credentials_error() -> DomainError:
    return DomainError(401, "INVALID_CREDENTIALS", "The email or password is incorrect.")


def duplicate_email_error(email: str) -> DomainError:
    return DomainError(409, "DUPLICATE_EMAIL", f"A user with {email} already exists.")
