"""Pydantic request/response models of the identity module (docs/openapi.yaml tags: auth, drivers)."""

import re
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.identity.domain import LicenseClass
from app.shared.security import Role

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LICENSE_NUMBER_RE = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9 -]+")


def _validate_email_str(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Must be a valid email address.")
    return cleaned


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _validate_email_str(value)


class NewUserRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    email: str
    full_name: str = Field(alias="fullName", min_length=2, max_length=100)
    role: Role
    department: str | None = Field(default=None, max_length=100)
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _validate_email_str(value)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("fullName must be at least 2 non-whitespace characters.")
        return cleaned


class ResetPasswordRequest(BaseModel):
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def validate_password_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("password must not be blank.")
        return value


class UserResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: UUID
    email: str
    full_name: str = Field(alias="fullName", serialization_alias="fullName")
    role: Role
    department: str | None = None


class PageMeta(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    page: int = Field(ge=0)
    size: int = Field(ge=1)
    total_elements: int = Field(alias="totalElements", serialization_alias="totalElements", ge=0)
    total_pages: int = Field(alias="totalPages", serialization_alias="totalPages", ge=0)


class UserPageResponse(BaseModel):
    content: list[UserResponse]
    page: PageMeta


class TokenResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    access_token: str = Field(alias="accessToken", serialization_alias="accessToken")
    token_type: Literal["Bearer"] = Field(
        default="Bearer",
        alias="tokenType",
        serialization_alias="tokenType",
    )
    expires_in: int = Field(alias="expiresIn", serialization_alias="expiresIn")
    user: UserResponse


class NewLicenseRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    license_class: LicenseClass = Field(alias="licenseClass")
    license_number: str = Field(alias="licenseNumber", min_length=3, max_length=20)
    issued_at: date = Field(alias="issuedAt")
    expires_at: date = Field(alias="expiresAt")

    @field_validator("license_number")
    @classmethod
    def validate_license_number(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3 or len(cleaned) > 20:
            raise ValueError("licenseNumber must be between 3 and 20 characters.")
        if not _LICENSE_NUMBER_RE.fullmatch(cleaned) or not any(ch.isalnum() for ch in cleaned):
            raise ValueError("licenseNumber may only contain letters, digits, spaces, and hyphens.")
        return cleaned


class LicenseResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    license_class: LicenseClass = Field(alias="licenseClass", serialization_alias="licenseClass")
    license_number: str = Field(alias="licenseNumber", serialization_alias="licenseNumber")
    issued_at: date = Field(alias="issuedAt", serialization_alias="issuedAt")
    expires_at: date = Field(alias="expiresAt", serialization_alias="expiresAt")
    verified: bool


class DriverProfileResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: UUID = Field(alias="userId", serialization_alias="userId")
    full_name: str = Field(alias="fullName", serialization_alias="fullName")
    phone: str | None = None
    employee_no: str | None = Field(default=None, alias="employeeNo", serialization_alias="employeeNo")
    can_drive: bool = Field(alias="canDrive", serialization_alias="canDrive")
    licenses: list[LicenseResponse]


class ReasonResponse(BaseModel):
    code: str
    message: str


class DriverEligibilityResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    driver_id: UUID = Field(alias="driverId", serialization_alias="driverId")
    vehicle_id: UUID = Field(alias="vehicleId", serialization_alias="vehicleId")
    eligible: bool
    reasons: list[ReasonResponse]
