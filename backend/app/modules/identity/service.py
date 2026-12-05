"""Use cases of the identity module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import repository
from app.modules.identity.domain import UserDTO, invalid_credentials_error, normalize_email
from app.modules.identity.models import UserModel
from app.shared.config import get_settings
from app.shared.problems import DomainError
from app.shared.security import Role, issue_token, verify_password


def _to_user_dto(model: UserModel) -> UserDTO:
    return UserDTO(
        id=model.id,
        email=model.email,
        full_name=model.full_name,
        role=Role(model.role),
        department=model.department,
    )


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
