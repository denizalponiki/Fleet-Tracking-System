"""Entities, value objects and business rules of the handover module. Raise app.shared.problems.DomainError with an ErrorCode."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from app.shared.problems import DomainError

# US-27: a trip is flagged when it is more than 30% longer than the estimate (tripKm > estimatedKm × 1.3).
KM_LIMIT_PERCENT = 130

# US-26: the vehicle can be picked up at most this long before the reservation starts.
PICKUP_OPENS_BEFORE = timedelta(hours=2)

# US-26 / US-27: largest accepted jump over the last known mileage. A reservation lasts at most 14 days,
# so a bigger jump is a typing error. It must be stopped, because mileage can never be lowered again.
MAX_ODOMETER_STEP_KM = 10_000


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


def ensure_known_unique_codes(handover_type: HandoverType, items: Iterable[ChecklistItemResult]) -> None:
    """Every code must be in the template and appear once (400 VALIDATION_ERROR).

    handover_item has PRIMARY KEY (handover_id, code), so a duplicate would otherwise fail in the
    database with a 500; an unknown code would be stored although no template asks for it.
    """
    known = {t.code for t in get_template(handover_type).items}
    codes = [item.code for item in items]
    unknown = sorted({code for code in codes if code not in known})
    duplicates = sorted({code for code in codes if codes.count(code) > 1})
    errors = [{"field": "items", "message": f"Unknown checklist item: {code}."} for code in unknown]
    errors += [
        {"field": "items", "message": f"Checklist item sent more than once: {code}."} for code in duplicates
    ]
    if errors:
        raise DomainError(
            400, "VALIDATION_ERROR", f"{len(errors)} checklist item(s) are invalid.", errors=errors
        )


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


def ensure_plausible_odometer(entered_km: int, recorded_km: int, recorded_label: str) -> None:
    """US-26 / US-27: reject an obvious typing error such as 594,500 for 59,450 (400 VALIDATION_ERROR)."""
    step_km = entered_km - recorded_km
    if step_km > MAX_ODOMETER_STEP_KM:
        message = (
            f"The entered mileage ({entered_km:,} km) is {step_km:,} km above {recorded_label} "
            f"({recorded_km:,} km); at most {MAX_ODOMETER_STEP_KM:,} km is accepted. Check the reading."
        )
        raise DomainError(
            400, "VALIDATION_ERROR", message, errors=[{"field": "odometerKm", "message": message}]
        )


def trip_km(pickup_odometer_km: int, return_odometer_km: int) -> int:
    """US-27: distance driven, return mileage minus pickup mileage."""
    ensure_odometer_not_decreased(return_odometer_km, pickup_odometer_km, "the pickup mileage")
    return return_odometer_km - pickup_odometer_km


def is_km_limit_exceeded(trip_distance_km: int, estimated_km: int) -> bool:
    """US-27 AC3/AC4: tripKm > estimatedKm × 1.3, in integers to avoid float rounding (130 of 100 km is not flagged)."""
    return trip_distance_km * 100 > estimated_km * KM_LIMIT_PERCENT


def ensure_can_pick_up(reservation_status: str) -> None:
    """US-26: only a CONFIRMED reservation can be picked up (409 INVALID_RESERVATION_STATE)."""
    if reservation_status != "CONFIRMED":
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            f"The reservation must be CONFIRMED to be picked up; its current status is {reservation_status}.",
        )


def ensure_pickup_window_open(start_at: datetime, now: datetime) -> None:
    """US-26: no pickup days before the trip (409 INVALID_RESERVATION_STATE)."""
    if now < start_at - PICKUP_OPENS_BEFORE:
        hours = int(PICKUP_OPENS_BEFORE.total_seconds() // 3600)
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            f"The vehicle can be picked up at most {hours} hours before the reservation starts.",
        )


def ensure_can_return(reservation_status: str) -> None:
    """US-27: only an ACTIVE reservation (picked up) can be returned (409 INVALID_RESERVATION_STATE)."""
    if reservation_status != "ACTIVE":
        raise DomainError(
            409,
            "INVALID_RESERVATION_STATE",
            f"The reservation must be ACTIVE to be returned; its current status is {reservation_status}.",
        )


@dataclass(frozen=True)
class NewDamage:
    """A damage reported during the return (openapi.yaml NewDamage)."""

    area: str
    severity: str
    description: str
    photo_url: str | None = None


def severe_damage_reported(damages: Iterable[NewDamage]) -> bool:
    return any(damage.severity == "SEVERE" for damage in damages)


def final_vehicle_status(severe_damage: bool, any_rule_due: bool) -> str:
    """docs/domain_events.md §3: handover sets the vehicle status once, from IN_USE."""
    if severe_damage:
        return "OUT_OF_SERVICE"
    return "IN_MAINTENANCE" if any_rule_due else "AVAILABLE"


def return_status_reason(final_status: str) -> str:
    """Reason written to vehicle_status_change."""
    return {
        "OUT_OF_SERVICE": "Return: severe damage reported",
        "IN_MAINTENANCE": "Return: maintenance due",
    }.get(final_status, "Return")


def damage_changes_vehicle_status(severity: str, vehicle_status: str) -> bool:
    """US-28: a SEVERE report takes an AVAILABLE vehicle out of service at once (state_diagrams.md §1).

    IN_USE: the return applies it (SM-1). IN_MAINTENANCE and OUT_OF_SERVICE: the vehicle is already
    off the road, so the report is only stored.
    """
    return severity == "SEVERE" and vehicle_status == "AVAILABLE"
