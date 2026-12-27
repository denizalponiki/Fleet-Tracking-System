"""Use cases of the identity module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.identity import repository
from app.modules.identity.domain import (
    DriverProfileDTO,
    LicenseClass,
    LicenseDTO,
    UserDTO,
    duplicate_email_error,
    duplicate_license_class_error,
    duplicate_license_number_error,
    invalid_credentials_error,
    normalize_email,
    normalize_license_number,
    validate_license_dates,
)
from app.modules.identity.models import DriverProfileModel, DrivingLicenseModel, UserModel
from app.shared.config import get_settings
from app.shared.problems import DomainError
from app.shared.security import CurrentUser, Role, hash_password, issue_token, verify_password


def _to_user_dto(model: UserModel) -> UserDTO:
    return UserDTO(
        id=model.id,
        email=model.email,
        full_name=model.full_name,
        role=Role(model.role),
        department=model.department,
    )


def _to_license_dto(model: DrivingLicenseModel) -> LicenseDTO:
    return LicenseDTO(
        id=model.id,
        driver_id=model.driver_id,
        license_class=LicenseClass(model.license_class),
        license_number=model.license_number,
        issued_at=model.issued_at,
        expires_at=model.expires_at,
        verified=model.verified,
        verified_by=model.verified_by,
        verified_at=model.verified_at,
    )


def _authorize_driver_access(actor: CurrentUser, driver_id: UUID) -> None:
    if actor.role == Role.FLEET_MANAGER or actor.id == driver_id:
        return
    raise DomainError(403, "FORBIDDEN", "You are not allowed to access this driver's data.")


def authenticate_user(session: Session, email: str, password: str) -> tuple[str, int, UserDTO]:
    normalized = normalize_email(email)
    user = repository.get_user_by_email(session, normalized)
    if user is None or not verify_password(password, user.password_hash):
        raise invalid_credentials_error()

    role = Role(user.role)
    token = issue_token(user.id, role)
    expires_in = get_settings().jwt_expires_seconds
    return token, expires_in, _to_user_dto(user)


def get_current_user_profile(session: Session, user_id: UUID) -> UserDTO:
    user = repository.get_user_by_id(session, user_id)
    if user is None:
        raise DomainError(401, "UNAUTHORIZED", "No valid access token was sent.")
    return _to_user_dto(user)


def find_user_by_id(session: Session, user_id: UUID) -> UserDTO | None:
    user = repository.get_user_by_id(session, user_id)
    if user is None:
        return None
    return _to_user_dto(user)


def create_user(
    session: Session,
    email: str,
    full_name: str,
    role: Role,
    password: str,
    department: str | None = None,
) -> UserDTO:
    normalized = normalize_email(email)
    if repository.get_user_by_email(session, normalized) is not None:
        raise duplicate_email_error(normalized)

    user = UserModel(
        id=uuid4(),
        email=normalized,
        full_name=full_name.strip(),
        role=role.value,
        department=department.strip() if department is not None else None,
        password_hash=hash_password(password),
    )
    created = repository.add_user_with_profile(session, user)
    return _to_user_dto(created)


def list_users(
    session: Session,
    role: Role | None = None,
    page: int = 0,
    size: int = 20,
) -> tuple[list[UserDTO], int]:
    role_value = role.value if role is not None else None
    models, total = repository.list_users(session, role=role_value, page=page, size=size)
    return [_to_user_dto(m) for m in models], total


def reset_user_password(
    session: Session,
    user_id: UUID,
    new_password: str,
) -> None:
    user = repository.get_user_by_id(session, user_id)
    if user is None:
        raise DomainError(404, "NOT_FOUND", f"No user with id {user_id}.")
    user.password_hash = hash_password(new_password)
    session.flush()


def _build_driver_profile_dto(
    session: Session,
    user: UserModel,
    profile: DriverProfileModel,
) -> DriverProfileDTO:
    licenses = [_to_license_dto(item) for item in repository.list_driver_licenses(session, user.id)]
    return DriverProfileDTO(
        user_id=user.id,
        full_name=user.full_name,
        phone=profile.phone,
        employee_no=profile.employee_no,
        licenses=licenses,
    )


def get_driver_profile(session: Session, actor: CurrentUser, driver_id: UUID) -> DriverProfileDTO:
    _authorize_driver_access(actor, driver_id)
    user = repository.get_user_by_id(session, driver_id)
    profile = repository.get_or_create_driver_profile(session, driver_id)
    if user is None or profile is None:
        raise DomainError(404, "NOT_FOUND", f"No driver with id {driver_id}.")
    return _build_driver_profile_dto(session, user, profile)


def list_driver_licenses(session: Session, actor: CurrentUser, driver_id: UUID) -> list[LicenseDTO]:
    _authorize_driver_access(actor, driver_id)
    profile = repository.get_or_create_driver_profile(session, driver_id)
    if profile is None:
        raise DomainError(404, "NOT_FOUND", f"No driver with id {driver_id}.")
    return [_to_license_dto(item) for item in repository.list_driver_licenses(session, driver_id)]


def add_driver_license(
    session: Session,
    actor: CurrentUser,
    driver_id: UUID,
    license_class: LicenseClass,
    license_number: str,
    issued_at: date,
    expires_at: date,
    now: datetime | None = None,
) -> LicenseDTO:
    _authorize_driver_access(actor, driver_id)
    profile = repository.get_or_create_driver_profile(session, driver_id)
    if profile is None:
        raise DomainError(404, "NOT_FOUND", f"No driver with id {driver_id}.")

    today = (now or datetime.now(UTC)).date()
    validate_license_dates(issued_at=issued_at, expires_at=expires_at, today=today)

    normalized_number = normalize_license_number(license_number)
    if repository.get_license_by_number(session, normalized_number) is not None:
        raise duplicate_license_number_error(normalized_number)

    existing_licenses = repository.list_driver_licenses(session, driver_id)
    for existing in existing_licenses:
        if existing.license_class == license_class.value and existing.expires_at >= today:
            raise duplicate_license_class_error(license_class, existing.expires_at)

    license_model = DrivingLicenseModel(
        id=uuid4(),
        driver_id=driver_id,
        license_class=license_class.value,
        license_number=normalized_number,
        issued_at=issued_at,
        expires_at=expires_at,
        verified=False,
        verified_by=None,
        verified_at=None,
    )
    created = repository.add_driver_license(session, license_model)
    return _to_license_dto(created)


def verify_driver_license(
    session: Session,
    manager: CurrentUser,
    driver_id: UUID,
    license_id: UUID,
    now: datetime | None = None,
) -> LicenseDTO:
    license_model = repository.get_driver_license(session, driver_id=driver_id, license_id=license_id)
    if license_model is None:
        raise DomainError(404, "NOT_FOUND", f"No licence with id {license_id} for driver {driver_id}.")

    if not license_model.verified:
        license_model.verified = True
        license_model.verified_by = manager.id
        license_model.verified_at = now or datetime.now(UTC)
        session.flush()

    return _to_license_dto(license_model)


def _resolve_vehicle_required_license_class(session: Session, vehicle_id: UUID) -> LicenseClass:
    from app.modules.vehicle import api as vehicle_api

    getter = getattr(vehicle_api, "get_required_license_class", None)
    if callable(getter):
        required = getter(session, vehicle_id)
        if required is None:
            raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")
        return LicenseClass(required)

    summary_getter = getattr(vehicle_api, "get_vehicle_summary", None)
    if callable(summary_getter):
        summary = summary_getter(session, vehicle_id)
        if summary is None:
            raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")
        return LicenseClass(summary.required_license_class)

    raise DomainError(404, "NOT_FOUND", f"No vehicle with id {vehicle_id}.")


def evaluate_eligibility_for_class(
    session: Session,
    driver_id: UUID,
    vehicle_id: UUID,
    required_license_class: LicenseClass | str,
    end_at: datetime,
):
    from app.modules.identity.domain import evaluate_driver_eligibility

    user = repository.get_user_by_id(session, driver_id)
    if user is None:
        raise DomainError(404, "NOT_FOUND", f"No driver with id {driver_id}.")

    licenses = [_to_license_dto(item) for item in repository.list_driver_licenses(session, driver_id)]
    required = (
        required_license_class
        if isinstance(required_license_class, LicenseClass)
        else LicenseClass(required_license_class)
    )
    return evaluate_driver_eligibility(
        driver_id=driver_id,
        vehicle_id=vehicle_id,
        required_class=required,
        end_at=end_at,
        licenses=licenses,
    )


def check_driver_eligibility(
    session: Session,
    actor: CurrentUser,
    driver_id: UUID,
    vehicle_id: UUID,
    end_at: datetime,
):
    _authorize_driver_access(actor, driver_id)
    user = repository.get_user_by_id(session, driver_id)
    if user is None:
        raise DomainError(404, "NOT_FOUND", f"No driver with id {driver_id}.")

    required_class = _resolve_vehicle_required_license_class(session, vehicle_id)
    return evaluate_eligibility_for_class(
        session=session,
        driver_id=driver_id,
        vehicle_id=vehicle_id,
        required_license_class=required_class,
        end_at=end_at,
    )
