"""Entities, value objects and business rules of the handover module. Raise app.shared.problems.DomainError with an ErrorCode."""

from dataclasses import dataclass
from enum import StrEnum


class HandoverType(StrEnum):
    PICKUP = "PICKUP"
    RETURN = "RETURN"


@dataclass(frozen=True)
class ChecklistItemTemplate:
    code: str
    label: str
    required: bool


@dataclass(frozen=True)
class ChecklistTemplate:
    type: HandoverType
    items: tuple[ChecklistItemTemplate, ...]

    def required_codes(self) -> frozenset[str]:
        return frozenset(item.code for item in self.items if item.required)


# Static configuration, not a table: the templates change only with a release
# (docs/uml/er_diagram.md). Items follow the Figma screens S6 and S7 (docs/ui_ux_flow_and_dashboard.md).
_ITEMS: tuple[ChecklistItemTemplate, ...] = (
    ChecklistItemTemplate(code="TIRES", label="Tyres and tyre pressure", required=True),
    ChecklistItemTemplate(code="LIGHTS", label="Lights", required=True),
    ChecklistItemTemplate(code="DOCUMENTS", label="Vehicle documents", required=True),
    ChecklistItemTemplate(code="CLEANLINESS", label="Cleanliness", required=True),
)

CHECKLIST_TEMPLATES: tuple[ChecklistTemplate, ...] = (
    ChecklistTemplate(type=HandoverType.PICKUP, items=_ITEMS),
    ChecklistTemplate(type=HandoverType.RETURN, items=_ITEMS),
)


def list_templates() -> tuple[ChecklistTemplate, ...]:
    return CHECKLIST_TEMPLATES


def get_template(handover_type: HandoverType) -> ChecklistTemplate:
    return next(t for t in CHECKLIST_TEMPLATES if t.type == handover_type)
