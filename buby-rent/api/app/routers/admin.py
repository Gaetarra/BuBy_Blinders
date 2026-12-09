from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli
from ..models import Utente
from ..schemas import UtenteAdminIn, UtenteAdminOut
from ..services import admin as admin_service

router = APIRouter(prefix="/admin/utenti", tags=["admin"])


@router.get("", response_model=list[UtenteAdminOut])
def elenco_utenti(
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    return admin_service.elenco_utenti(db)


@router.post("", response_model=UtenteAdminOut, status_code=201)
def crea_utente(
    dati: UtenteAdminIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    try:
        return admin_service.crea_utente(db, dati)
    except ValueError as e:
        raise HTTPException(409 if "gia registrata" in str(e) else 422, str(e))


@router.put("/{utente_id}", response_model=UtenteAdminOut)
def aggiorna_utente(
    utente_id: int,
    dati: UtenteAdminIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    try:
        return admin_service.aggiorna_utente(db, utente_id, dati)
    except ValueError as e:
        raise HTTPException(404 if "non trovato" in str(e) else 409 if "gia registrata" in str(e) else 422, str(e))


@router.delete("/{utente_id}", status_code=204)
def elimina_utente(
    utente_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    try:
        admin_service.elimina_utente(db, utente_id)
    except ValueError as e:
        raise HTTPException(404, str(e))