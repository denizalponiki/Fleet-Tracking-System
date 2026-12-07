"""ADR-002 rule 5: the request's single commit happens before the client sees the response."""

from typing import Annotated

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from app.shared import db
from app.shared.problems import DomainError


class _Base(DeclarativeBase):
    """Separate metadata, so the probe table never reaches the application's schema."""


class Item(_Base):
    __tablename__ = "item"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)


@pytest.fixture
def factory(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    _Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(db, "_session_factory", lambda: factory)
    yield factory
    engine.dispose()


@pytest.fixture
def item_client(app, factory):
    @app.post("/probe/items/{name}", status_code=201)
    def add_item(name: str, session: Annotated[Session, Depends(db.get_session)]):
        session.add(Item(name=name))  # no flush: the unique constraint is only checked by the commit
        return {"name": name}

    @app.post("/probe/rejected")
    def rejected(session: Annotated[Session, Depends(db.get_session)]):
        session.add(Item(name="rejected"))
        session.flush()
        raise DomainError(409, "RESERVATION_CONFLICT", "The vehicle is already reserved.")

    return TestClient(app, raise_server_exceptions=False)


def _count(factory) -> int:
    with factory() as session:
        return session.scalar(select(func.count()).select_from(Item))


def test_failed_commit_is_not_reported_as_success(item_client, factory):
    assert item_client.post("/probe/items/a").status_code == 201
    assert item_client.post("/probe/items/a").status_code == 500
    assert _count(factory) == 1


def test_domain_error_rolls_back_and_keeps_its_status(item_client, factory):
    response = item_client.post("/probe/rejected")
    assert response.status_code == 409
    assert response.json()["code"] == "RESERVATION_CONFLICT"
    assert _count(factory) == 0
