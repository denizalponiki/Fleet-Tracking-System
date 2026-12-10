"""Initial schema: every table in docs/uml/er_diagram.md section 4, and the default maintenance rules.

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TABLES_IN_DROP_ORDER = (
    "expense",
    "fuel_anomaly",
    "fuel_receipt",
    "damage_report",
    "handover_item",
    "handover_record",
    "ride_passenger",
    "reservation",
    "location",
    "maintenance_alert",
    "maintenance_record_rule",
    "maintenance_record",
    "maintenance_plan",
    "maintenance_rule",
    "vehicle_status_change",
    "vehicle",
    "driving_license",
    "driver_profile",
    "app_user",
)


def upgrade() -> None:
    # for the reservation exclusion constraint
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    # ------------------------------------------------------------------ identity
    op.execute("""
        CREATE TABLE app_user (
            id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            email         text NOT NULL,
            password_hash text NOT NULL,                       -- bcrypt / argon2, never the password
            full_name     text NOT NULL CHECK (char_length(full_name) BETWEEN 2 AND 100),
            role          text NOT NULL CHECK (role IN ('STAFF','FLEET_MANAGER','MAINTENANCE_OFFICER')),
            department    text CHECK (char_length(department) <= 100),
            created_at    timestamptz NOT NULL DEFAULT now()
        )
    """)
    # DUPLICATE_EMAIL
    op.execute("CREATE UNIQUE INDEX ux_app_user_email ON app_user (lower(email))")
    op.execute("""
        CREATE TABLE driver_profile (
            user_id     uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
            phone       text CHECK (char_length(phone) <= 20),
            employee_no text UNIQUE CHECK (char_length(employee_no) <= 20)
        )
    """)
    op.execute("""
        CREATE TABLE driving_license (
            id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            driver_id      uuid NOT NULL REFERENCES driver_profile(user_id) ON DELETE CASCADE,
            license_class  text NOT NULL CHECK (license_class IN ('B','BE','C1','C','D1','D')),
            license_number text NOT NULL UNIQUE CHECK (char_length(license_number) BETWEEN 3 AND 20),  -- DUPLICATE_LICENSE
            issued_at      date NOT NULL,
            expires_at     date NOT NULL,
            verified       boolean NOT NULL DEFAULT false,
            verified_by    uuid REFERENCES app_user(id),
            verified_at    timestamptz,
            CHECK (expires_at > issued_at),
            CHECK (verified = (verified_by IS NOT NULL))
        )
    """)
    op.execute("CREATE INDEX ix_driving_license_driver ON driving_license (driver_id)")

    # ------------------------------------------------------------------ vehicle
    op.execute("""
        CREATE TABLE vehicle (
            id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            plate                  text NOT NULL UNIQUE                                          -- DUPLICATE_PLATE
                                   CHECK (plate ~ '^(0[1-9]|[1-7][0-9]|8[01]) [A-Z]{1,3} [0-9]{2,4}$'),
            brand_model            text CHECK (char_length(brand_model) <= 80),
            vehicle_type           text NOT NULL CHECK (vehicle_type IN ('SEDAN','HATCHBACK','SUV','MINIBUS','VAN','PICKUP')),
            seat_count             int  NOT NULL CHECK (seat_count BETWEEN 1 AND 60),
            fuel_type              text NOT NULL CHECK (fuel_type IN ('GASOLINE','DIESEL','HYBRID','ELECTRIC')),
            tank_capacity_liters   numeric(6,2) NOT NULL CHECK (tank_capacity_liters > 0 AND tank_capacity_liters <= 300),
            required_license_class text NOT NULL CHECK (required_license_class IN ('B','BE','C1','C','D1','D')),
            odometer_km            int  NOT NULL CHECK (odometer_km >= 0),
            model_year             int  CHECK (model_year BETWEEN 1990 AND 2030),
            status                 text NOT NULL DEFAULT 'AVAILABLE'
                                   CHECK (status IN ('AVAILABLE','IN_USE','IN_MAINTENANCE','OUT_OF_SERVICE')),
            created_at             timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_vehicle_status ON vehicle (status)")
    op.execute("""
        CREATE TABLE vehicle_status_change (                    -- audit trail of the state machine
            id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id  uuid NOT NULL REFERENCES vehicle(id) ON DELETE CASCADE,
            from_status text NOT NULL,
            to_status   text NOT NULL,
            reason      text NOT NULL CHECK (char_length(reason) BETWEEN 3 AND 300),
            changed_by  uuid REFERENCES app_user(id),            -- null when the system changes it
            changed_at  timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_vehicle_status_change_vehicle ON vehicle_status_change (vehicle_id, changed_at)")

    # ------------------------------------------------------------------ maintenance
    op.execute("""
        CREATE TABLE maintenance_rule (
            id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            code            text NOT NULL UNIQUE CHECK (code ~ '^[A-Z_]+$'),
            name            text NOT NULL,
            interval_km     int CHECK (interval_km >= 1),
            interval_months int CHECK (interval_months >= 1),
            warn_km         int CHECK (warn_km >= 0),
            warn_days       int CHECK (warn_days >= 0),
            active          boolean NOT NULL DEFAULT true,
            CHECK (interval_km IS NOT NULL OR interval_months IS NOT NULL)
        )
    """)
    op.execute("""
        CREATE TABLE maintenance_plan (                         -- last service of one rule on one vehicle
            vehicle_id        uuid NOT NULL REFERENCES vehicle(id) ON DELETE CASCADE,
            rule_id           uuid NOT NULL REFERENCES maintenance_rule(id),
            last_service_km   int  NOT NULL CHECK (last_service_km >= 0),
            last_service_date date NOT NULL,
            PRIMARY KEY (vehicle_id, rule_id)
        )
    """)
    op.execute("""
        CREATE TABLE maintenance_record (
            id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id   uuid NOT NULL REFERENCES vehicle(id),
            odometer_km  int  NOT NULL CHECK (odometer_km >= 0),
            performed_at date NOT NULL,
            cost         numeric(12,2) CHECK (cost >= 0),
            workshop     text CHECK (char_length(workshop) <= 120),
            notes        text CHECK (char_length(notes) <= 1000),
            recorded_by  uuid NOT NULL REFERENCES app_user(id),
            created_at   timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_maintenance_record_vehicle ON maintenance_record (vehicle_id, performed_at DESC)")
    op.execute("""
        CREATE TABLE maintenance_record_rule (
            record_id uuid NOT NULL REFERENCES maintenance_record(id) ON DELETE CASCADE,
            rule_id   uuid NOT NULL REFERENCES maintenance_rule(id),
            PRIMARY KEY (record_id, rule_id)
        )
    """)
    op.execute("""
        CREATE TABLE maintenance_alert (
            id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id            uuid NOT NULL REFERENCES vehicle(id),
            rule_id               uuid NOT NULL REFERENCES maintenance_rule(id),
            level                 text NOT NULL CHECK (level IN ('DUE_SOON','DUE')),
            status                text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','RESOLVED')),
            message               text NOT NULL,
            odometer_km_at_alert  int,
            created_at            timestamptz NOT NULL DEFAULT now(),
            resolved_at           timestamptz,
            resolved_by_record_id uuid REFERENCES maintenance_record(id),
            CHECK ((status = 'RESOLVED') = (resolved_at IS NOT NULL))
        )
    """)
    # at most one open alert per vehicle and rule (state_diagrams.md §3)
    op.execute("CREATE UNIQUE INDEX ux_maintenance_alert_open ON maintenance_alert (vehicle_id, rule_id) WHERE status = 'OPEN'")
    op.execute("CREATE INDEX ix_maintenance_alert_status ON maintenance_alert (status, created_at DESC)")

    # ------------------------------------------------------------------ reservation
    op.execute("""
        CREATE TABLE location (
            id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            name                  text NOT NULL UNIQUE,
            city                  text NOT NULL,
            distance_km_from_base int  NOT NULL CHECK (distance_km_from_base >= 0)
        )
    """)
    op.execute("""
        CREATE TABLE reservation (
            id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id         uuid NOT NULL REFERENCES vehicle(id),
            requester_id       uuid NOT NULL REFERENCES app_user(id),
            destination_id     uuid NOT NULL REFERENCES location(id),
            purpose            text NOT NULL CHECK (char_length(purpose) BETWEEN 3 AND 200),
            start_at           timestamptz NOT NULL,
            end_at             timestamptz NOT NULL,
            estimated_km       int  NOT NULL CHECK (estimated_km BETWEEN 1 AND 5000),
            seats_needed       int  NOT NULL CHECK (seats_needed BETWEEN 1 AND 60),
            allow_ride_sharing boolean NOT NULL DEFAULT true,
            status             text NOT NULL DEFAULT 'CONFIRMED'
                               CHECK (status IN ('CONFIRMED','ACTIVE','COMPLETED','CANCELLED')),
            cancel_reason      text CHECK (char_length(cancel_reason) <= 300),
            created_at         timestamptz NOT NULL DEFAULT now(),
            CHECK (end_at > start_at AND end_at <= start_at + interval '14 days'),
            -- No double booking (system_vision.md §8). Half-open range [start, end): back-to-back trips are allowed.
            -- A violation raises SQLSTATE 23P01, mapped to 409 RESERVATION_CONFLICT.
            CONSTRAINT ex_reservation_no_overlap EXCLUDE USING gist (
                vehicle_id WITH =,
                tstzrange(start_at, end_at, '[)') WITH &&
            ) WHERE (status IN ('CONFIRMED','ACTIVE'))
        )
    """)
    op.execute("CREATE INDEX ix_reservation_requester   ON reservation (requester_id, start_at DESC)")
    # ride matching
    op.execute("CREATE INDEX ix_reservation_destination ON reservation (destination_id, start_at) WHERE status = 'CONFIRMED'")

    # ------------------------------------------------------------------ carpool
    op.execute("""
        CREATE TABLE ride_passenger (
            reservation_id uuid NOT NULL REFERENCES reservation(id) ON DELETE CASCADE,
            user_id        uuid NOT NULL REFERENCES app_user(id),
            joined_at      timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (reservation_id, user_id)               -- ALREADY_JOINED
        )
    """)
    # seat capacity (seat_count - seats_needed - passengers >= 0) is checked in the service
    # while the reservation row is locked with SELECT ... FOR UPDATE (sequence_diagrams.md SD-4).

    # ------------------------------------------------------------------ handover
    op.execute("""
        CREATE TABLE handover_record (
            id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            reservation_id     uuid NOT NULL REFERENCES reservation(id),
            type               text NOT NULL CHECK (type IN ('PICKUP','RETURN')),
            odometer_km        int  NOT NULL CHECK (odometer_km >= 0),
            fuel_level_percent int  NOT NULL CHECK (fuel_level_percent BETWEEN 0 AND 100),
            notes              text CHECK (char_length(notes) <= 500),
            recorded_by        uuid NOT NULL REFERENCES app_user(id),
            recorded_at        timestamptz NOT NULL DEFAULT now(),
            UNIQUE (reservation_id, type)                        -- one pickup and one return per reservation
        )
    """)
    op.execute("""
        CREATE TABLE handover_item (
            handover_id uuid NOT NULL REFERENCES handover_record(id) ON DELETE CASCADE,
            code        text NOT NULL,
            ok          boolean NOT NULL,
            note        text CHECK (char_length(note) <= 300),
            PRIMARY KEY (handover_id, code)
        )
    """)
    op.execute("""
        CREATE TABLE damage_report (
            id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id     uuid NOT NULL REFERENCES vehicle(id),
            reservation_id uuid REFERENCES reservation(id),
            handover_id    uuid REFERENCES handover_record(id),
            area           text NOT NULL CHECK (area IN ('FRONT','REAR','LEFT','RIGHT','ROOF','INTERIOR','WINDSHIELD','TIRES','OTHER')),
            severity       text NOT NULL CHECK (severity IN ('MINOR','MODERATE','SEVERE')),
            description    text NOT NULL CHECK (char_length(description) BETWEEN 3 AND 500),
            photo_url      text,
            reported_by    uuid NOT NULL REFERENCES app_user(id),
            reported_at    timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_damage_report_vehicle ON damage_report (vehicle_id, reported_at DESC)")

    # ------------------------------------------------------------------ fuel
    op.execute("""
        CREATE TABLE fuel_receipt (
            id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id     uuid NOT NULL REFERENCES vehicle(id),
            reservation_id uuid REFERENCES reservation(id),
            liters         numeric(6,2)  NOT NULL CHECK (liters > 0),          -- <= tank capacity checked in service: FUEL_EXCEEDS_TANK
            total_price    numeric(12,2) NOT NULL CHECK (total_price > 0),
            odometer_km    int NOT NULL CHECK (odometer_km >= 0),
            full_tank      boolean NOT NULL,
            station        text CHECK (char_length(station) <= 120),
            filled_at      timestamptz NOT NULL,
            recorded_by    uuid NOT NULL REFERENCES app_user(id)
        )
    """)
    op.execute("CREATE INDEX ix_fuel_receipt_vehicle ON fuel_receipt (vehicle_id, odometer_km)")
    op.execute("""
        CREATE TABLE fuel_anomaly (
            receipt_id           uuid PRIMARY KEY REFERENCES fuel_receipt(id) ON DELETE CASCADE,
            type                 text NOT NULL CHECK (type IN ('CONSUMPTION_SPIKE','OUTSIDE_RESERVATION')),
            measured_l_per_100km numeric(6,2),
            baseline_l_per_100km numeric(6,2),
            deviation_percent    numeric(6,2),
            detected_at          timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE expense (
            id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            vehicle_id     uuid NOT NULL REFERENCES vehicle(id),
            reservation_id uuid REFERENCES reservation(id),
            category       text NOT NULL CHECK (category IN ('TOLL','PARKING','CAR_WASH','BRIDGE','OTHER')),
            amount         numeric(12,2) NOT NULL CHECK (amount > 0),
            spent_at       timestamptz NOT NULL,
            description    text CHECK (char_length(description) <= 300),
            recorded_by    uuid NOT NULL REFERENCES app_user(id)
        )
    """)
    op.execute("CREATE INDEX ix_expense_vehicle ON expense (vehicle_id, spent_at)")

    # ------------------------------------------------------------------ default maintenance rules
    # Values: docs/srs/srs.md REQ-MNT-01. Ids and names: the listMaintenanceRules example in docs/openapi.yaml.
    op.execute("""
        INSERT INTO maintenance_rule (id, code, name, interval_km, interval_months, warn_km, warn_days) VALUES
            ('1d000000-0000-4000-8000-000000000001', 'OIL_CHANGE', 'Periodic oil service', 10000, 12, 1000, 30),
            ('1d000000-0000-4000-8000-000000000002', 'TIRE_LIFE', 'Tyre life', 40000, 48, 2000, 60),
            ('1d000000-0000-4000-8000-000000000003', 'INSPECTION', 'Periodic vehicle inspection', NULL, 24, NULL, 30)
    """)


def downgrade() -> None:
    # The btree_gist extension stays: it may have been installed before this migration.
    for table in TABLES_IN_DROP_ORDER:
        op.execute(f"DROP TABLE {table}")
