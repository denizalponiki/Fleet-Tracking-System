"""Use cases of the identity module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.identity import repository
from app.modules.identity.domain import (
    UserDTO,
    duplicate_email_error,
    invalid_credentials_error,
    normalize_email,
)
from app.modules.identity.models import UserModel
from app.shared.config import get_settings
from app.shared.problems import DomainError
from app.shared.security import Role, hash_password, issue_token, verify_password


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
