"""Sprint 3 (roadmap scalabilità): backend S3 MinIO/R2 con client falso.

Verifica la storage abstraction senza MinIO reale: signed URL, purge degli
oggetti orfani nella retention e redirect del download su URL firmato.
"""

import io
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.services import storage, uploads
from tests.conftest import login


class FakeS3Client:
    """Implementazione minima dell'API S3 usata da ``services.storage``."""

    def __init__(self):
        self.oggetti: dict[str, tuple[bytes, str, datetime]] = {}

    def upload_fileobj(self, fileobj, bucket, key, ExtraArgs=None):
        self.oggetti[key] = (
            fileobj.read(),
            (ExtraArgs or {}).get("ContentType"),
            datetime.now(timezone.utc),
        )

    def head_object(self, Bucket, Key):
        from botocore.exceptions import ClientError

        if Key not in self.oggetti:
            raise ClientError({"Error": {"Code": "404", "Message": "NoSuchKey"}}, "HeadObject")
        return {"ContentLength": len(self.oggetti[Key][0])}

    def generate_presigned_url(self, method, Params, ExpiresIn):
        return f"https://bucket-finto/{Params['Key']}?ExpiresIn={ExpiresIn}"

    def delete_object(self, Bucket, Key):
        self.oggetti.pop(Key, None)

    def head_bucket(self, Bucket):
        self.bucket_pronto = True
        return {}

    def create_bucket(self, Bucket):
        self.bucket_pronto = True
        return {}

    def list_objects_v2(self, **kwargs):
        return {
            "Contents": [{"Key": k, "LastModified": v[2]} for k, v in self.oggetti.items()]
        }


@pytest.fixture
def fake_s3(monkeypatch):
    fake = FakeS3Client()
    monkeypatch.setattr(settings, "s3_endpoint", "http://minio:9000")
    monkeypatch.setattr(settings, "s3_bucket", "foto")
    monkeypatch.setattr(settings, "s3_access_key", "chiave")
    monkeypatch.setattr(settings, "s3_secret_key", "segreta")
    monkeypatch.setattr(storage, "_client", fake)
    return fake


def _jpeg() -> bytes:
    img = Image.new("RGB", (32, 32), color=(10, 20, 30))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG")
    return buffer.getvalue()


def test_s3_non_configurato_significa_filesystem():
    assert storage.s3_configured() is False
    assert uploads.url_lettura("qualsiasi.jpg") is None


def test_s3_salva_url_firmato_e_elimina(fake_s3):
    assert storage.s3_configured() is True
    storage.salva_oggetto("abc.jpg", io.BytesIO(b"dati-foto"), "image/jpeg")
    assert storage.oggetto_esiste("abc.jpg") is True

    url = storage.url_lettura("abc.jpg")
    assert url is not None
    assert "abc.jpg" in url and "ExpiresIn=" in url

    storage.elimina_oggetto("abc.jpg")
    assert storage.oggetto_esiste("abc.jpg") is False


def test_s3_purga_solo_orfani_vecchi(fake_s3):
    adesso = datetime.now(timezone.utc)
    fake_s3.oggetti = {
        "orfano-vecchio.jpg": (b"x", "image/jpeg", adesso - timedelta(days=400)),
        "orfano-recente.jpg": (b"x", "image/jpeg", adesso),
        "referenziato.jpg": (b"x", "image/jpeg", adesso - timedelta(days=400)),
    }
    limite = datetime.now() - timedelta(days=365)
    rimosse = storage.purga_oggetti_orfani({"referenziato.jpg"}, limite)
    assert rimosse == 1
    assert "orfano-vecchio.jpg" not in fake_s3.oggetti
    assert "referenziato.jpg" in fake_s3.oggetti  # referenziato dal DB
    assert "orfano-recente.jpg" in fake_s3.oggetti  # non ancora scaduto


def test_download_foto_con_s3_reindirizza_al_signed_url(
    client: TestClient, fake_s3
):
    token = login(client, "operatore@example.test", "operator-test-password")
    headers = {"Authorization": f"Bearer {token}"}

    caricata = client.post(
        "/foto",
        headers=headers,
        files={"file": ("danno.jpg", io.BytesIO(_jpeg()), "image/jpeg")},
    )
    assert caricata.status_code == 201, caricata.text

    download = client.get(
        caricata.json()["url"], headers=headers, follow_redirects=False
    )
    assert download.status_code == 307
    assert download.headers["location"].startswith("https://bucket-finto/")


def test_retention_con_s3_purga_orfani_del_bucket(client: TestClient, fake_s3):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.database import Base
    from app.models import Foto, Utente
    from app.services.retention import pulisci_foto_orfane

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine)
    adesso = datetime.now(timezone.utc)
    fake_s3.oggetti = {
        "presente.jpg": (b"x", "image/jpeg", adesso - timedelta(days=400)),  # ok: nel DB
        "orfano.jpg": (b"x", "image/jpeg", adesso - timedelta(days=400)),  # da purgare
        "giovane.jpg": (b"x", "image/jpeg", adesso),  # non scaduto
    }
    with sessione() as db:
        admin = Utente(
            email="admin@ret.test", email_idx="admin@ret.test",
            password_hash="x", ruolo="admin",
        )
        db.add(admin)
        db.flush()
        db.add(
            Foto(
                nome_file="presente.jpg", nome_originale="p.jpg",
                mime_type="image/jpeg", dimensione=10, caricata_da_id=admin.id,
                creato_il=datetime.now() - timedelta(days=400),
            )
        )
        db.add(
            Foto(
                nome_file="senza-oggetto.jpg", nome_originale="s.jpg",
                mime_type="image/jpeg", dimensione=10, caricata_da_id=admin.id,
                creato_il=datetime.now() - timedelta(days=400),
            )
        )
        db.commit()

        rimosse = pulisci_foto_orfane(db, giorni=365)
        assert rimosse == 2  # oggetto orfano nel bucket + metadato senza file
        assert "orfano.jpg" not in fake_s3.oggetti
        assert "giovane.jpg" in fake_s3.oggetti
        assert db.query(Foto).filter(Foto.nome_file == "presente.jpg").first() is not None
        assert db.query(Foto).filter(Foto.nome_file == "senza-oggetto.jpg").first() is None
    engine.dispose()