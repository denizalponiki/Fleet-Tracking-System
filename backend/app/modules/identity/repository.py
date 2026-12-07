"""SQLAlchemy queries for the identity module's own tables."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.identity.models import DriverProfileModel, DrivingLicenseModel, UserModel


def get_user_by_email(session: Session, email: str) -> UserModel | None:
    stmt = select(UserModel).where(func.lower(UserModel.email) == email.lower())
    return session.scalar(stmt)


def get_user_by_id(session: Session, user_id: UUID) -> UserModel | None:
    return session.get(UserModel, user_id)


def list_users(
    session: Session,
    role: str | None = None,
    page: int = 0,
    size: int = 20,
) -> tuple[list[UserModel], int]:
    filters = []
    if role is not None:
        filters.append(UserModel.role == role)

    count_stmt = select(func.count()).select_from(UserModel).where(*filters)
    total = int(session.scalar(count_stmt) or 0)

    items_stmt = (
        select(UserModel)
        .where(*filters)
        .order_by(UserModel.created_at.asc(), UserModel.email.asc())
        .offset(page * size)
        .limit(size)
    )
    items = list(session.scalars(items_stmt).all())
    return items, total


def add_user_with_profile(session: Session, user: UserModel) -> UserModel:
    session.add(user)
    session.flush()
    session.add(DriverProfileModel(user_id=user.id))
    session.flush()
    return user


def get_or_create_driver_profile(session: Session, driver_id: UUID) -> DriverProfileModel | None:
    user = session.get(UserModel, driver_id)
    if user is None:
        return None
    profile = session.get(DriverProfileModel, driver_id)
    if profile is None:
        profile = DriverProfileModel(user_id=driver_id)
        session.add(profile)
        session.flush()
    return profile


def list_driver_licenses(session: Session, driver_id: UUID) -> list[DrivingLicenseModel]:
    stmt = (
        select(DrivingLicenseModel)
        .where(DrivingLicenseModel.driver_id == driver_id)
        .order_by(DrivingLicenseModel.expires_at.desc(), DrivingLicenseModel.issued_at.desc())
    )
    return list(session.scalars(stmt).all())


def get_license_by_number(session: Session, license_number: str) -> DrivingLicenseModel | None:
    stmt = select(DrivingLicenseModel).where(func.upper(DrivingLicenseModel.license_number) == license_number.upper())
    return session.scalar(stmt)


def add_driver_license(session: Session, license_model: DrivingLicenseModel) -> DrivingLicenseModel:
    session.add(license_model)
    session.flush()
    return license_model


def get_driver_license(
    session: Session,
    driver_id: UUID,
    license_id: UUID,
) -> DrivingLicenseModel | None:
    stmt = select(DrivingLicenseModel).where(
        DrivingLicenseModel.id == license_id,
        DrivingLicenseModel.driver_id == driver_id,
    )
    return session.scalar(stmt)
