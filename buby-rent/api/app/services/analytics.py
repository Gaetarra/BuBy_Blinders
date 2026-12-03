from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
import json

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..models import (
    KPI,
    PrevisionePrezzo,
    ClassificazioneSegnalazione,
    Prenotazione,
    Segnalazione,
    Veicolo,
    Sede,
    Manutenzione,
    Ispezione,
    STATI_VEICOLO,
    STATI_PRENOTAZIONE,
    STATI_ATTIVI,
    TIPI_VEICOLO,
)


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def calcola_kpi_sede(
    db: Session,
    sede_id: int,
    periodo_inizio: datetime,
    periodo_fine: datetime,
    versione_modello: str = "1.0",
) -> KPI:
    """Calcola KPI aggregati per una sede in un periodo."""

    # Conteggio veicoli per stato
    veicoli_counts = dict(
        db.execute(
            select(Veicolo.stato, func.count(Veicolo.id))
            .where(Veicolo.sede_id == sede_id)
            .group_by(Veicolo.stato)
        ).all()
    )

    # Prenotazioni nel periodo
    prenotazioni_query = (
        select(Prenotazione)
        .join(Veicolo, Veicolo.id == Prenotazione.veicolo_id)
        .where(
            Veicolo.sede_id == sede_id,
            Prenotazione.inizio >= periodo_inizio,
            Prenotazione.fine <= periodo_fine,
        )
    )

    prenotazioni = list(db.scalars(prenotazioni_query))

    prenotazioni_counts = {}
    for p in prenotazioni:
        prenotazioni_counts[p.stato] = prenotazioni_counts.get(p.stato, 0) + 1

    # Giorni noleggio e km totali
    giorni_noleggio = 0
    km_percorsi = 0
    for p in prenotazioni:
        if p.stato in ("conclusa", "in_corso"):
            giorni = (p.fine - p.inizio).days
            if giorni > 0:
                giorni_noleggio += giorni
    # KM da ispezioni check-out
    km_query = (
        select(func.sum(Ispezione.km - func.lag(Ispezione.km).over(partition_by=Ispezione.prenotazione_id, order_by=Ispezione.creato_il)))
        .join(Prenotazione, Prenotazione.id == Ispezione.prenotazione_id)
        .join(Veicolo, Veicolo.id == Prenotazione.veicolo_id)
        .where(
            Veicolo.sede_id == sede_id,
            Ispezione.fase == "riconsegna",
            Ispezione.km.is_not(None),
        )
    )
    km_result = db.execute(km_query).scalar()
    km_percorsi = km_result or 0

    # Tasso utilizzo: giorni noleggio / (veicoli_totali * giorni periodo)
    veicoli_totali = sum(veicoli_counts.values())
    giorni_periodo = max(1, (periodo_fine - periodo_inizio).days)
    tasso_utilizzo = 0.0
    if veicoli_totali > 0 and giorni_periodo > 0:
        max_giorni_disponibili = veicoli_totali * giorni_periodo
        tasso_utilizzo = min(100.0, (giorni_noleggio / max_giorni_disponibili) * 100)

    # Ricavi stimati (semplificato: tariffa media * giorni)
    ricavi_stimati = giorni_noleggio * 50.0  # Placeholder, da integrare con tariffe reali

    # Manutenzioni nel periodo
    manutenzioni = list(
        db.scalars(
            select(Manutenzione)
            .join(Veicolo, Veicolo.id == Manutenzione.veicolo_id)
            .where(
                Veicolo.sede_id == sede_id,
                Manutenzione.inizio >= periodo_inizio,
                Manutenzione.inizio <= periodo_fine,
            )
        )
    )
    manutenzioni_completate = sum(1 for m in manutenzioni if m.stato == "completata")
    manutenzioni_programmate = sum(1 for m in manutenzioni if m.stato == "programmata")
    giorni_fermo_manutenzione = sum(
        (m.fine - m.inizio).days for m in manutenzioni if m.inizio and m.fine and m.stato == "completata"
    )

    # Segnalazioni nel periodo
    segnalazioni = list(
        db.scalars(
            select(Segnalazione)
            .join(Veicolo, Veicolo.id == Segnalazione.veicolo_id)
            .where(
                Veicolo.sede_id == sede_id,
                Segnalazione.creato_il >= periodo_inizio,
                Segnalazione.creato_il <= periodo_fine,
            )
        )
    )
    segnalazioni_danni = sum(1 for s in segnalazioni if s.categoria == "danno")
    segnalazioni_guasti = sum(1 for s in segnalazioni if s.categoria == "guasto")

    kpi = KPI(
        sede_id=sede_id,
        periodo_inizio=periodo_inizio,
        periodo_fine=periodo_fine,
        veicoli_totali=veicoli_totali,
        veicoli_disponibili=veicoli_counts.get("disponibile", 0),
        veicoli_noleggiati=veicoli_counts.get("noleggiato", 0),
        veicoli_in_manutenzione=veicoli_counts.get("in_manutenzione", 0),
        veicoli_danneggiati=veicoli_counts.get("danneggiato", 0),
        veicoli_in_trasferimento=veicoli_counts.get("in_trasferimento", 0),
        prenotazioni_totali=len(prenotazioni),
        prenotazioni_concluse=prenotazioni_counts.get("conclusa", 0),
        prenotazioni_annullate=prenotazioni_counts.get("annullata", 0),
        prenotazioni_in_corso=prenotazioni_counts.get("in_corso", 0),
        giorni_noleggio_totali=giorni_noleggio,
        km_percorsi_totali=km_percorsi,
        tasso_utilizzo=round(tasso_utilizzo, 2),
        ricavi_stimati=round(ricavi_stimati, 2),
        manutenzioni_programmate=manutenzioni_programmate,
        manutenzioni_completate=manutenzioni_completate,
        giorni_fermo_manutenzione=giorni_fermo_manutenzione,
        segnalazioni_totali=len(segnalazioni),
        segnalazioni_danni=segnalazioni_danni,
        segnalazioni_guasti=segnalazioni_guasti,
        versione_modello=versione_modello,
    )

    return kpi


def salva_kpi(db: Session, kpi: KPI) -> KPI:
    """Salva o aggiorna KPI (upsert per sede+periodo)."""
    existing = db.scalar(
        select(KPI).where(
            KPI.sede_id == kpi.sede_id,
            KPI.periodo_inizio == kpi.periodo_inizio,
            KPI.periodo_fine == kpi.periodo_fine,
        )
    )
    if existing:
        # Aggiorna campi
        for attr in [
            "veicoli_totali", "veicoli_disponibili", "veicoli_noleggiati",
            "veicoli_in_manutenzione", "veicoli_danneggiati", "veicoli_in_trasferimento",
            "prenotazioni_totali", "prenotazioni_concluse", "prenotazioni_annullate",
            "prenotazioni_in_corso", "giorni_noleggio_totali", "km_percorsi_totali",
            "tasso_utilizzo", "ricavi_stimati", "manutenzioni_programmate",
            "manutenzioni_completate", "giorni_fermo_manutenzione",
            "segnalazioni_totali", "segnalazioni_danni", "segnalazioni_guasti",
            "versione_modello", "calcolato_il",
        ]:
            setattr(existing, attr, getattr(kpi, attr))
        existing.calcolato_il = _adesso()
        db.commit()
        db.refresh(existing)
        return existing
    else:
        db.add(kpi)
        db.commit()
        db.refresh(kpi)
        return kpi


def calcola_e_salva_kpi_tutte_sedi(
    db: Session,
    periodo_inizio: datetime,
    periodo_fine: datetime,
    versione_modello: str = "1.0",
) -> list[KPI]:
    """Calcola e salva KPI per tutte le sedi."""
    sedi = list(db.scalars(select(Sede).order_by(Sede.id)))
    kpi_list = []
    for sede in sedi:
        kpi = calcola_kpi_sede(db, sede.id, periodo_inizio, periodo_fine, versione_modello)
        saved = salva_kpi(db, kpi)
        kpi_list.append(saved)
    return kpi_list


def get_kpi_sede(
    db: Session,
    sede_id: int,
    periodo_inizio: Optional[datetime] = None,
    periodo_fine: Optional[datetime] = None,
    limit: int = 10,
) -> list[KPI]:
    """Recupera KPI per una sede con filtri opzionali."""
    query = select(KPI).where(KPI.sede_id == sede_id)
    if periodo_inizio:
        query = query.where(KPI.periodo_inizio >= periodo_inizio)
    if periodo_fine:
        query = query.where(KPI.periodo_fine <= periodo_fine)
    query = query.order_by(KPI.periodo_inizio.desc()).limit(limit)
    return list(db.scalars(query))


def get_kpi_tutte_sedi(
    db: Session,
    periodo_inizio: Optional[datetime] = None,
    periodo_fine: Optional[datetime] = None,
) -> list[KPI]:
    """Recupera KPI più recenti per tutte le sedi."""
    subquery = (
        select(KPI.id)
        .where(
            (KPI.periodo_inizio >= periodo_inizio) if periodo_inizio else True,
            (KPI.periodo_fine <= periodo_fine) if periodo_fine else True,
        )
        .order_by(KPI.sede_id, KPI.periodo_inizio.desc())
        .distinct(KPI.sede_id)
        .subquery()
    )
    query = select(KPI).where(KPI.id.in_(select(subquery.c.id)))
    return list(db.scalars(query))


# ============================================================
# PREVISIONI PREZZO
# ============================================================

def crea_previsione_prezzo(
    db: Session,
    sede_id: int,
    veicolo_tipo: str,
    data_inizio: datetime,
    data_fine: datetime,
    prezzo_giornaliero: float,
    prezzo_settimanale: float,
    confidence_score: float,
    modello: str = "dai_v1",
    features: dict | None = None,
) -> PrevisionePrezzo:
    """Crea una nuova previsione prezzo."""
    previsione = PrevisionePrezzo(
        sede_id=sede_id,
        veicolo_tipo=veicolo_tipo,
        data_inizio=data_inizio,
        data_fine=data_fine,
        prezzo_giornaliero_previsto=prezzo_giornaliero,
        prezzo_settimanale_previsto=prezzo_settimanale,
        confidence_score=confidence_score,
        modello_utilizzato=modello,
        features_input=json.dumps(features) if features else None,
    )
    db.add(previsione)
    db.commit()
    db.refresh(previsione)
    return previsione


def get_previsioni_prezzo(
    db: Session,
    sede_id: Optional[int] = None,
    veicolo_tipo: Optional[str] = None,
    data_da: Optional[datetime] = None,
    data_a: Optional[datetime] = None,
    limit: int = 100,
) -> list[PrevisionePrezzo]:
    """Recupera previsioni prezzo con filtri."""
    query = select(PrevisionePrezzo)
    if sede_id:
        query = query.where(PrevisionePrezzo.sede_id == sede_id)
    if veicolo_tipo:
        query = query.where(PrevisionePrezzo.veicolo_tipo == veicolo_tipo)
    if data_da:
        query = query.where(PrevisionePrezzo.data_inizio >= data_da)
    if data_a:
        query = query.where(PrevisionePrezzo.data_fine <= data_a)
    query = query.order_by(PrevisionePrezzo.data_inizio).limit(limit)
    return list(db.scalars(query))


def get_miglior_prezzo_per_periodo(
    db: Session,
    sede_id: int,
    veicolo_tipo: str,
    data_inizio: datetime,
    data_fine: datetime,
) -> Optional[PrevisionePrezzo]:
    """Ottiene la previsione con confidence più alta per un periodo."""
    query = (
        select(PrevisionePrezzo)
        .where(
            PrevisionePrezzo.sede_id == sede_id,
            PrevisionePrezzo.veicolo_tipo == veicolo_tipo,
            PrevisionePrezzo.data_inizio <= data_inizio,
            PrevisionePrezzo.data_fine >= data_fine,
        )
        .order_by(PrevisionePrezzo.confidence_score.desc())
        .limit(1)
    )
    return db.scalar(query)


def importa_previsioni_da_csv(
    db: Session,
    csv_rows: list[dict],
    modello: str = "dai_v1",
) -> tuple[int, int]:
    """Importa previsioni da righe CSV (formato DAI).
    Ritorna (importate, saltate).
    """
    importate = 0
    saltate = 0
    for row in csv_rows:
        try:
            # Attesi: sede_id, veicolo_tipo, data_inizio, data_fine, prezzo_giornaliero, prezzo_settimanale, confidence
            previsione = PrevisionePrezzo(
                sede_id=int(row["sede_id"]),
                veicolo_tipo=row["veicolo_tipo"],
                data_inizio=datetime.fromisoformat(row["data_inizio"]),
                data_fine=datetime.fromisoformat(row["data_fine"]),
                prezzo_giornaliero_previsto=float(row["prezzo_giornaliero"]),
                prezzo_settimanale_previsto=float(row["prezzo_settimanale"]),
                confidence_score=float(row.get("confidence", 0.8)),
                modello_utilizzato=modello,
                features_input=json.dumps({k: v for k, v in row.items() if k not in [
                    "sede_id", "veicolo_tipo", "data_inizio", "data_fine",
                    "prezzo_giornaliero", "prezzo_settimanale", "confidence"
                ]}),
            )
            db.add(previsione)
            importate += 1
        except Exception as e:
            saltate += 1
            # Log error
            print(f"Errore import previsione: {e}, row: {row}")
    db.commit()
    return importate, saltate


# ============================================================
# CLASSIFICAZIONE SEGNALAZIONI
# ============================================================

def crea_classificazione(
    db: Session,
    segnalazione_id: int,
    categoria: str,
    urgenza: str,
    confidence: float,
    modello: str = "dai_v1",
    features: dict | None = None,
) -> ClassificazioneSegnalazione:
    """Crea o aggiorna classificazione per una segnalazione."""
    existing = db.get(ClassificazioneSegnalazione, segnalazione_id)
    if existing:
        existing.categoria_prevista = categoria
        existing.urgenza_prevista = urgenza
        existing.confidence_score = confidence
        existing.modello_utilizzato = modello
        existing.features_estratte = json.dumps(features) if features else None
        existing.creato_il = _adesso()
    else:
        existing = ClassificazioneSegnalazione(
            segnalazione_id=segnalazione_id,
            categoria_prevista=categoria,
            urgenza_prevista=urgenza,
            confidence_score=confidence,
            modello_utilizzato=modello,
            features_estratte=json.dumps(features) if features else None,
        )
        db.add(existing)
    db.commit()
    db.refresh(existing)
    return existing


def get_classificazione(db: Session, segnalazione_id: int) -> Optional[ClassificazioneSegnalazione]:
    return db.get(ClassificazioneSegnalazione, segnalazione_id)


def get_classificazioni_da_validare(
    db: Session,
    limit: int = 50,
) -> list[ClassificazioneSegnalazione]:
    """Classificazioni non ancora validate da operatore."""
    return list(
        db.scalars(
            select(ClassificazioneSegnalazione)
            .where(ClassificazioneSegnalazione.validato_da.is_(None))
            .order_by(ClassificazioneSegnalazione.confidence_score.asc())  # Priorità bassa confidence
            .limit(limit)
        )
    )


def valida_classificazione(
    db: Session,
    segnalazione_id: int,
    utente_id: int,
    categoria_reale: str,
    urgenza_reale: str | None = None,
) -> ClassificazioneSegnalazione:
    """Operatore valida la classificazione automatica."""
    classif = db.get(ClassificazioneSegnalazione, segnalazione_id)
    if not classif:
        raise ValueError("Classificazione non trovata")
    classif.validato_da = utente_id
    classif.validato_il = _adesso()
    classif.categoria_reale = categoria_reale
    if urgenza_reale:
        classif.urgenza_prevista = urgenza_reale
    db.commit()
    db.refresh(classif)
    return classif


def importa_classificazioni_da_csv(
    db: Session,
    csv_rows: list[dict],
    modello: str = "dai_v1",
) -> tuple[int, int]:
    """Importa classificazioni da righe CSV (formato DAI).
    Attesi: segnalazione_id, categoria, urgenza, confidence, features...
    """
    importate = 0
    saltate = 0
    for row in csv_rows:
        try:
            classif = ClassificazioneSegnalazione(
                segnalazione_id=int(row["segnalazione_id"]),
                categoria_prevista=row["categoria"],
                urgenza_prevista=row.get("urgenza", "media"),
                confidence_score=float(row.get("confidence", 0.8)),
                modello_utilizzato=modello,
                features_estratte=json.dumps({k: v for k, v in row.items() if k not in [
                    "segnalazione_id", "categoria", "urgenza", "confidence"
                ]}),
            )
            db.add(classif)
            importate += 1
        except Exception as e:
            saltate += 1
            print(f"Errore import classificazione: {e}, row: {row}")
    db.commit()
    return importate, saltate