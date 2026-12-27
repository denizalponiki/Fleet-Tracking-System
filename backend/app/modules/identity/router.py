"""HTTP routes of the identity module (OpenAPI tags: auth, drivers)."""

import math
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.modules.identity import service
from app.modules.identity.domain import DriverProfileDTO, LicenseDTO, UserDTO
from app.modules.identity.schemas import (
    DriverProfileResponse,
    LicenseResponse,
    LoginRequest,
    NewLicenseRequest,
    NewUserRequest,
    PageMeta,
    ResetPasswordRequest,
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


def _license_response(dto: LicenseDTO) -> LicenseResponse:
    return LicenseResponse(
        id=dto.id,
        licenseClass=dto.license_class,
        licenseNumber=dto.license_number,
        issuedAt=dto.issued_at,
        expiresAt=dto.expires_at,
        verified=dto.verified,
    )


def _driver_profile_response(dto: DriverProfileDTO) -> DriverProfileResponse:
    return DriverProfileResponse(
        userId=dto.user_id,
        fullName=dto.full_name,
        phone=dto.phone,
        employeeNo=dto.employee_no,
        canDrive=dto.can_drive,
        licenses=[_license_response(item) for item in dto.licenses],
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


@router.put(
    "/users/{userId}/password",
    operation_id="resetUserPassword",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["auth"],
)
def reset_user_password(
    userId: UUID,
    body: ResetPasswordRequest,
    _manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    service.reset_user_password(
        session=session,
        user_id=userId,
        new_password=body.password,
    )


@router.get(
    "/drivers/{driverId}",
    operation_id="getDriverProfile",
    response_model=DriverProfileResponse,
    response_model_exclude_none=True,
    tags=["drivers"],
)
def get_driver_profile(
    driverId: UUID,
    actor: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> DriverProfileResponse:
    profile = service.get_driver_profile(session, actor=actor, driver_id=driverId)
    return _driver_profile_response(profile)


@router.get(
    "/drivers/{driverId}/licenses",
    operation_id="listDriverLicenses",
    response_model=list[LicenseResponse],
    response_model_exclude_none=True,
    tags=["drivers"],
)
def list_driver_licenses(
    driverId: UUID,
    actor: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> list[LicenseResponse]:
    licenses = service.list_driver_licenses(session, actor=actor, driver_id=driverId)
    return [_license_response(item) for item in licenses]


@router.post(
    "/drivers/{driverId}/licenses",
    operation_id="addDriverLicense",
    status_code=status.HTTP_201_CREATED,
    response_model=LicenseResponse,
    response_model_exclude_none=True,
    tags=["drivers"],
)
def add_driver_license(
    driverId: UUID,
    body: NewLicenseRequest,
    actor: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> LicenseResponse:
    created = service.add_driver_license(
        session=session,
        actor=actor,
        driver_id=driverId,
        license_class=body.license_class,
        license_number=body.license_number,
        issued_at=body.issued_at,
        expires_at=body.expires_at,
    )
    return _license_response(created)


@router.post(
    "/drivers/{driverId}/licenses/{licenseId}/verify",
    operation_id="verifyDriverLicense",
    response_model=LicenseResponse,
    response_model_exclude_none=True,
    tags=["drivers"],
)
def verify_driver_license(
    driverId: UUID,
    licenseId: UUID,
    manager: Annotated[CurrentUser, Depends(require_role(Role.FLEET_MANAGER))],
    session: Annotated[Session, Depends(get_session)],
) -> LicenseResponse:
    verified = service.verify_driver_license(
        session=session,
        manager=manager,
        driver_id=driverId,
        license_id=licenseId,
    )
    return _license_response(verified)


@router.get(
    "/drivers/{driverId}/eligibility",
    operation_id="checkDriverEligibility",
    tags=["drivers"],
)
def check_driver_eligibility(
    driverId: UUID,
    vehicleId: Annotated[UUID, Query()],
    endAt: Annotated[str, Query()],
    actor: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    from datetime import datetime

    from app.modules.identity.schemas import DriverEligibilityResponse, ReasonResponse
    from app.shared.problems import DomainError

    try:
        parsed_end_at = datetime.fromisoformat(endAt.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DomainError(
            400,
            "VALIDATION_ERROR",
            "1 field is invalid.",
            errors=[{"field": "endAt", "message": "endAt must be a valid ISO 8601 date-time."}],
        ) from exc

    result = service.check_driver_eligibility(
        session=session,
        actor=actor,
        driver_id=driverId,
        vehicle_id=vehicleId,
        end_at=parsed_end_at,
    )
    return DriverEligibilityResponse(
        driverId=result.driver_id,
        vehicleId=result.vehicle_id,
        eligible=result.eligible,
        reasons=[ReasonResponse(code=r.code, message=r.message) for r in result.reasons],
    )
