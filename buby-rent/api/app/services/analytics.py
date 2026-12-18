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
    """Importa previsioni prezzo da righe CSV (formato DAI), in modo idempotente.

    Accetta `sede_id` numerico oppure `sede` (nome) / `id_sede` (codice TOR/ALB/...).
    Ritorna (importate, saltate).
    """
    codici = {
        "TOR": "Torino Lingotto",
        "ALB": "Alba",
        "BAR": "Bardonecchia",
        "STR": "Stresa",
        "CAS": "Casale Monferrato",
    }
    sedi_db = list(db.scalars(select(Sede)).all())
    nomi_sedi = {s.nome.lower(): s.id for s in sedi_db}
    codici_sedi = {s.codice.upper(): s.id for s in sedi_db if s.codice}
    id_sedi = {s.id for s in sedi_db}

    def _risolvi_sede_id(row: dict) -> int | None:
        raw_id = str(row.get("sede_id") or "").strip()
        if raw_id:
            sid = int(raw_id)
            return sid if not id_sedi or sid in id_sedi else None
        nome = str(row.get("sede") or "").strip().lower()
        if nome and nome in nomi_sedi:
            return nomi_sedi[nome]
        codice = str(row.get("id_sede") or "").strip().upper()
        if codice in codici_sedi:
            return codici_sedi[codice]
        if codice in codici and codici[codice].lower() in nomi_sedi:
            return nomi_sedi[codici[codice].lower()]
        return None

    importate = 0
    saltate = 0
    chiavi_note = {
        "sede_id", "sede", "id_sede", "veicolo_tipo", "data_inizio", "data_fine",
        "prezzo_giornaliero", "prezzo_settimanale", "confidence", "modello", "modello_versione",
    }
    for row in csv_rows:
        try:
            sede_id = _risolvi_sede_id(row)
            veicolo_tipo = str(row.get("veicolo_tipo") or "").strip().lower()
            if sede_id is None or veicolo_tipo not in TIPI_VEICOLO:
                saltate += 1
                continue
            data_inizio = datetime.fromisoformat(str(row["data_inizio"]).strip())
            data_fine = datetime.fromisoformat(str(row["data_fine"]).strip())
            if data_fine <= data_inizio:
                saltate += 1
                continue
            prezzo_g = float(str(row["prezzo_giornaliero"]).replace(",", "."))
            prezzo_s = float(str(row["prezzo_settimanale"]).replace(",", "."))
            confidence = float(str(row.get("confidence") or 0.8).replace(",", "."))
            modello_riga = (
                str(row.get("modello") or row.get("modello_versione") or modello).strip() or modello
            )
            features = {k: v for k, v in row.items() if k not in chiavi_note and v not in (None, "")}
            features_json = json.dumps(features, ensure_ascii=False) if features else None

            esistente = db.scalar(
                select(PrevisionePrezzo).where(
                    PrevisionePrezzo.sede_id == sede_id,
                    PrevisionePrezzo.veicolo_tipo == veicolo_tipo,
                    PrevisionePrezzo.data_inizio == data_inizio,
                    PrevisionePrezzo.data_fine == data_fine,
                    PrevisionePrezzo.modello_utilizzato == modello_riga,
                )
            )
            if esistente:
                esistente.prezzo_giornaliero_previsto = prezzo_g
                esistente.prezzo_settimanale_previsto = prezzo_s
                esistente.confidence_score = confidence
                esistente.features_input = features_json
                esistente.aggiornato_il = _adesso()
            else:
                db.add(
                    PrevisionePrezzo(
                        sede_id=sede_id,
                        veicolo_tipo=veicolo_tipo,
                        data_inizio=data_inizio,
                        data_fine=data_fine,
                        prezzo_giornaliero_previsto=prezzo_g,
                        prezzo_settimanale_previsto=prezzo_s,
                        confidence_score=confidence,
                        modello_utilizzato=modello_riga,
                        features_input=features_json,
                    )
                )
            importate += 1
        except (KeyError, TypeError, ValueError):
            saltate += 1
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
    existing = db.scalar(
        select(ClassificazioneSegnalazione).where(
            ClassificazioneSegnalazione.segnalazione_id == segnalazione_id
        )
    )
    if existing:
        existing.categoria_prevista = categoria
        existing.urgenza_prevista = urgenza
        existing.confidence_score = confidence
        existing.modello_utilizzato = modello
        existing.features_estratte = json.dumps(features, ensure_ascii=False) if features else None
        existing.creato_il = _adesso()
    else:
        existing = ClassificazioneSegnalazione(
            segnalazione_id=segnalazione_id,
            categoria_prevista=categoria,
            urgenza_prevista=urgenza,
            confidence_score=confidence,
            modello_utilizzato=modello,
            features_estratte=json.dumps(features, ensure_ascii=False) if features else None,
        )
        db.add(existing)
    db.commit()
    db.refresh(existing)
    return existing


def get_classificazione(db: Session, segnalazione_id: int) -> Optional[ClassificazioneSegnalazione]:
    return db.scalar(
        select(ClassificazioneSegnalazione).where(
            ClassificazioneSegnalazione.segnalazione_id == segnalazione_id
        )
    )


def get_classificazioni_da_validare(
    db: Session,
    limit: int = 50,
    sede_id: int | None = None,
) -> list[ClassificazioneSegnalazione]:
    """Classificazioni non ancora validate da operatore (opzionalmente filtrate per sede)."""
    query = select(ClassificazioneSegnalazione).where(
        ClassificazioneSegnalazione.validato_il.is_(None)
    )
    if sede_id is not None:
        query = (
            query.join(Segnalazione, Segnalazione.id == ClassificazioneSegnalazione.segnalazione_id)
            .join(Veicolo, Veicolo.id == Segnalazione.veicolo_id)
            .where(Veicolo.sede_id == sede_id)
        )
    return list(
        db.scalars(
            query.order_by(ClassificazioneSegnalazione.confidence_score.asc()).limit(limit)
        )
    )


def valida_classificazione(
    db: Session,
    segnalazione_id: int,
    utente_id: int,
    categoria_reale: str,
    urgenza_reale: str | None = None,
) -> ClassificazioneSegnalazione:
    """Operatore valida la classificazione automatica e aggiorna la categoria sulla segnalazione."""
    classif = get_classificazione(db, segnalazione_id)
    if not classif:
        raise ValueError("Classificazione non trovata")
    classif.validato_da = utente_id
    classif.validato_il = _adesso()
    classif.categoria_reale = categoria_reale
    if urgenza_reale:
        classif.urgenza_prevista = urgenza_reale
    seg = db.get(Segnalazione, segnalazione_id)
    if seg is not None:
        seg.categoria = categoria_reale
    db.commit()
    db.refresh(classif)
    return classif


def importa_classificazioni_da_csv(
    db: Session,
    csv_rows: list[dict],
    modello: str = "dai_v1",
) -> tuple[int, int]:
    """Importa classificazioni da righe CSV (formato DAI), in modo idempotente.

    Accetta `segnalazione_id` numerico oppure `codice_esterno` / `id_comunicazione`
    risolto contro `Segnalazione.codice_esterno`.
    """
    codici_seg = {
        codice: sid
        for codice, sid in db.execute(
            select(Segnalazione.codice_esterno, Segnalazione.id).where(
                Segnalazione.codice_esterno.is_not(None)
            )
        ).all()
    }
    esistenti = {
        c.segnalazione_id: c for c in db.scalars(select(ClassificazioneSegnalazione)).all()
    }
    chiavi_note = {
        "segnalazione_id", "codice_esterno", "id_comunicazione",
        "categoria", "urgenza", "confidence", "modello", "modello_versione",
    }

    importate = 0
    saltate = 0
    for row in csv_rows:
        try:
            raw_id = str(row.get("segnalazione_id") or "").strip()
            if raw_id:
                seg_id = int(raw_id)
            else:
                codice = str(row.get("codice_esterno") or row.get("id_comunicazione") or "").strip()
                seg_id = codici_seg.get(codice)
                if seg_id is None:
                    saltate += 1
                    continue

            categoria = str(row.get("categoria") or "").strip()[:30]
            if not categoria:
                saltate += 1
                continue
            urgenza = (str(row.get("urgenza") or "media").strip().lower() or "media")[:20]
            confidence = float(str(row.get("confidence") or 0.8).replace(",", "."))
            modello_riga = (
                str(row.get("modello") or row.get("modello_versione") or modello).strip() or modello
            )
            features = {k: v for k, v in row.items() if k not in chiavi_note and v not in (None, "")}
            features_json = json.dumps(features, ensure_ascii=False)[:2000] if features else None

            esistente = esistenti.get(seg_id)
            if esistente:
                esistente.categoria_prevista = categoria
                esistente.urgenza_prevista = urgenza
                esistente.confidence_score = confidence
                esistente.modello_utilizzato = modello_riga
                esistente.features_estratte = features_json
                esistente.creato_il = _adesso()
            else:
                nuova = ClassificazioneSegnalazione(
                    segnalazione_id=seg_id,
                    categoria_prevista=categoria,
                    urgenza_prevista=urgenza,
                    confidence_score=confidence,
                    modello_utilizzato=modello_riga,
                    features_estratte=features_json,
                )
                db.add(nuova)
                esistenti[seg_id] = nuova
            importate += 1
        except (KeyError, TypeError, ValueError):
            saltate += 1
    db.commit()
    return importate, saltate

# ============================================================
# IMPORT EXPORT DAI (kpi_sede_mese, previsioni_domanda)
# ============================================================

def importa_kpi_sede_mese(db: Session, righe: list[dict]) -> tuple[int, int]:
    """Importa kpi_sede_mese.csv dal team DAI.

    Mappa il nome/codice sede (ALB, BAR, CAS, STR, TOR o nome completo) all'id
    della tabella `sedi`. Idempotente: una riga (sede, mese) viene aggiornata.
    """
    from ..models import KpiSedeMese, Sede

    codici = {"TOR": "Torino Lingotto", "ALB": "Alba", "BAR": "Bardonecchia", "STR": "Stresa", "CAS": "Casale Monferrato"}
    nomi_sedi = {s.nome: s.id for s in db.scalars(select(Sede)).all()}

    def _sede_id(riga: dict) -> int | None:
        nome = (riga.get("sede") or "").strip()
        codice = (riga.get("id_sede") or "").strip().upper()
        if codice == "TOTALE":
            return None
        if nome in nomi_sedi:
            return nomi_sedi[nome]
        nome_da_codice = codici.get(codice)
        if nome_da_codice and nome_da_codice in nomi_sedi:
            return nomi_sedi[nome_da_codice]
        return None

    def _f(riga: dict, chiave: str, default: float = 0.0) -> float:
        valore = (riga.get(chiave) or "").strip().replace(",", ".")
        try:
            return float(valore)
        except ValueError:
            return default

    importate = saltate = 0
    for riga in righe:
        sede_id = _sede_id(riga)
        mese = (riga.get("mese") or "").strip()
        if sede_id is None or not mese:
            saltate += 1
            continue
        esistente = db.scalar(
            select(KpiSedeMese).where(KpiSedeMese.sede_id == sede_id, KpiSedeMese.mese == mese)
        )
        dati = dict(
            sede_id=sede_id,
            sede_codice=(riga.get("id_sede") or "").strip().upper(),
            sede_nome=(riga.get("sede") or "").strip(),
            mese=mese,
            n_veicoli=int(_f(riga, "n_veicoli")),
            noleggi_totali=int(_f(riga, "noleggi_totali")),
            noleggi_effettivi=int(_f(riga, "noleggi_effettivi")),
            ricavi_eur=_f(riga, "ricavi_eur"),
            ricavo_medio_eur=_f(riga, "ricavo_medio_eur"),
            giorni_noleggiati=_f(riga, "giorni_noleggiati"),
            giorni_flotta=_f(riga, "giorni_flotta"),
            giorni_fermo=_f(riga, "giorni_fermo"),
            tasso_utilizzo=_f(riga, "tasso_utilizzo_%"),
            tasso_utilizzo_netto=_f(riga, "tasso_utilizzo_netto_%"),
            tasso_annullamento=_f(riga, "tasso_annullamento_%"),
            tasso_no_show=_f(riga, "tasso_no_show_%"),
            interventi_manutenzione=_f(riga, "interventi_manut"),
            costo_manutenzione_eur=_f(riga, "costo_manut_eur"),
            valutazione_media=_f(riga, "valutazione_media"),
            importato_il=_adesso(),
        )
        if esistente:
            for campo, valore in dati.items():
                setattr(esistente, campo, valore)
        else:
            db.add(KpiSedeMese(**dati))
        importate += 1
    db.commit()
    return importate, saltate


def importa_previsioni_domanda(db: Session, righe: list[dict]) -> tuple[int, int]:
    """Importa previsioni.csv (domanda per sede/tipo/settimana) dal team DAI."""
    from ..models import PrevisioneDomanda, Sede

    nomi_sedi = {s.nome.lower(): s.id for s in db.scalars(select(Sede)).all()}
    importate = saltate = 0
    for riga in righe:
        nome = (riga.get("sede") or "").strip()
        sede_id = nomi_sedi.get(nome.lower())
        settimana = (riga.get("settimana_inizio") or "").strip()
        if sede_id is None or not settimana:
            saltate += 1
            continue
        try:
            settimana_dt = datetime.fromisoformat(settimana)
        except ValueError:
            saltate += 1
            continue
        esistente = db.scalar(
            select(PrevisioneDomanda).where(
                PrevisioneDomanda.sede_id == sede_id,
                PrevisioneDomanda.tipo_veicolo == (riga.get("tipo_veicolo") or "").strip(),
                PrevisioneDomanda.settimana_inizio == settimana_dt,
            )
        )
        dati = dict(
            sede_id=sede_id,
            sede_nome=nome,
            tipo_veicolo=(riga.get("tipo_veicolo") or "").strip(),
            settimana_inizio=settimana_dt,
            noleggi_previsti=float((riga.get("noleggi_previsti") or "0").replace(",", ".")),
            modello_versione=(riga.get("modello_versione") or "ridge_v1").strip(),
            importato_il=_adesso(),
        )
        if esistente:
            for campo, valore in dati.items():
                setattr(esistente, campo, valore)
        else:
            db.add(PrevisioneDomanda(**dati))
        importate += 1
    db.commit()
    return importate, saltate


def get_previsioni_domanda(
    db: Session,
    sede_id: int | None = None,
    settimane: int = 8,
) -> list:
    """Previsioni di domanda, ordinate per settimana; opzionalmente per una sede."""
    from ..models import PrevisioneDomanda

    query = select(PrevisioneDomanda).order_by(
        PrevisioneDomanda.settimana_inizio, PrevisioneDomanda.sede_id, PrevisioneDomanda.tipo_veicolo
    )
    if sede_id is not None:
        query = query.where(PrevisioneDomanda.sede_id == sede_id)
    return list(db.scalars(query.limit(settimane * 15)))


def get_kpi_sede_mese(db: Session, sede_id: int | None = None, limit: int = 200) -> list:
    """KPI mensili DAI, ordinati dal mese più recente; opzionalmente per una sede."""
    from ..models import KpiSedeMese

    query = select(KpiSedeMese).order_by(KpiSedeMese.mese.desc(), KpiSedeMese.sede_id)
    if sede_id is not None:
        query = query.where(KpiSedeMese.sede_id == sede_id)
    return list(db.scalars(query.limit(limit)))


def get_riepilogo_ultima_mese(db: Session) -> list[dict]:
    """Per ogni sede, il KPI del mese più recente importato (per le card della dashboard)."""
    from ..models import KpiSedeMese, Sede

    righe = db.scalars(
        select(KpiSedeMese).order_by(KpiSedeMese.sede_id, KpiSedeMese.mese.desc())
    ).all()
    ultimi: dict[int, KpiSedeMese] = {}
    for riga in righe:
        if riga.sede_id not in ultimi:
            ultimi[riga.sede_id] = riga
    risultato = []
    for sede in db.scalars(select(Sede).order_by(Sede.id)).all():
        kpi = ultimi.get(sede.id)
        risultato.append(
            {
                "sede_id": sede.id,
                "sede_nome": sede.nome,
                "mese": kpi.mese if kpi else None,
                "n_veicoli": kpi.n_veicoli if kpi else 0,
                "noleggi_effettivi": kpi.noleggi_effettivi if kpi else 0,
                "ricavi_eur": kpi.ricavi_eur if kpi else 0.0,
                "tasso_utilizzo": kpi.tasso_utilizzo if kpi else 0.0,
                "giorni_fermo": kpi.giorni_fermo if kpi else 0.0,
                "tasso_annullamento": kpi.tasso_annullamento if kpi else 0.0,
                "valutazione_media": kpi.valutazione_media if kpi else 0.0,
            }
        )
    return risultato
