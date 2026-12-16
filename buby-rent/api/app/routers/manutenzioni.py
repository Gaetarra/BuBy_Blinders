from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli, utente_corrente
from ..models import Utente
from ..schemas import ManutenzioneIn, ManutenzioneOut
from ..services import manutenzioni as manutenzioni_service

router = APIRouter(prefix="/veicoli/{veicolo_id}/manutenzioni", tags=["manutenzioni"])


@router.get("", response_model=list[ManutenzioneOut])
def lista_manutenzioni(
    veicolo_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return manutenzioni_service.lista_manutenzioni(db, utente, veicolo_id)
    except ValueError as e:
        raise HTTPException(404 if "non trovato" in str(e) else 403, str(e))


@router.post("", response_model=ManutenzioneOut, status_code=201)
def crea_manutenzione(
    veicolo_id: int,
    dati: ManutenzioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return manutenzioni_service.crea_manutenzione(db, utente, veicolo_id, dati)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            404 if "non trovato" in msg
            else 403 if "Permessi" in msg or "sede" in msg
            else 422,
            msg,
        )