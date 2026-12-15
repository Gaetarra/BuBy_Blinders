from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli
from ..models import Prenotazione, Utente
from ..schemas import IspezioneIn, IspezioneOut, PrenotazioneOut
from ..services import ispezioni as ispezioni_service

router = APIRouter(prefix="/prenotazioni", tags=["ispezioni"])


@router.get("/{prenotazione_id}/ispezioni", response_model=list[IspezioneOut])
def lista_ispezioni(
    prenotazione_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return ispezioni_service.lista_ispezioni(db, utente, prenotazione_id)
    except ValueError as e:
        raise HTTPException(404 if "non trovato" in str(e) else 403, str(e))


@router.post("/{prenotazione_id}/checkin", response_model=PrenotazioneOut)
def checkin_prenotazione(
    prenotazione_id: int,
    dati: IspezioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return ispezioni_service.checkin_prenotazione(db, utente, prenotazione_id, dati)
    except ValueError as e:
        raise HTTPException(
            404 if "non trovato" in str(e)
            else 403 if "autorizzata" in str(e)
            else 409 if "gia" in str(e) or "disponibile" in str(e) or "idoneo" in str(e)
            else 422,
            str(e),
        )


@router.post("/{prenotazione_id}/checkout", response_model=PrenotazioneOut)
def checkout_prenotazione(
    prenotazione_id: int,
    dati: IspezioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return ispezioni_service.checkout_prenotazione(db, utente, prenotazione_id, dati)
    except ValueError as e:
        raise HTTPException(
            404 if "non trovato" in str(e)
            else 403 if "autorizzata" in str(e)
            else 409 if "gia" in str(e) or "in corso" in str(e) or "diminuire" in str(e)
            else 422,
            str(e),
        )