from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli
from ..models import Utente
from ..schemas import TrasferimentoOut
from ..services import trasferimenti as trasferimenti_service

router = APIRouter(prefix="/trasferimenti", tags=["trasferimenti"])


@router.patch("/{trasferimento_id}/stato", response_model=TrasferimentoOut)
def aggiorna_trasferimento(
    trasferimento_id: int,
    stato: str = Query(..., description="Nuovo stato del trasferimento"),
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return trasferimenti_service.aggiorna_trasferimento(db, utente, trasferimento_id, stato)
    except ValueError as e:
        raise HTTPException(404 if "non trovato" in str(e) else (403 if "Permessi" in str(e) else 422), str(e))