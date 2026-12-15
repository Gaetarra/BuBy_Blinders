"""Upload e consultazione sicura delle foto (ispezioni, segnalazioni, manutenzioni).

- ``POST /foto``: caricamento (operatore/admin; cliente per le proprie segnalazioni).
- ``GET /foto/{id}``: download del file, solo per utenti autorizzati alla sede.
- ``GET /foto``: elenco metadati (operatore/admin, filtrabile per sede).

I file non sono mai esposti come static files: passano sempre dall'API, che
verifica identità, sede e registra l'accesso nell'audit log.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import utente_corrente
from ..models import Foto, Utente
from ..schemas import FotoOut
from ..services import audit, uploads
from ..services.audit import LETTURA_FOTO, UPLOAD_FOTO

router = APIRouter(prefix="/foto", tags=["foto"])

RUOLI_STAFF = ("operatore", "admin", "ceo")


def _foto_out(foto: Foto) -> FotoOut:
    return FotoOut.model_validate(foto)


@router.post("", response_model=FotoOut, status_code=201)
def carica_foto(
    file: UploadFile,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
    request: Request = None,
):
    """Carica una foto (max 5 MB, JPG/PNG/WebP). Restituisce id e URL da usare in foto_url."""
    try:
        # Le foto del personale portano la sede: l'elenco filtrato per sede
        # (e la validazione delle ispezioni) le rende visibili a chi le carica
        sede_id = utente.sede_id if utente.ruolo == "operatore" else None
        foto = uploads.salva_foto(db, utente, file, sede_id=sede_id)
    except uploads.ErroreUpload as errore:
        raise HTTPException(422, str(errore)) from errore
    audit.registra_accesso(
        db, utente, UPLOAD_FOTO,
        oggetto=f"foto:{foto.id}", dettaglio=foto.mime_type, request=request,
    )
    return _foto_out(foto)


@router.get("", response_model=list[FotoOut])
def elenco_foto(
    sede_id: int | None = None,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    """Elenco dei metadati delle foto. L'operatore vede solo la propria sede."""
    from sqlalchemy import select

    if utente.ruolo not in RUOLI_STAFF:
        # I clienti vedono solo le proprie foto
        query = select(Foto).where(Foto.caricata_da_id == utente.id)
    else:
        query = select(Foto)
        if utente.ruolo == "operatore":
            if utente.sede_id is None:
                raise HTTPException(403, "Operatore senza sede assegnata")
            query = query.where(Foto.sede_id == utente.sede_id)
        elif sede_id is not None:
            query = query.where(Foto.sede_id == sede_id)
    return list(db.scalars(query.order_by(Foto.creato_il.desc()).limit(200)))


@router.get("/{foto_id}")
def scarica_foto(
    foto_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
    request: Request = None,
):
    """Scarica il file della foto. Accesso autorizzato per sede/proprietà e auditato."""
    foto = db.get(Foto, foto_id)
    if foto is None:
        raise HTTPException(404, "Foto non trovata")

    autorizzato = (
        utente.ruolo == "admin"
        or utente.ruolo == "ceo"
        or foto.caricata_da_id == utente.id
        or (utente.ruolo == "operatore" and foto.sede_id == utente.sede_id)
    )
    if not autorizzato:
        raise HTTPException(403, "Non hai accesso a questa foto")

    # Audit prima di ogni esposizione del file (firmato o diretto)
    audit.registra_accesso(
        db, utente, LETTURA_FOTO, oggetto=f"foto:{foto.id}", request=request,
    )

    # Con backend S3 si espone un URL firmato a scadenza; il file non passa mai
    # dal processo API in questo percorso.
    url = uploads.url_lettura(foto.nome_file)
    if url is not None:
        return RedirectResponse(url)

    percorso = uploads.percorso_foto(foto.nome_file)
    if percorso is None:
        raise HTTPException(404, "File della foto non disponibile")
    return FileResponse(percorso, media_type=foto.mime_type, filename=foto.nome_originale)


@router.delete("/{foto_id}", status_code=204)
def cancella_foto(
    foto_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
    request: Request = None,
):
    """Cancella una foto. Solo chi l'ha caricata o l'admin."""
    foto = db.get(Foto, foto_id)
    if foto is None:
        raise HTTPException(404, "Foto non trovata")
    if utente.ruolo != "admin" and foto.caricata_da_id != utente.id:
        raise HTTPException(403, "Puoi cancellare solo le foto che hai caricato")
    uploads.elimina_foto(db, foto)
    audit.registra_accesso(
        db, utente, "cancellazione_foto", oggetto=f"foto:{foto_id}", request=request,
    )
    return None