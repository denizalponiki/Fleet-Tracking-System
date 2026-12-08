"""SQLAlchemy queries for the maintenance module's own tables (docs/uml/er_diagram.md §3)."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel


def list_active_rules(session: Session) -> list[MaintenanceRuleModel]:
    stmt = select(MaintenanceRuleModel).where(MaintenanceRuleModel.active).order_by(MaintenanceRuleModel.code)
    return list(session.scalars(stmt))


def add_plans(session: Session, plans: Iterable[MaintenancePlanModel]) -> None:
    session.add_all(plans)
    session.flush()
