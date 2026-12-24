"""SQLAlchemy queries for the maintenance module's own tables (docs/uml/er_diagram.md §3)."""

from collections.abc import Collection, Iterable
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.maintenance.models import (
    MaintenanceAlertModel,
    MaintenancePlanModel,
    MaintenanceRecordModel,
    MaintenanceRecordRuleModel,
    MaintenanceRuleModel,
)


def list_active_rules(session: Session) -> list[MaintenanceRuleModel]:
    stmt = select(MaintenanceRuleModel).where(MaintenanceRuleModel.active).order_by(MaintenanceRuleModel.code)
    return list(session.scalars(stmt))


def list_rules(session: Session) -> list[MaintenanceRuleModel]:
    """Every rule, also the ones that are switched off."""
    return list(session.scalars(select(MaintenanceRuleModel).order_by(MaintenanceRuleModel.code)))


def get_rule_for_update(session: Session, rule_id: UUID) -> MaintenanceRuleModel | None:
    return session.get(MaintenanceRuleModel, rule_id, with_for_update=True)


def add_plans(session: Session, plans: Iterable[MaintenancePlanModel]) -> None:
    session.add_all(plans)
    session.flush()


def vehicles_with_plan(session: Session, rule_id: UUID) -> set[UUID]:
    return set(
        session.scalars(
            select(MaintenancePlanModel.vehicle_id).where(MaintenancePlanModel.rule_id == rule_id)
        )
    )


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


def open_alerts_by_rule(session: Session, vehicle_id: UUID) -> dict[UUID, MaintenanceAlertModel]:
    stmt = select(MaintenanceAlertModel).where(
        MaintenanceAlertModel.vehicle_id == vehicle_id, MaintenanceAlertModel.status == "OPEN"
    )
    return {alert.rule_id: alert for alert in session.scalars(stmt)}


def add_alert(session: Session, alert: MaintenanceAlertModel) -> None:
    session.add(alert)
    session.flush()


def find_alerts(
    session: Session,
    status: str | None,
    level: str | None,
    vehicle_id: UUID | None,
    page: int,
    size: int,
) -> tuple[list[tuple[MaintenanceAlertModel, str]], int]:
    """One page of alerts with their rule codes, newest first, and the total number."""
    filters = []
    if status is not None:
        filters.append(MaintenanceAlertModel.status == status)
    if level is not None:
        filters.append(MaintenanceAlertModel.level == level)
    if vehicle_id is not None:
        filters.append(MaintenanceAlertModel.vehicle_id == vehicle_id)

    total = session.scalar(select(func.count()).select_from(MaintenanceAlertModel).where(*filters)) or 0
    stmt = (
        select(MaintenanceAlertModel, MaintenanceRuleModel.code)
        .join(MaintenanceRuleModel, MaintenanceRuleModel.id == MaintenanceAlertModel.rule_id)
        .where(*filters)
        .order_by(MaintenanceAlertModel.created_at.desc(), MaintenanceAlertModel.id.desc())
        .offset(page * size)
        .limit(size)
    )
    return [(alert, code) for alert, code in session.execute(stmt)], total


def list_records(session: Session, vehicle_id: UUID) -> list[MaintenanceRecordModel]:
    """The services of a vehicle, newest first."""
    stmt = (
        select(MaintenanceRecordModel)
        .where(MaintenanceRecordModel.vehicle_id == vehicle_id)
        .order_by(MaintenanceRecordModel.performed_at.desc(), MaintenanceRecordModel.created_at.desc())
    )
    return list(session.scalars(stmt))


def rule_codes_by_record(session: Session, vehicle_id: UUID) -> dict[UUID, list[str]]:
    stmt = (
        select(MaintenanceRecordRuleModel.record_id, MaintenanceRuleModel.code)
        .join(MaintenanceRuleModel, MaintenanceRuleModel.id == MaintenanceRecordRuleModel.rule_id)
        .join(MaintenanceRecordModel, MaintenanceRecordModel.id == MaintenanceRecordRuleModel.record_id)
        .where(MaintenanceRecordModel.vehicle_id == vehicle_id)
        .order_by(MaintenanceRuleModel.code)
    )
    codes: dict[UUID, list[str]] = {}
    for record_id, code in session.execute(stmt):
        codes.setdefault(record_id, []).append(code)
    return codes


def resolved_alerts_by_record(session: Session, vehicle_id: UUID) -> dict[UUID, list[UUID]]:
    stmt = select(MaintenanceAlertModel.resolved_by_record_id, MaintenanceAlertModel.id).where(
        MaintenanceAlertModel.vehicle_id == vehicle_id,
        MaintenanceAlertModel.resolved_by_record_id.is_not(None),
    )
    alerts: dict[UUID, list[UUID]] = {}
    for record_id, alert_id in session.execute(stmt):
        alerts.setdefault(record_id, []).append(alert_id)
    return alerts


def add_record(session: Session, record: MaintenanceRecordModel, rule_ids: Iterable[UUID]) -> None:
    session.add(record)
    session.flush()
    session.add_all(MaintenanceRecordRuleModel(record_id=record.id, rule_id=rule_id) for rule_id in rule_ids)
    session.flush()
