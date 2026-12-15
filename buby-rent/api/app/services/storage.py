"""Backend di storage delle foto: S3-compatible (MinIO/R2) o filesystem locale.

Se S3_ENDPOINT/S3_BUCKET/S3_ACCESS_KEY/S3_SECRET_KEY sono configurati il file
viene caricato su un bucket S3 e letto tramite URL firmato a scadenza
(``GET /foto/{id}`` reindirizza al signed URL dopo l'audit). Altrimenti si usa
il filesystem locale (UPLOAD_DIR).

I test girano senza MinIO (filesystem), la demo usa MinIO self-hosted in
compose (profile ``s3``), la produzione può passare a Cloudflare R2 cambiando
solo l'endpoint: l'API S3 è la stessa, nessun refactoring.
"""

import logging
from datetime import datetime, timezone
from typing import BinaryIO

from ..config import settings

log = logging.getLogger("buby.storage")

_client = None
_bucket_pronto = False


def s3_configured() -> bool:
    """True se il backend S3 è configurato, False se si usa il filesystem."""
    return bool(
        settings.s3_endpoint
        and settings.s3_bucket
        and settings.s3_access_key
        and settings.s3_secret_key
    )


def _boto3():
    global _client
    if _client is None:
        import boto3

        _client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint or None,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
    return _client


def _assicura_bucket() -> None:
    """Crea il bucket al primo uso se manca: demo riproducibile senza init service.

    Evita il servizio ``minio/mc`` (immagine non più distribuita pubblicamente):
    con le credenziali root di MinIO/R2 la creation è un'operazione idempotente.
    """
    global _bucket_pronto
    if _bucket_pronto:
        return
    client = _boto3()
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except Exception:  # noqa: BLE001 - bucket assente o non leggibile: lo creiamo
        client.create_bucket(Bucket=settings.s3_bucket)
    _bucket_pronto = True


def salva_oggetto(nome_file: str, contenuto: BinaryIO, mime_type: str) -> None:
    """Carica il contenuto nel bucket con chiave ``nome_file`` (uuid del caller)."""
    _assicura_bucket()
    _boto3().upload_fileobj(
        contenuto,
        settings.s3_bucket,
        nome_file,
        ExtraArgs={"ContentType": mime_type},
    )


def oggetto_esiste(nome_file: str) -> bool:
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        _boto3().head_object(Bucket=settings.s3_bucket, Key=nome_file)
        return True
    except (ClientError, BotoCoreError):
        return False


def url_lettura(nome_file: str, scadenza_secondi: int | None = None) -> str | None:
    """URL firmato a scadenza per la lettura; None se il backend è il filesystem."""
    if not s3_configured():
        return None
    scadenza = scadenza_secondi or settings.s3_url_scadenza_secondi
    return _boto3().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": nome_file},
        ExpiresIn=scadenza,
    )


def elimina_oggetto(nome_file: str) -> None:
    _boto3().delete_object(Bucket=settings.s3_bucket, Key=nome_file)


def purga_oggetti_orfani(nomi_db: set[str], limite: datetime) -> int:
    """Elimina gli oggetti del bucket non referenziati dal DB e più vecchi di ``limite``.

    ``limite`` è un datetime naive in UTC (come ``_adesso()`` della retention).
    """
    client = _boto3()
    limite_utc = limite.replace(tzinfo=timezone.utc)
    rimosse = 0
    continuazione = None
    while True:
        kwargs = {"Bucket": settings.s3_bucket}
        if continuazione:
            kwargs["ContinuationToken"] = continuazione
        risposta = client.list_objects_v2(**kwargs)
        for oggetto in risposta.get("Contents", []):
            if oggetto["Key"] in nomi_db:
                continue
            if oggetto["LastModified"] < limite_utc:
                client.delete_object(Bucket=settings.s3_bucket, Key=oggetto["Key"])
                rimosse += 1
        continuazione = risposta.get("NextContinuationToken")
        if not continuazione:
            break
    return rimosse