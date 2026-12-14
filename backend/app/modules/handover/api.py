"""Public facade of the handover module. Other modules may import ONLY this file (ADR-002 rule 2).

Expose plain functions or DTOs here; never ORM objects."""

from app.modules.handover.events import TripCompletedEvent

__all__ = ["TripCompletedEvent"]
