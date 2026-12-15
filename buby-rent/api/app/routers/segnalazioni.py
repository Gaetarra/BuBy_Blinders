from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli, utente_corrente
from ..models import Utente
from ..schemas import SegnalazioneIn, SegnalazioneOut
from ..services import segnalazioni as segnalazioni_service

router = APIRouter(prefix="/veicoli/{veicolo_id}/segnalazioni", tags=["segnalazioni"])


@router.get("", response_model=list[SegnalazioneOut])
def lista_segnalazioni(
    veicolo_id: int,
    q: str | None = None,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """Elenco segnalazioni del veicolo; ``q`` filtra sul testo (full-text su PG)."""
    try:
        return segnalazioni_service.lista_segnalazioni(db, utente, veicolo_id, ricerca=q)
    except ValueError as e:
        raise HTTPException(404 if "non trovato" in str(e) else 403, str(e))


@router.post("", response_model=SegnalazioneOut, status_code=201)
def crea_segnalazione(
    veicolo_id: int,
    dati: SegnalazioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    try:
        return segnalazioni_service.crea_segnalazione(db, utente, veicolo_id, dati)
    except ValueError as e:
        raise HTTPException(404 if "non trovato" in str(e) else 403, str(e))