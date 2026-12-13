"""Entities, value objects and business rules of the handover module. Raise app.shared.problems.DomainError with an ErrorCode."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from app.shared.problems import DomainError

# US-27: a trip is flagged when it is more than 30% longer than the estimate (tripKm > estimatedKm × 1.3).
KM_LIMIT_PERCENT = 130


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


@dataclass(frozen=True)
class ChecklistItemResult:
    """One checked item. `ok=False` with a note is a valid answer: the item was checked and found faulty."""

    code: str
    ok: bool
    note: str | None = None


def ensure_checklist_complete(handover_type: HandoverType, items: Iterable[ChecklistItemResult]) -> None:
    """US-26 AC2: every required item of the template must be in the submitted list (422 CHECKLIST_INCOMPLETE)."""
    template = get_template(handover_type)
    submitted = {item.code for item in items}
    missing = [t.code for t in template.items if t.required and t.code not in submitted]
    if missing:
        raise DomainError(422, "CHECKLIST_INCOMPLETE", f"Required items not checked: {', '.join(missing)}.")


def ensure_odometer_not_decreased(entered_km: int, recorded_km: int, recorded_label: str) -> None:
    """US-26 AC3 / US-27: mileage never goes backwards (422 ODOMETER_DECREASED).

    `recorded_label` names the reference value, e.g. "the vehicle's recorded mileage" at pickup
    or "the pickup mileage" at return.
    """
    if entered_km < recorded_km:
        raise DomainError(
            422,
            "ODOMETER_DECREASED",
            f"The entered mileage ({entered_km:,} km) cannot be lower than {recorded_label} ({recorded_km:,} km).",
        )


def trip_km(pickup_odometer_km: int, return_odometer_km: int) -> int:
    """US-27: distance driven, return mileage minus pickup mileage."""
    ensure_odometer_not_decreased(return_odometer_km, pickup_odometer_km, "the pickup mileage")
    return return_odometer_km - pickup_odometer_km


def is_km_limit_exceeded(trip_distance_km: int, estimated_km: int) -> bool:
    """US-27 AC3/AC4: tripKm > estimatedKm × 1.3, in integers to avoid float rounding (130 of 100 km is not flagged)."""
    return trip_distance_km * 100 > estimated_km * KM_LIMIT_PERCENT
