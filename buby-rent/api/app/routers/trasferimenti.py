from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli
from ..models import Utente
from ..schemas import TrasferimentoIn, TrasferimentoOut
from ..services import trasferimenti as trasferimenti_service

router = APIRouter(prefix="/veicoli/{veicolo_id}/trasferimenti", tags=["trasferimenti"])


@router.get("", response_model=list[TrasferimentoOut])
def lista_trasferimenti(
    veicolo_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return trasferimenti_service.lista_trasferimenti(db, utente, veicolo_id)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            404 if "non trovato" in msg else 403 if "Permessi" in msg or "sede" in msg else 422,
            msg,
        )


@router.post("", response_model=TrasferimentoOut, status_code=201)
def crea_trasferimento(
    veicolo_id: int,
    dati: TrasferimentoIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return trasferimenti_service.crea_trasferimento(db, utente, veicolo_id, dati)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            404 if "non trovato" in msg
            else 403 if "Permessi" in msg or "diversa" in msg or "sede" in msg
            else 422,
            msg,
        )