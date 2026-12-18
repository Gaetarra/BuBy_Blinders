"""Test upload foto sicuro, audit log GDPR e job di retention."""

import io
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image  # noqa: F401 - solo per generare un JPEG valido nei test

from app.database import Base
from app.models import Cliente, EmailDaInviare, Foto, Prenotazione, Utente, AccessLog
from app.services import uploads
from app.services.retention import (
    anonimizza_clienti_inattivi,
    pulisci_email_inviate,
    pulisci_foto_orfane,
)
from tests.conftest import login


@pytest.fixture
def cartella_test(tmp_path, monkeypatch):
    """Cartella upload isolata per i test."""
    uploads.imposta_cartella(tmp_path)
    yield tmp_path
    uploads.imposta_cartella(Path(__file__).resolve().parent.parent / "uploads")


def _jpeg_bytes(dimensione=100) -> bytes:
    from io import BytesIO

    img = Image.new("RGB", (dimensione, dimensione), color=(200, 30, 30))
    buffer = BytesIO()
    img.save(buffer, format="JPEG")
    return buffer.getvalue()


def _png_bytes() -> bytes:
    from io import BytesIO

    img = Image.new("RGB", (10, 10), color=(30, 30, 200))
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


# ============================================================
# UPLOAD FOTO
# ============================================================

def test_upload_foto_operatore_e_download_autorizzato(client: TestClient, cartella_test):
    token = login(client, "operatore@example.test", "operator-test-password")
    headers = {"Authorization": f"Bearer {token}"}

    risposta = client.post(
        "/foto",
        headers=headers,
        files={"file": ("ispezione.jpg", io.BytesIO(_jpeg_bytes()), "image/jpeg")},
    )
    assert risposta.status_code == 201, risposta.text
    dati = risposta.json()
    assert dati["mime_type"] == "image/jpeg"
    assert dati["url"].startswith("/foto/")
    assert "/" not in Path(dati["nome_originale"]).name  # solo nome, mai percorso

    # Download: chi l'ha caricata può riscaricarla
    download = client.get(dati["url"], headers=headers)
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("image/jpeg")
    assert download.content[:3] == b"\xff\xd8\xff"  # magic number JPEG


def test_upload_rifiuta_mime_non_valido_e_file_vuoto(client: TestClient, cartella_test):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}

    rifiutata = client.post(
        "/foto", headers=headers,
        files={"file": ("malware.txt", io.BytesIO(b"non-sono-una-foto"), "text/plain")},
    )
    assert rifiutata.status_code == 422
    assert "non consentito" in rifiutata.json()["detail"]

    vuota = client.post(
        "/foto", headers=headers,
        files={"file": ("vuota.png", io.BytesIO(b""), "image/png")},
    )
    assert vuota.status_code == 422


def test_upload_superiore_al_limite_rifiutata(client: TestClient, cartella_test, monkeypatch):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(uploads, "DIMENSIONE_MASSIMA", 1024)

    grande = client.post(
        "/foto", headers=headers,
        files={"file": ("grande.jpg", io.BytesIO(_jpeg_bytes(500)), "image/jpeg")},
    )
    assert grande.status_code == 422
    assert "dimensione" in grande.json()["detail"].lower()


def test_cliente_non_prende_sede_e_accede_solo_alle_proprie(client: TestClient, cartella_test):
    token_cliente = login(client, "cliente@example.test", "customer-test-password")
    headers_cliente = {"Authorization": f"Bearer {token_cliente}"}

    caricata = client.post(
        "/foto", headers=headers_cliente,
        files={"file": ("danno.png", io.BytesIO(_png_bytes()), "image/png")},
    )
    assert caricata.status_code == 201
    foto_id = caricata.json()["id"]

    # Il cliente vede il proprio elenco
    elenco = client.get("/foto", headers=headers_cliente)
    assert elenco.status_code == 200
    assert any(f["id"] == foto_id for f in elenco.json())

    # Un altro cliente non può scaricarla: registra un secondo cliente
    altra_registrazione = client.post(
        "/auth/register",
        json={"nome": "Secondo Cliente", "email": "secondo@example.test",
              "password": "password123", "tipo": "privato", "accetta_privacy": True},
    )
    assert altra_registrazione.status_code == 201
    altro_token = login(client, "secondo@example.test", "password123")
    negato = client.get(f"/foto/{foto_id}", headers={"Authorization": f"Bearer {altro_token}"})
    assert negato.status_code == 403


def test_foto_non_esistente_e_path_traversal(client: TestClient, cartella_test):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/foto/9999", headers=headers).status_code == 404
    assert uploads.percorso_foto("../../etc/passwd") is None
    assert uploads.percorso_foto("a/b/c.jpg") is None


# ============================================================
# AUDIT LOG
# ============================================================

def test_audit_registra_export_rettifica_cancellazione(client: TestClient, cartella_test):
    token = login(client, "cliente@example.test", "customer-test-password")
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/auth/me/dati", headers=headers).status_code == 200
    assert client.patch("/auth/me", headers=headers, json={"nome": "Nome Rettificato"}).status_code == 200

    token_admin = login(client, "admin@example.test", "admin-test-password")
    headers_admin = {"Authorization": f"Bearer {token_admin}"}
    elenco = client.get("/admin/audit?azione=export_gdpr", headers=headers_admin)
    assert elenco.status_code == 200
    voci = elenco.json()
    assert len(voci) >= 1
    voce = voci[0]
    assert voce["azione"] == "export_gdpr"
    assert voce["ruolo"] == "cliente"
    # Nessun dato personale nel log: solo id e dettagli generici
    assert "example.test" not in (voce["dettaglio"] or "")
    assert "Nome" not in (voce["dettaglio"] or "")

    rettifiche = client.get("/admin/audit?azione=rettifica_gdpr", headers=headers_admin)
    assert len(rettifiche.json()) >= 1

    # L'audit è riservato agli admin
    negato = client.get("/admin/audit", headers=headers)
    assert negato.status_code == 403


def test_audit_upload_foto_registrato(client: TestClient, cartella_test):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/foto", headers=headers, files={"file": ("x.jpg", io.BytesIO(_jpeg_bytes()), "image/jpeg")})

    elenco = client.get("/admin/audit?azione=upload_foto", headers=headers)
    assert len(elenco.json()) >= 1


# ============================================================
# RETENTION
# ============================================================

def test_retention_cancella_email_inviate_vecchie(client: TestClient, cartella_test):
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    # Accesso diretto alla sessione di test per preparare i dati
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine)
    with sessione() as db:
        vecchia = EmailDaInviare(
            destinatario="x@y.z", oggetto="o", corpo="c", stato="inviata",
            creata_il=datetime(2020, 1, 1), inviata_il=datetime.now() - timedelta(days=200),
        )
        recente = EmailDaInviare(
            destinatario="x@y.z", oggetto="o", corpo="c", stato="inviata",
            creata_il=datetime.now(), inviata_il=datetime.now() - timedelta(days=2),
        )
        db.add_all([vecchia, recente])
        db.commit()
        cancellate = pulisci_email_inviate(db, giorni=90)
        assert cancellate == 1
        restanti = db.query(EmailDaInviare).count()
        assert restanti == 1
    engine.dispose()


def test_retention_anonimizza_clienti_inattivi(client: TestClient, cartella_test):
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine)
    with sessione() as db:
        # Cliente inattivo: ultima prenotazione conclusa 3 anni fa
        inattivo = Cliente(tipo="privato", nome="Mario Rossi", email="mario@example.test")
        archiviabile = Cliente(tipo="privato", nome="Giulia Bianchi", email="giulia@example.test")
        db.add_all([inattivo, archiviabile])
        db.flush()
        db.add(Prenotazione(
            veicolo_id=1, cliente_id=inattivo.id, sede_ritiro_id=1, sede_riconsegna_id=1,
            inizio=datetime(2022, 1, 1), fine=datetime(2022, 1, 5), stato="conclusa",
        ))
        # Cliente con prenotazione attiva: NON va anonimizzato
        db.add(Prenotazione(
            veicolo_id=1, cliente_id=archiviabile.id, sede_ritiro_id=1, sede_riconsegna_id=1,
            inizio=datetime.now() + timedelta(days=5), fine=datetime.now() + timedelta(days=8),
            stato="confermata",
        ))
        db.commit()

        anonimizzati = anonimizza_clienti_inattivi(db, giorni=365 * 2)
        assert anonimizzati == 1

        db.refresh(inattivo)
        db.refresh(archiviabile)
        assert inattivo.anonimizzato_il is not None
        assert "archiviato" in inattivo.email
        assert inattivo.nome == "Cliente archiviato"
        assert archiviabile.anonimizzato_il is None  # prenotazione attiva
    engine.dispose()


def test_retention_pulisci_foto_orfane(client: TestClient, cartella_test):
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine)
    with sessione() as db:
        # DB di test isolato: crea un utente per i metadati foto
        admin = Utente(email="admin@ret.test", email_idx="admin@ret.test",
                       password_hash="x", ruolo="admin")
        db.add(admin)
        db.flush()
        # Metadato senza file su disk, molto vecchio
        orfana = Foto(
            nome_file="orfana-manca.jpg", nome_originale="orfana.jpg",
            mime_type="image/jpeg", dimensione=10, caricata_da_id=admin.id,
            creato_il=datetime.now() - timedelta(days=400),
        )
        # File su disco senza metadato, vecchio
        (cartella_test / "orfanofile.jpg").write_bytes(_jpeg_bytes())
        import os
        due_anni_fa = (datetime.now() - timedelta(days=730)).timestamp()
        os.utime(cartella_test / "orfanofile.jpg", (due_anni_fa, due_anni_fa))
        db.add(orfana)
        db.commit()

        rimosse = pulisci_foto_orfane(db, giorni=365)
        assert rimosse >= 2  # metadato orfano + file orfano
        assert not (cartella_test / "orfanofile.jpg").exists()
    engine.dispose()


def test_audit_non_blocca_le_richieste_in_caso_di_errore(cartella_test):
    """Se il commit dell'audit fallisce, registra_accesso non deve propagare l'errore."""
    from types import SimpleNamespace

    from app.services import audit as audit_service

    class RottamatoreDB:
        def add(self, *args, **kwargs):
            return None

        def commit(self):
            raise RuntimeError("db rotto")

        def rollback(self):
            return None

    utente_finto = SimpleNamespace(id=1, ruolo="cliente")
    # Non solleva: l'audit fallisce in silenzio
    audit_service.registra_accesso(RottamatoreDB(), utente_finto, "export_gdpr", oggetto="utente:1")


def test_worker_retention_eseguita_una_sola_volta_al_giorno(monkeypatch, cartella_test):
    """esegui_retention_se_scaduta non deve rieseguirsi più volte nella stessa giornata."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app import worker

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine)
    with sessione() as db:
        db.add(
            Utente(
                email="admin@worker.test",
                email_idx="admin@worker.test",
                password_hash="x",
                ruolo="admin",
            )
        )
        db.commit()

    chiamate = 0

    def finta_retention(_db):
        nonlocal chiamate
        chiamate += 1
        return {"email_inviate_cancellate": 0}

    monkeypatch.setattr(worker, "SessionLocal", sessione)
    monkeypatch.setattr(worker, "RETENTION_HOUR", 3)
    monkeypatch.setattr(worker, "_adesso", lambda: datetime(2026, 12, 17, 3, 10, 0))
    monkeypatch.setattr(worker, "esegui_retention", finta_retention)
    monkeypatch.setattr(worker, "_ultima_giornata_retention", "")

    worker.esegui_retention_se_scaduta()
    # Simula un riavvio del container worker nella stessa giornata: il controllo su DB deve bloccare la riesecuzione
    monkeypatch.setattr(worker, "_ultima_giornata_retention", "")
    worker.esegui_retention_se_scaduta()

    assert chiamate == 1
    with sessione() as db:
        voci = list(db.scalars(select(AccessLog).where(AccessLog.azione == "job_retention")))
        assert len(voci) == 1
        assert voci[0].utente_id is None
    engine.dispose()


def test_cancellazione_gdpr_con_audit_e_foto_sotto_fk_attive(cartella_test):
    """Con chiavi esterne attive (come su PostgreSQL), DELETE /auth/me non fallisce
    anche se l'utente ha righe in access_log e foto caricate."""
    from contextlib import asynccontextmanager

    import fakeredis.aioredis
    from sqlalchemy import create_engine, event, select
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import get_db, get_db_read
    from app.main import app
    import app.security as security_module

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _abilita_fk(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine, autoflush=False)

    def override_db():
        with sessione() as db:
            yield db

    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    orig_redis = security_module._redis
    orig_lifespan = app.router.lifespan_context
    security_module._redis = fake_redis

    @asynccontextmanager
    async def no_lifespan(_app):
        yield

    app.router.lifespan_context = no_lifespan
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_db_read] = override_db

    try:
        with TestClient(app, raise_server_exceptions=False) as tc:
            reg = tc.post(
                "/auth/register",
                json={
                    "tipo": "privato",
                    "nome": "Mario FK",
                    "email": "mario.fk@example.test",
                    "password": "PasswordFK123!",
                    "accetta_privacy": True,
                },
            )
            assert reg.status_code == 201, reg.text
            token = login(tc, "mario.fk@example.test", "PasswordFK123!")
            hdr = {"Authorization": f"Bearer {token}"}

            up = tc.post(
                "/foto",
                headers=hdr,
                files={"file": ("danno.jpg", io.BytesIO(_jpeg_bytes()), "image/jpeg")},
            )
            assert up.status_code == 201, up.text
            foto_id = up.json()["id"]

            cancellazione = tc.delete("/auth/me", headers=hdr)
            assert cancellazione.status_code == 204, cancellazione.text

        with sessione() as db:
            voci = list(db.scalars(select(AccessLog).where(AccessLog.azione == "cancellazione_gdpr")))
            assert len(voci) == 1
            assert voci[0].utente_id is None
            foto_db = db.get(Foto, foto_id)
            assert foto_db is not None
            assert foto_db.caricata_da_id is None
    finally:
        app.dependency_overrides.clear()
        app.router.lifespan_context = orig_lifespan
        security_module._redis = orig_redis
        Base.metadata.drop_all(engine)
        engine.dispose()
