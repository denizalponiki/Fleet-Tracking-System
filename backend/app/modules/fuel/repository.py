"""SQLAlchemy queries for the fuel module's own tables (docs/uml/er_diagram.md §3)."""

from sqlalchemy.orm import Session

from app.modules.fuel.models import FuelReceipt


class FuelReceiptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, receipt: FuelReceipt) -> FuelReceipt:
        """Stage the receipt; the request's unit of work commits it (ADR-002 rule 5)."""
        self._session.add(receipt)
        self._session.flush()
        return receipt
