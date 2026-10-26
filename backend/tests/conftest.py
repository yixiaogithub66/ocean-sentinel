"""PostgreSQL-only fixtures. Every synthetic record is rolled back after its test.

Never clear, truncate or migrate the application database from a test fixture.
"""
import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

from alembic import command
from app.config import get_settings
from app.db import get_db
from app.main import app
from app.models import User
from app.security import create_access_token, hash_password


@pytest.fixture(scope="session")
def db_engine() -> Generator[Engine, None, None]:
    configured = os.environ.get("TEST_DATABASE_URL")
    url = make_url(configured or get_settings().database_url).set(database="ocean_sentinel_test")
    if url.database != "ocean_sentinel_test":
        raise RuntimeError("Refusing to run integration tests outside ocean_sentinel_test")
    previous_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    command.upgrade(config, "head")
    if previous_url is None:
        os.environ.pop("DATABASE_URL", None)
    else:
        os.environ["DATABASE_URL"] = previous_url
    get_settings.cache_clear()
    engine = create_engine(url, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    connection = db_engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
    yield session
    session.close()
    outer.rollback()
    connection.close()


@pytest.fixture
def db(db_session: Session) -> Session:
    return db_session


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_db] = lambda: db_session
    # Do not run production lifespan here: startup owns the application DB lock.
    # The recovery operation is separately tested with this transaction-isolated session.
    test_client = TestClient(app)
    yield test_client
    test_client.close()
    app.dependency_overrides.clear()


@pytest.fixture
def users(db_session: Session) -> dict[str, User]:
    users = {}
    hashed = hash_password("Synthetic-test-password-42")
    for role in ("admin", "analyst", "viewer"):
        user = User(username=f"synthetic_{role}", display_name=f"Synthetic test {role}", role=role, password_hash=hashed)
        db_session.add(user)
        db_session.flush()
        users[role] = user
    db_session.commit()
    return users


@pytest.fixture
def auth_headers(users: dict[str, User]) -> dict[str, dict[str, str]]:
    return {role: {"Authorization": f"Bearer {create_access_token(user.id)}"} for role, user in users.items()}
