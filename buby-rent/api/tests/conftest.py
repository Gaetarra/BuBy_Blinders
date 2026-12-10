import os
import tempfile
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

os.environ.setdefault(
    "API_LOG_FILE", str(Path(tempfile.gettempdir()) / "buby-rent-test-api.log")
)

import fakeredis.aioredis
import jwt
import pytest
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Cliente, Sede, Utente, Veicolo
from app.security import hash_password, _redis, close_redis
from app.config import settings


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False)

    def override_get_db():
        with test_sessions() as db:
            yield db

    # Setup fakeredis per test
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)

    @asynccontextmanager
    async def no_app_lifespan(_app):
        yield

    # Override Redis connection in security module
    import app.security as security_module
    original_redis = security_module._redis
    security_module._redis = fake_redis

    original_lifespan = app.router.lifespan_context
    app.router.lifespan_context = no_app_lifespan
    app.dependency_overrides[get_db] = override_get_db

    with test_sessions() as db:
        db.add_all(
            [
                Sede(id=1, nome="Torino Lingotto", citta="Torino"),
                Sede(id=2, nome="Stresa", citta="Stresa"),
            ]
        )
        db.flush()
        db.add_all(
            [
                Veicolo(id=1, sede_id=1, tipo="auto", targa="TEST001", km=100),
                Veicolo(id=2, sede_id=1, tipo="furgone", targa="TEST002", km=200),
                Veicolo(id=3, sede_id=2, tipo="ebike", targa="TEST003", km=0),
                Cliente(id=1, tipo="privato", nome="Cliente Uno", email="uno@example.test"),
                Cliente(id=2, tipo="azienda", nome="Cliente Due", email="due@example.test"),
            ]
        )
        db.flush()
        db.add_all(
            [
                Utente(
                    email="admin@example.test",
                    password_hash=hash_password("admin-test-password"),
                    ruolo="admin",
                ),
                Utente(
                    email="operatore@example.test",
                    password_hash=hash_password("operator-test-password"),
                    ruolo="operatore",
                    sede_id=1,
                ),
                Utente(
                    email="cliente@example.test",
                    password_hash=hash_password("customer-test-password"),
                    ruolo="cliente",
                    cliente_id=1,
                ),
                Utente(
                    email="ceo@example.test",
                    password_hash=hash_password("ceo-test-password"),
                    ruolo="ceo",
                ),
            ]
        )
        db.commit()

    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.router.lifespan_context = original_lifespan
        security_module._redis = original_redis
        Base.metadata.drop_all(engine)
        engine.dispose()


def login(client: TestClient, email: str, password: str) -> str:
    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]