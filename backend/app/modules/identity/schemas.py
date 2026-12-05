"""Pydantic request/response models of the identity module (docs/openapi.yaml tags: auth, drivers)."""

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.shared.security import Role

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Must be a valid email address.")
        return cleaned


class UserResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: UUID
    email: str
    full_name: str = Field(alias="fullName", serialization_alias="fullName")
    role: Role
    department: str | None = None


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
