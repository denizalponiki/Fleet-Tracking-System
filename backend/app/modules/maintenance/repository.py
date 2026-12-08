"""SQLAlchemy queries for the maintenance module's own tables (docs/uml/er_diagram.md §3)."""

from collections.abc import Collection, Iterable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import MaintenancePlanModel, MaintenanceRuleModel


def list_active_rules(session: Session) -> list[MaintenanceRuleModel]:
    stmt = select(MaintenanceRuleModel).where(MaintenanceRuleModel.active).order_by(MaintenanceRuleModel.code)
    return list(session.scalars(stmt))


def add_plans(session: Session, plans: Iterable[MaintenancePlanModel]) -> None:
    session.add_all(plans)
    session.flush()


def list_active_plans(
    session: Session, vehicle_ids: Collection[UUID]
) -> list[tuple[MaintenancePlanModel, MaintenanceRuleModel]]:
    """The plans of these vehicles with their rules, without the rules that are switched off."""
    stmt = (
        select(MaintenancePlanModel, MaintenanceRuleModel)
        .join(MaintenanceRuleModel, MaintenanceRuleModel.id == MaintenancePlanModel.rule_id)
        .where(MaintenancePlanModel.vehicle_id.in_(vehicle_ids), MaintenanceRuleModel.active)
    )
    return [(plan, rule) for plan, rule in session.execute(stmt)]
