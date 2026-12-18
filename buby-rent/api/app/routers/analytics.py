from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db, get_db_read
from ..deps import richiedi_ruoli
from ..models import Utente
from ..schemas import (
    KPIOut,
    KPIGenerateIn,
    PrevisionePrezzoIn,
    PrevisionePrezzoOut,
    PrevisionePrezzoQuery,
    ClassificazioneSegnalazioneIn,
    ClassificazioneSegnalazioneOut,
    ClassificazioneValidazioneIn,
    AnalyticsOverviewOut,
)
from ..services import analytics as analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ============================================================
# KPI ENDPOINTS
# ============================================================

@router.post("/kpi/genera", response_model=list[KPIOut], status_code=201)
def genera_kpi(
    dati: KPIGenerateIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin", "ceo")),
):
    """Genera e salva KPI per tutte le sedi nel periodo specificato.
    Accessibile solo da admin e CEO.
    """
    try:
        kpi_list = analytics_service.calcola_e_salva_kpi_tutte_sedi(
            db, dati.periodo_inizio, dati.periodo_fine, dati.versione_modello
        )
        return kpi_list
    except Exception as e:
        raise HTTPException(500, f"Errore generazione KPI: {str(e)}")


@router.get("/kpi/sede/{sede_id}", response_model=list[KPIOut])
def get_kpi_sede(
    sede_id: int,
    periodo_inizio: Optional[datetime] = None,
    periodo_fine: Optional[datetime] = None,
    limit: int = Query(default=10, le=50),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """Recupera KPI per una sede specifica.
    Operatori vedono solo la propria sede.
    """
    if utente.ruolo == "operatore" and utente.sede_id != sede_id:
        raise HTTPException(403, "Puoi consultare solo i KPI della tua sede")
    try:
        return analytics_service.get_kpi_sede(db, sede_id, periodo_inizio, periodo_fine, limit)
    except Exception as e:
        raise HTTPException(500, f"Errore recupero KPI: {str(e)}")


@router.get("/kpi/tutte", response_model=list[KPIOut])
def get_kpi_tutte_sedi(
    periodo_inizio: Optional[datetime] = None,
    periodo_fine: Optional[datetime] = None,
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("admin", "ceo")),
):
    """Recupera KPI più recenti per tutte le sedi (solo admin/CEO)."""
    try:
        return analytics_service.get_kpi_tutte_sedi(db, periodo_inizio, periodo_fine)
    except Exception as e:
        raise HTTPException(500, f"Errore recupero KPI: {str(e)}")


@router.get("/kpi/overview", response_model=AnalyticsOverviewOut)
def get_analytics_overview(
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("admin", "ceo")),
):
    """Panoramica analytics per dashboard CEO/Admin."""
    from ..models import KPI, PrevisionePrezzo, ClassificazioneSegnalazione, Sede
    from sqlalchemy import func, select

    # KPI aggregati globali (ultimo periodo per ogni sede)
    kpi_latest = analytics_service.get_kpi_tutte_sedi(db)
    kpi_totali = {
        "veicoli_totali": sum(k.veicoli_totali for k in kpi_latest),
        "veicoli_noleggiati": sum(k.veicoli_noleggiati for k in kpi_latest),
        "prenotazioni_totali": sum(k.prenotazioni_totali for k in kpi_latest),
        "ricavi_stimati": round(sum(k.ricavi_stimati for k in kpi_latest), 2),
        "tasso_utilizzo_medio": round(
            sum(k.tasso_utilizzo for k in kpi_latest) / len(kpi_latest), 2
        ) if kpi_latest else 0,
    }

    # Sedi con KPI
    sedi = []
    for kpi in kpi_latest:
        sede = db.get(Sede, kpi.sede_id)
        if sede:
            sedi.append({
                "sede_id": sede.id,
                "nome": sede.nome,
                "citta": sede.citta,
                "veicoli_totali": kpi.veicoli_totali,
                "tasso_utilizzo": kpi.tasso_utilizzo,
                "ricavi_stimati": kpi.ricavi_stimati,
            })

    # Previsioni prossimi 30 giorni
    from datetime import timedelta, timezone
    adesso = datetime.now(timezone.utc).replace(tzinfo=None)
    previsioni_count = db.scalar(
        select(func.count(PrevisionePrezzo.id))
        .where(
            PrevisionePrezzo.data_inizio >= adesso,
            PrevisionePrezzo.data_inizio <= adesso + timedelta(days=30),
        )
    ) or 0

    # Classificazioni pending validazione
    classificazioni_pending = db.scalar(
        select(func.count(ClassificazioneSegnalazione.id))
        .where(ClassificazioneSegnalazione.validato_il.is_(None))
    ) or 0

    return AnalyticsOverviewOut(
        kpi_totali=kpi_totali,
        sedi=sedi,
        previsioni_prossimi_giorni=previsioni_count,
        classificazioni_pending=classificazioni_pending,
    )


# ============================================================
# PREVISIONI PREZZO ENDPOINTS
# ============================================================

@router.post("/previsioni", response_model=PrevisionePrezzoOut, status_code=201)
def crea_previsione(
    dati: PrevisionePrezzoIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    """Crea una nuova previsione prezzo (solo admin)."""
    try:
        return analytics_service.crea_previsione_prezzo(
            db,
            dati.sede_id,
            dati.veicolo_tipo,
            dati.data_inizio,
            dati.data_fine,
            dati.prezzo_giornaliero_previsto,
            dati.prezzo_settimanale_previsto,
            dati.confidence_score,
            dati.modello_utilizzato,
            dati.features_input,
        )
    except Exception as e:
        raise HTTPException(400, f"Errore creazione previsione: {str(e)}")


@router.get("/previsioni", response_model=list[PrevisionePrezzoOut])
def get_previsioni(
    query: PrevisionePrezzoQuery = Depends(),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """Recupera previsioni prezzo con filtri.
    Operatori vedono solo la propria sede.
    """
    sede_id = query.sede_id
    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise HTTPException(403, "Operatore senza sede assegnata")
        if sede_id is not None and sede_id != utente.sede_id:
            raise HTTPException(403, "Puoi consultare solo le previsioni della tua sede")
        sede_id = utente.sede_id

    try:
        return analytics_service.get_previsioni_prezzo(
            db,
            sede_id=sede_id,
            veicolo_tipo=query.veicolo_tipo,
            data_da=query.data_da,
            data_a=query.data_a,
            limit=query.limit,
        )
    except Exception as e:
        raise HTTPException(500, f"Errore recupero previsioni: {str(e)}")


@router.get("/previsioni/miglior-prezzo", response_model=PrevisionePrezzoOut | None)
def get_miglior_prezzo(
    sede_id: int,
    veicolo_tipo: str,
    data_inizio: datetime,
    data_fine: datetime,
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo", "cliente")),
):
    """Ottiene la previsione con confidence più alta per un periodo/sede/tipo.
    Usato dal frontend per mostrare il prezzo consigliato al cliente.
    """
    if utente.ruolo == "operatore" and utente.sede_id != sede_id:
        raise HTTPException(403, "Puoi consultare solo i prezzi della tua sede")

    try:
        previsione = analytics_service.get_miglior_prezzo_per_periodo(
            db, sede_id, veicolo_tipo, data_inizio, data_fine
        )
        return previsione
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Errore recupero prezzo: {str(e)}")


@router.post("/previsioni/importa", status_code=201)
def importa_previsioni(
    csv_rows: list[dict],
    modello: str = "dai_v1",
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    """Importa previsioni da CSV DAI (solo admin).
    Formato atteso: lista di dict con chiavi sede_id, veicolo_tipo, data_inizio, data_fine, prezzo_giornaliero, prezzo_settimanale, confidence (opzionale).
    """
    try:
        importate, saltate = analytics_service.importa_previsioni_da_csv(db, csv_rows, modello)
        return {"importate": importate, "saltate": saltate}
    except Exception as e:
        raise HTTPException(500, f"Errore import previsioni: {str(e)}")


# ============================================================
# CLASSIFICAZIONE SEGNALAZIONI ENDPOINTS
# ============================================================

@router.post("/classificazioni", response_model=ClassificazioneSegnalazioneOut, status_code=201)
def crea_classificazione(
    dati: ClassificazioneSegnalazioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    """Crea/aggiorna classificazione automatica per una segnalazione (solo admin/ML)."""
    try:
        return analytics_service.crea_classificazione(
            db,
            dati.segnalazione_id,
            dati.categoria_prevista,
            dati.urgenza_prevista,
            dati.confidence_score,
            dati.modello_utilizzato,
            dati.features_estratte,
        )
    except Exception as e:
        raise HTTPException(400, f"Errore creazione classificazione: {str(e)}")


def _controlla_sede_segnalazione(db: Session, utente: Utente, segnalazione_id: int) -> None:
    if utente.ruolo != "operatore":
        return
    from ..models import Segnalazione, Veicolo

    seg = db.get(Segnalazione, segnalazione_id)
    if seg is None:
        raise HTTPException(404, "Classificazione non trovata")
    veicolo = db.get(Veicolo, seg.veicolo_id) if seg.veicolo_id is not None else None
    if veicolo is None or veicolo.sede_id != utente.sede_id:
        raise HTTPException(403, "Puoi gestire solo le segnalazioni della tua sede")


@router.get("/classificazioni/pending", response_model=list[ClassificazioneSegnalazioneOut])
def get_classificazioni_pending(
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """Elenco classificazioni in attesa di validazione operatore."""
    sede_id = utente.sede_id if utente.ruolo == "operatore" else None
    if utente.ruolo == "operatore" and sede_id is None:
        raise HTTPException(403, "Operatore senza sede assegnata")
    try:
        return analytics_service.get_classificazioni_da_validare(db, limit, sede_id=sede_id)
    except Exception as e:
        raise HTTPException(500, f"Errore recupero classificazioni: {str(e)}")


@router.get("/classificazioni/{segnalazione_id}", response_model=ClassificazioneSegnalazioneOut)
def get_classificazione(
    segnalazione_id: int,
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """Recupera classificazione per una segnalazione."""
    _controlla_sede_segnalazione(db, utente, segnalazione_id)
    try:
        classif = analytics_service.get_classificazione(db, segnalazione_id)
        if not classif:
            raise HTTPException(404, "Classificazione non trovata")
        return classif
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Errore recupero classificazione: {str(e)}")


@router.patch("/classificazioni/{segnalazione_id}/valida", response_model=ClassificazioneSegnalazioneOut)
def valida_classificazione(
    segnalazione_id: int,
    dati: ClassificazioneValidazioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    """Operatore valida la classificazione automatica."""
    _controlla_sede_segnalazione(db, utente, segnalazione_id)
    try:
        return analytics_service.valida_classificazione(
            db, segnalazione_id, utente.id, dati.categoria_reale, dati.urgenza_reale
        )
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(500, f"Errore validazione: {str(e)}")


@router.post("/classificazioni/importa", status_code=201)
def importa_classificazioni(
    csv_rows: list[dict],
    modello: str = "dai_v1",
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    """Importa classificazioni da CSV DAI (solo admin).
    Formato: segnalazione_id, categoria, urgenza, confidence, features...
    """
    try:
        importate, saltate = analytics_service.importa_classificazioni_da_csv(db, csv_rows, modello)
        return {"importate": importate, "saltate": saltate}
    except Exception as e:
        raise HTTPException(500, f"Errore import classificazioni: {str(e)}")

# ============================================================
# KPI DAI + PREVISIONI DOMANDA (dashboard CEO/Operatore)
# ============================================================

@router.get("/kpi-dai/sede/{sede_id}")
def get_kpi_dai_sede(
    sede_id: int,
    limit: int = Query(default=24, le=120),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """KPI mensili del team DAI per una sede (serie storica mese per mese)."""
    if utente.ruolo == "operatore" and utente.sede_id != sede_id:
        raise HTTPException(403, "Puoi consultare solo i KPI della tua sede")
    try:
        from ..schemas import KpiSedeMeseOut
        return [KpiSedeMeseOut.model_validate(k) for k in analytics_service.get_kpi_sede_mese(db, sede_id, limit)]
    except Exception as e:
        raise HTTPException(500, f"Errore recupero KPI DAI: {str(e)}")


@router.get("/kpi-dai/riepilogo")
def get_kpi_dai_riepilogo(
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("admin", "ceo")),
):
    """Per ogni sede, il KPI del mese più recente importato dal DAI."""
    try:
        return analytics_service.get_riepilogo_ultima_mese(db)
    except Exception as e:
        raise HTTPException(500, f"Errore recupero riepilogo KPI: {str(e)}")


@router.get("/previsioni-domanda")
def get_previsioni_domanda(
    sede_id: int | None = None,
    settimane: int = Query(default=8, le=26),
    db: Session = Depends(get_db_read),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin", "ceo")),
):
    """Previsioni di domanda (noleggi previsti per settimana) dal modello DAI.

    L'operatore vede solo la propria sede; admin e CEO tutte.
    """
    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise HTTPException(403, "Operatore senza sede assegnata")
        if sede_id is not None and sede_id != utente.sede_id:
            raise HTTPException(403, "Puoi consultare solo le previsioni della tua sede")
        sede_id = utente.sede_id
    try:
        from ..schemas import PrevisioneDomandaOut
        return [PrevisioneDomandaOut.model_validate(p) for p in analytics_service.get_previsioni_domanda(db, sede_id, settimane)]
    except Exception as e:
        raise HTTPException(500, f"Errore recupero previsioni domanda: {str(e)}")
