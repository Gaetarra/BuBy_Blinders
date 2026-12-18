from datetime import datetime, timezone

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session

from .models import (
    STATI_ATTIVI,
    STATI_NON_NOLEGGIABILI,
    Manutenzione,
    Prenotazione,
    Trasferimento,
    Veicolo,
)

# Interventi/trasferimenti che bloccano il veicolo nel periodo pianificato
STATI_MANUTENZIONE_BLOCCANTI = ("programmata", "in_corso")
STATI_TRASFERIMENTO_BLOCCANTI = ("programmato", "in_corso")


def _adesso_utc_senza_fuso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalizza_utc_senza_fuso(data: datetime) -> datetime:
    return (
        data.astimezone(timezone.utc).replace(tzinfo=None)
        if data.tzinfo is not None
        else data
    )


def ha_sovrapposizioni(
    veicolo_id,
    inizio: datetime,
    fine: datetime,
    escludi_prenotazione_id: int | None = None,
):
    """Due periodi si sovrappongono se inizio_A < fine_B e fine_A > inizio_B."""
    inizio = normalizza_utc_senza_fuso(inizio)
    fine = normalizza_utc_senza_fuso(fine)
    criteri = [
        Prenotazione.veicolo_id == veicolo_id,
        Prenotazione.stato.in_(STATI_ATTIVI),
        Prenotazione.inizio < fine,
        Prenotazione.fine > inizio,
    ]
    if escludi_prenotazione_id is not None:
        criteri.append(Prenotazione.id != escludi_prenotazione_id)
    return exists().where(*criteri)


def ha_impegni_pianificati(veicolo_id, inizio: datetime, fine: datetime):
    """True se il veicolo ha manutenzione o trasferimento pianificato nel periodo.

    Backlog §9.2: un veicolo con un intervento ``programmata``/``in_corso`` o un
    trasferimento ``programmato``/``in_corso`` non è noleggiabile in quel periodo
    anche se il suo stato anagrafico è ``disponibile``.

    Finestre a scadenza aperta (``fine`` NULL) bloccano dall'inizio in poi;
    righe senza data di inizio sono ignorate (periodo non calcolabile).
    """
    inizio = normalizza_utc_senza_fuso(inizio)
    fine = normalizza_utc_senza_fuso(fine)
    manutenzione = exists().where(
        Manutenzione.veicolo_id == veicolo_id,
        Manutenzione.stato.in_(STATI_MANUTENZIONE_BLOCCANTI),
        Manutenzione.inizio.is_not(None),
        Manutenzione.inizio < fine,
        or_(Manutenzione.fine.is_(None), Manutenzione.fine > inizio),
    )
    trasferimento = exists().where(
        Trasferimento.veicolo_id == veicolo_id,
        Trasferimento.stato.in_(STATI_TRASFERIMENTO_BLOCCANTI),
        Trasferimento.inizio.is_not(None),
        Trasferimento.inizio < fine,
        or_(Trasferimento.fine.is_(None), Trasferimento.fine > inizio),
    )
    return or_(manutenzione, trasferimento)


def stato_veicolo_bloccante(adesso: datetime | None = None):
    """True se il veicolo e bloccato su tutte le date per stato o rientro incerto.

    Blocca:
    - stati non noleggiabili (in_manutenzione, danneggiato, in_trasferimento);
    - noleggi in_corso con fine gia scaduta (veicolo non ancora rientrato);
    - stato 'noleggiato' senza un noleggio in_corso con fine futura certa;
    - stato 'prenotato' senza una prenotazione attiva con fine futura certa.
    """
    riferimento = (
        normalizza_utc_senza_fuso(adesso)
        if adesso is not None
        else _adesso_utc_senza_fuso()
    )
    ha_in_corso_scaduto = exists().where(
        Prenotazione.veicolo_id == Veicolo.id,
        Prenotazione.stato == "in_corso",
        Prenotazione.fine <= riferimento,
    )
    ha_in_corso_futuro = exists().where(
        Prenotazione.veicolo_id == Veicolo.id,
        Prenotazione.stato == "in_corso",
        Prenotazione.fine > riferimento,
    )
    ha_attiva_futura = exists().where(
        Prenotazione.veicolo_id == Veicolo.id,
        Prenotazione.stato.in_(STATI_ATTIVI),
        Prenotazione.fine > riferimento,
    )
    return or_(
        Veicolo.stato.in_(STATI_NON_NOLEGGIABILI),
        ha_in_corso_scaduto,
        and_(Veicolo.stato == "noleggiato", ~ha_in_corso_futuro),
        and_(Veicolo.stato == "prenotato", ~ha_attiva_futura),
    )


def veicolo_bloccato_per_stato(
    db: Session, veicolo: Veicolo, adesso: datetime | None = None
) -> bool:
    """Verifica sullo stato/rientro per un singolo veicolo (usata da POST /prenotazioni)."""
    return (
        db.scalar(
            select(Veicolo.id).where(
                Veicolo.id == veicolo.id,
                stato_veicolo_bloccante(adesso),
            )
        )
        is not None
    )


def veicoli_disponibili(
    db: Session,
    sede_id: int,
    inizio: datetime,
    fine: datetime,
    tipo: str | None = None,
    adesso: datetime | None = None,
) -> list[Veicolo]:
    inizio = normalizza_utc_senza_fuso(inizio)
    fine = normalizza_utc_senza_fuso(fine)
    query = select(Veicolo).where(
        Veicolo.sede_id == sede_id,
        ~stato_veicolo_bloccante(adesso),
        ~ha_sovrapposizioni(Veicolo.id, inizio, fine),
        ~ha_impegni_pianificati(Veicolo.id, inizio, fine),
    )
    if tipo:
        query = query.where(Veicolo.tipo == tipo)
    return list(db.scalars(query.order_by(Veicolo.id)))
