"""Alembic environment. The database URL is the application's own DATABASE_URL setting."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.shared.config import get_settings

fileConfig(context.config.config_file_name, disable_existing_loggers=False)

# Migrations are written by hand from docs/uml/er_diagram.md. Autogenerate stays off because the ORM
# models leave out CHECK constraints, partial indexes and some foreign keys, so it would drop them.
target_metadata = None


def run_migrations_offline() -> None:
    """Print the SQL instead of running it: `alembic upgrade head --sql`."""
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
