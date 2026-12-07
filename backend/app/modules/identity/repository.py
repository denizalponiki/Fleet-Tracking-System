"""SQLAlchemy queries for the identity module's own tables."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.identity.models import DriverProfileModel, UserModel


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
