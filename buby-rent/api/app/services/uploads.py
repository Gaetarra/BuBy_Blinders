"""Gestione sicura degli upload di foto (ispezioni, segnalazioni, manutenzioni).

I file vengono salvati su disco con un nome random (uuid + estensione validata),
mai con il nome fornito dall'utente. Dimensione massima e MIME consentiti sono
controllati prima del salvataggio. Il file è poi servito tramite l'endpoint
autenticato ``GET /foto/{id}``: le foto non sono accessibili direttamente via
static files.
"""

import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Foto, Utente

# Limiti di sicurezza
DIMENSIONE_MASSIMA = 5 * 1024 * 1024  # 5 MB
MIME_CONSENTITI = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
}

# Cartella degli upload: configurabile via variabile d'ambiente UPLOAD_DIR
cartella_upload = Path(settings.upload_dir)


def imposta_cartella(percorso: Path) -> None:
    """Configura la cartella di upload (usata nei test e dal config)."""
    global cartella_upload
    cartella_upload = percorso


class ErroreUpload(ValueError):
    """Upload rifiutato (dimensione, tipo o contenuto non valido)."""


def valida_upload(file: UploadFile) -> str:
    """Valida un file caricato e restituisce l'estensione sicura da usare."""
    if file.content_type not in MIME_CONSENTITI:
        raise ErroreUpload(
            f"Tipo di file non consentito ({file.content_type}): usa JPG, PNG o WebP"
        )
    return MIME_CONSENTITI[file.content_type]


def salva_foto(
    db: Session,
    utente: Utente,
    file: UploadFile,
    sede_id: int | None = None,
) -> Foto:
    """Salva la foto su disco con nome random e registra i metadati nel DB."""
    estensione = valida_upload(file)

    cartella_upload.mkdir(parents=True, exist_ok=True)
    nome_file = f"{uuid.uuid4().hex}{estensione}"
    percorso = cartella_upload / nome_file

    dimensione = 0
    with percorso.open("wb") as destinazione:
        while blocco := file.file.read(1024 * 1024):
            dimensione += len(blocco)
            if dimensione > DIMENSIONE_MASSIMA:
                destinazione.close()
                percorso.unlink(missing_ok=True)
                raise ErroreUpload(f"La foto supera la dimensione massima di {DIMENSIONE_MASSIMA // (1024 * 1024)} MB")
            destinazione.write(blocco)

    if dimensione == 0:
        percorso.unlink(missing_ok=True)
        raise ErroreUpload("File vuoto")

    foto = Foto(
        nome_file=nome_file,
        # Solo il nome del file, mai il percorso: evita path traversal nei metadati
        nome_originale=Path(file.filename or "foto").name[:255],
        mime_type=file.content_type or "application/octet-stream",
        dimensione=dimensione,
        caricata_da_id=utente.id,
        sede_id=sede_id if utente.ruolo in ("operatore", "admin") else None,
    )
    db.add(foto)
    db.commit()
    db.refresh(foto)
    return foto


def percorso_foto(nome_file: str) -> Path | None:
    """Percorso sicuro del file su disco: rifiuta qualsiasi path traversal."""
    if "/" in nome_file or "\\" in nome_file or ".." in nome_file:
        return None
    percorso = cartella_upload / nome_file
    # Difesa in profondità: il percorso risolto deve restare dentro la cartella upload
    if not percorso.resolve().is_relative_to(cartella_upload.resolve()):
        return None
    return percorso if percorso.is_file() else None


def elimina_foto(db: Session, foto: Foto) -> None:
    """Elimina file e metadati."""
    percorso = percorso_foto(foto.nome_file)
    if percorso:
        percorso.unlink(missing_ok=True)
    db.delete(foto)
    db.commit()