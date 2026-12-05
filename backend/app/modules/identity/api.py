"""Public facade of the identity module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects.
"""

from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.identity import service
from app.modules.identity.domain import UserDTO


def get_user_summary(session: Session, user_id: UUID) -> UserDTO | None:
    """Return a plain UserDTO for cross-module read access, or None if not found."""
    return service.find_user_by_id(session, user_id)


__all__ = ["UserDTO", "get_user_summary"]
