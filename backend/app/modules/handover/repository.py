"""SQLAlchemy queries for the handover module's own tables (docs/uml/er_diagram.md §3)."""

from sqlalchemy.orm import Session

from app.modules.handover.models import HandoverRecordModel


class HandoverRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, record: HandoverRecordModel) -> HandoverRecordModel:
        """Stage the record and its items; the request's unit of work commits them (ADR-002 rule 5)."""
        self._session.add(record)
        self._session.flush()
        return record
