"""Load fictional identity and destination records into an initialized demo database."""
import os
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.identity.models import DriverProfileModel, DrivingLicenseModel, UserModel
from app.modules.reservation.api import list_locations
from app.shared.db import get_engine
from app.shared.security import Role, hash_password

ACCOUNTS = (
    ("driver", "Demo Driver", Role.STAFF),
    ("passenger", "Demo Passenger", Role.STAFF),
    ("manager", "Demo Fleet Manager", Role.FLEET_MANAGER),
    ("maintenance", "Demo Maintenance Officer", Role.MAINTENANCE_OFFICER),
)


def seed(session: Session, password: str) -> None:
    users = {}
    for handle, name, role in ACCOUNTS:
        email = f"{handle}@fleetsync.example"
        user_id = uuid5(NAMESPACE_URL, f"fleetsync-demo:user:{email}")
        user = session.scalar(select(UserModel).where(UserModel.email == email))
        if user is None:
            user = UserModel(
                id=user_id, email=email, full_name=name, role=role.value,
                password_hash=hash_password(password),
            )
            session.add(user)
        elif user.id != user_id or user.role != role.value:
            raise ValueError(f"Conflicting existing demo account: {email}")
        users[handle] = user_id

    session.flush()
    driver_id = users["driver"]
    if session.get(DriverProfileModel, driver_id) is None:
        session.add(DriverProfileModel(user_id=driver_id))
        session.flush()

    licence_id = uuid5(NAMESPACE_URL, "fleetsync-demo:driver-licence")
    if session.get(DrivingLicenseModel, licence_id) is None:
        now = datetime.now(UTC)
        session.add(DrivingLicenseModel(
            id=licence_id, driver_id=driver_id, license_class="D1",
            license_number="DEMO-FLEET-D1", issued_at=now.date() - timedelta(days=30),
            expires_at=now.date() + timedelta(days=365 * 5), verified=True,
            verified_by=users["manager"], verified_at=now,
        ))


def seed_locations(session: Session) -> None:
    """Load the public reservation catalog with its canonical IDs; reject conflicting rows."""
    for location in list_locations():
        values = {
            "id": str(location.id),
            "name": location.name,
            "city": location.city,
            "distance": location.distance_km_from_base,
        }
        session.execute(text(
            "INSERT INTO location (id, name, city, distance_km_from_base) "
            "VALUES (CAST(:id AS uuid), :name, :city, :distance) "
            "ON CONFLICT (id) DO NOTHING"
        ), values)
        row = session.execute(text(
            "SELECT name, city, distance_km_from_base FROM location WHERE id = CAST(:id AS uuid)"
        ), values).one()
        if tuple(row) != (location.name, location.city, location.distance_km_from_base):
            raise ValueError(f"Conflicting existing demo location: {location.id}")


def main() -> None:
    password = os.environ.get("DEMO_SEED_PASSWORD", "")
    if len(password) < 8:
        raise SystemExit("Set DEMO_SEED_PASSWORD to a demo-only password of at least 8 characters.")
    with Session(get_engine()) as session, session.begin():
        seed(session, password)
        seed_locations(session)
    print("Demo identity and destination records are ready.")


if __name__ == "__main__":
    main()
