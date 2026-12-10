"""Predefined destinations of the reservation module (docs/uml/er_diagram.md, table location).

Release 1 destinations are a fixed list (system_vision.md assumption A2), not created
through the API. The same ids are what US-47 loads into the location table.
"""

from app.modules.reservation.domain import PREDEFINED_DESTINATIONS, Destination


def list_destinations() -> list[Destination]:
    return list(PREDEFINED_DESTINATIONS)
