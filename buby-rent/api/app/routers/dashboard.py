from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from ..database import get_db, get_db_read
from ..deps import richiedi_ruoli, utente_corrente
from ..models import Utente
from ..services import audit
from ..services.audit import LETTURA_CLIENTI
from ..schemas import (
    ComunicazioneInternaIn,
    ComunicazioneInternaOut,
    DashboardFlottaOut,
    FermoOut,
    ManutenzioneOut,
    OperatoreOut,
    PrenotazioneOut,
    SedeOut,
    SegnalazioneDashboardOut,
    TrasferimentoOut,
)
from ..services import dashboard as dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/operatori", response_model=list[OperatoreOut])
def elenco_operatori(
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("admin", "ceo")),
):
    try:
        return dashboard_service.elenco_operatori(db, utente)
    except ValueError as e:
        raise HTTPException(403, str(e))


@router.get("/sedi", response_model=list[SedeOut])
def elenco_sedi(
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.elenco_sedi(db, utente)
    except ValueError as e:
        raise HTTPException(403, str(e))


@router.get("/comunicazioni", response_model=list[ComunicazioneInternaOut])
def dashboard_comunicazioni(
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_comunicazioni(db, utente)
    except ValueError as e:
        raise HTTPException(403, str(e))


@router.post("/comunicazioni", response_model=ComunicazioneInternaOut, status_code=201)
def crea_comunicazione(
    dati: ComunicazioneInternaIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return dashboard_service.crea_comunicazione(
            db,
            utente,
            testo=dati.testo,
            sede_id=dati.sede_id,
            veicolo_id=dati.veicolo_id,
            assegnato_a_id=dati.assegnato_a_id,
        )
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403 if "Permessi" in msg or "sede" in msg or "assegnat" in msg or "te stesso" in msg else 422,
            msg,
        )


@router.patch("/comunicazioni/{comunicazione_id}/assegnazione", response_model=ComunicazioneInternaOut)
def assegna_comunicazione(
    comunicazione_id: int,
    assegnato_a_id: int | None = None,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    try:
        return dashboard_service.assegna_comunicazione(db, utente, comunicazione_id, assegnato_a_id)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            404 if "non trovata" in msg
            else 403 if "Permessi" in msg or "sede" in msg or "assegnat" in msg else 422,
            msg,
        )


@router.get("/fermi", response_model=list[FermoOut])
def dashboard_fermi(
    sede_id: int | None = None,
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_fermi(db, utente, sede_id)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403
            if "Permessi" in msg
            or "obbligatorio" in msg
            or "sede" in msg
            or "non valido" in msg
            else 422,
            msg,
        )


@router.get("/flotta", response_model=DashboardFlottaOut)
def dashboard_flotta(
    sede_id: int | None = None,
    stato_veicolo: str | None = None,
    stato_prenotazione: str | None = None,
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_flotta(
            db, utente, sede_id, stato_veicolo, stato_prenotazione
        )
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403
            if "Permessi" in msg
            or "obbligatorio" in msg
            or "sede" in msg
            or "non valido" in msg
            else 422,
            msg,
        )


@router.get("/prenotazioni", response_model=list[PrenotazioneOut])
def dashboard_prenotazioni(
    sede_id: int | None = None,
    stato: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_prenotazioni(db, utente, sede_id, stato, limit)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403 if "Permessi" in msg or "obbligatorio" in msg or "sede" in msg else 422,
            msg,
        )


@router.get("/manutenzioni", response_model=list[ManutenzioneOut])
def dashboard_manutenzioni(
    sede_id: int | None = None,
    stato: str | None = None,
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_manutenzioni(db, utente, sede_id, stato, limit)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403 if "Permessi" in msg or "obbligatorio" in msg or "sede" in msg else 422,
            msg,
        )


@router.get("/trasferimenti", response_model=list[TrasferimentoOut])
def dashboard_trasferimenti(
    sede_id: int | None = None,
    stato: str | None = None,
    limit: int = Query(100, ge=1, le=200),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_trasferimenti(db, utente, sede_id, stato, limit)
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403 if "Permessi" in msg or "obbligatorio" in msg or "sede" in msg else 422,
            msg,
        )


@router.get("/segnalazioni", response_model=list[SegnalazioneDashboardOut])
def dashboard_segnalazioni(
    sede_id: int | None = None,
    q: str | None = None,
    categoria: str | None = None,
    solo_pending: bool = False,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        return dashboard_service.dashboard_segnalazioni(
            db,
            utente,
            sede_id=sede_id,
            ricerca=q,
            categoria=categoria,
            solo_pending=solo_pending,
            limit=limit,
        )
    except ValueError as e:
        msg = str(e)
        raise HTTPException(
            403 if "Permessi" in msg or "obbligatorio" in msg or "sede" in msg else 422,
            msg,
        )


@router.get("/clienti", response_model=list[dict])
def elenco_clienti(
    request: Request,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    try:
        clienti = dashboard_service.elenco_clienti(db, utente)
        # Audit: elenco degli id cliente consultato (nessun dato personale nel log)
        audit.registra_accesso(
            db, utente, LETTURA_CLIENTI,
            dettaglio=f"id cliente consultati: {len(clienti)}", request=request,
        )
        return [{"id": c} for c in clienti]
    except ValueError as e:
        raise HTTPException(403, str(e))