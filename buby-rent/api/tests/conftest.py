import os
import tempfile
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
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

from app.database import Base, get_db, get_db_read
from app.main import app
from app.models import Cliente, Sede, Tariffa, Utente, Veicolo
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
    # Le letture (get_db_read) usano la stessa sessione di test: senza replica
    # configurata database.SessionLocalRead coincide con SessionLocal.
    app.dependency_overrides[get_db_read] = override_get_db

    with test_sessions() as db:
        db.add_all(
            [
                Sede(id=1, codice="TOR", nome="Torino Lingotto", citta="Torino"),
                Sede(id=2, codice="STR", nome="Stresa", citta="Stresa"),
            ]
        )
        db.flush()
        db.add_all(
            [
                Veicolo(
                    id=1,
                    sede_id=1,
                    tipo="auto",
                    targa="TEST001",
                    km=100,
                    tariffa_id=1,
                ),
                Veicolo(id=2, sede_id=1, tipo="furgone", targa="TEST002", km=200, tariffa_id=None),
                Veicolo(id=3, sede_id=2, tipo="ebike", targa="TEST003", km=0, tariffa_id=1),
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
        db.add(
            Tariffa(
                codice_tariffa="UTI",
                tipo_veicolo="auto",
                categoria_tariffaria="Utilitaria",
                sede="",
                tariffa_giorno_eur=35.0,
                tariffa_weekend_2gg_eur=60.0,
                tariffa_settimana_eur=210.0,
                km_inclusi_giorno=150,
                costo_extra_km_eur=0.15,
                supplemento_km_illimitati_giorno_eur=10.0,
                cauzione_eur=300.0,
                coeff_bassa_stagione=0.85,
                coeff_alta_stagione=1.25,
                mesi_alta_stagione="06|07|08|09",
                mesi_bassa_stagione="01|02|11|12",
                sconto_durata_3gg_pct=0,
                sconto_azienda_pct=10,
                sconto_max_promo_pct=12,
                sconto_cumulabile=False,
                aliquota_iva_pct=22.0,
                iva_inclusa=True,
                valido_dal=date(2026, 1, 1),
                valido_al=date(2027, 12, 31),
                attiva=True,
            )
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