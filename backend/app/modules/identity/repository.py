"""SQLAlchemy queries for the identity module's own tables."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity.models import UserModel


def get_user_by_email(session: Session, email: str) -> UserModel | None:
    stmt = select(UserModel).where(UserModel.email == email)
    return session.scalar(stmt)


def get_user_by_id(session: Session, user_id: UUID) -> UserModel | None:
    return session.get(UserModel, user_id)
