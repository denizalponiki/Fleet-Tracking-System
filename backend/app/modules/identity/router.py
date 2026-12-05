"""HTTP routes of the identity module (OpenAPI tags: auth, drivers)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.identity import service
from app.modules.identity.domain import UserDTO
from app.modules.identity.schemas import LoginRequest, TokenResponse, UserResponse
from app.shared.db import get_session
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["auth", "drivers"])


def _user_response(dto: UserDTO) -> UserResponse:
    return UserResponse(
        id=dto.id,
        email=dto.email,
        fullName=dto.full_name,
        role=dto.role,
        department=dto.department,
    )


@router.post(
    "/auth/login",
    operation_id="login",
    response_model=TokenResponse,
    response_model_exclude_none=True,
    tags=["auth"],
)
def login(
    body: LoginRequest,
    session: Annotated[Session, Depends(get_session)],
) -> TokenResponse:
    token, expires_in, user = service.authenticate_user(session, body.email, body.password)
    return TokenResponse(
        accessToken=token,
        tokenType="Bearer",
        expiresIn=expires_in,
        user=_user_response(user),
    )


@router.get(
    "/me",
    operation_id="getCurrentUser",
    response_model=UserResponse,
    response_model_exclude_none=True,
    tags=["auth"],
)
def get_me(
    user: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> UserResponse:
    profile = service.get_current_user_profile(session, user.id)
    return _user_response(profile)
