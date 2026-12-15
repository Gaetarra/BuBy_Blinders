from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli, utente_corrente
from ..models import Segnalazione, Utente
from ..schemas import SegnalazioneIn, SegnalazioneOut
from ..services import segnalazioni as segnalazioni_service

router = APIRouter(prefix="/veicoli/{veicolo_id}/segnalazioni", tags=["segnalazioni"])

# Endpoint dell'area cliente: storico delle proprie segnalazioni
router_clienti = APIRouter(prefix="/clienti", tags=["clienti"])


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


@router_clienti.get("/segnalazioni", response_model=list[SegnalazioneOut])
def mie_segnalazioni(
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("cliente")),
):
    """Storico delle segnalazioni del cliente autenticato (più recenti prima)."""
    if utente.cliente_id is None:
        return []
    return list(
        db.scalars(
            select(Segnalazione)
            .where(Segnalazione.cliente_id == utente.cliente_id)
            .order_by(Segnalazione.creato_il.desc())
            .limit(100)
        )
    )