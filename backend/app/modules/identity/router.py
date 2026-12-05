"""HTTP routes of the identity module (OpenAPI tags: auth, drivers)."""

import math
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.modules.identity import service
from app.modules.identity.domain import UserDTO
from app.modules.identity.schemas import (
    LoginRequest,
    NewUserRequest,
    PageMeta,
    TokenResponse,
    UserPageResponse,
    UserResponse,
)
from app.shared.db import get_session
from app.shared.security import CurrentUser, Role, current_user, require_role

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


@router.get(
    "/users",
    operation_id="listUsers",
    response_model=UserPageResponse,
    response_model_exclude_none=True,
    tags=["auth"],
)
def list_users(
    _manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
    role: Annotated[Role | None, Query()] = None,
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> UserPageResponse:
    users, total = service.list_users(session, role=role, page=page, size=size)
    total_pages = math.ceil(total / size) if total > 0 else 0
    return UserPageResponse(
        content=[_user_response(u) for u in users],
        page=PageMeta(
            page=page,
            size=size,
            totalElements=total,
            totalPages=total_pages,
        ),
    )


@router.post(
    "/users",
    operation_id="createUser",
    status_code=status.HTTP_201_CREATED,
    response_model=UserResponse,
    response_model_exclude_none=True,
    tags=["auth"],
)
def create_user(
    body: NewUserRequest,
    _manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
) -> UserResponse:
    created = service.create_user(
        session=session,
        email=body.email,
        full_name=body.full_name,
        role=body.role,
        password=body.password,
        department=body.department,
    )
    return _user_response(created)
