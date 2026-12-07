from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.modules.identity.models import DriverProfileModel, DrivingLicenseModel, UserModel
from app.modules.identity.service import authenticate_user
from app.shared.db import Base
from scripts.seed_demo_identity import seed


def test_demo_seed_accounts_can_log_in_and_are_preserved_on_rerun():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            Base.metadata.create_all(
                connection,
                tables=[
                    UserModel.__table__,
                    DriverProfileModel.__table__,
                    DrivingLicenseModel.__table__,
                ],
            )
        password = "test-demo-password"
        with Session(engine) as session, session.begin():
            seed(session, password)
        with Session(engine) as session, session.begin():
            seed(session, "different-test-password")
        with Session(engine) as session:
            users = {user.email: user for user in session.scalars(select(UserModel))}
            assert set(users) == {
                "driver@fleetsync.example",
                "passenger@fleetsync.example",
                "manager@fleetsync.example",
                "maintenance@fleetsync.example",
            }
            assert {user.role for user in users.values()} == {
                "STAFF", "FLEET_MANAGER", "MAINTENANCE_OFFICER",
            }
            for email, user in users.items():
                token, _, authenticated = authenticate_user(session, email, password)
                assert token
                assert authenticated.id == user.id
            licence, = session.scalars(select(DrivingLicenseModel)).all()
            assert licence.driver_id == users["driver@fleetsync.example"].id
            assert licence.verified_by == users["manager@fleetsync.example"].id
            assert licence.verified and licence.license_class == "D1"
    finally:
        engine.dispose()
