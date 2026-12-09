"""Use cases of the handover module. Runs inside the request's unit of work; never commits (ADR-002 rule 5)."""

from app.modules.handover import domain
from app.modules.handover.domain import ChecklistTemplate


def list_checklist_templates() -> list[ChecklistTemplate]:
    """US-26 / US-27: the pickup and return checklist templates, pickup first."""
    return list(domain.list_templates())
