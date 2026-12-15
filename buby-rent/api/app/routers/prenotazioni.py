import math

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..availability import (
    ha_impegni_pianificati,
    ha_sovrapposizioni,
    veicolo_bloccato_per_stato,
)
from ..database import get_db
from ..deps import utente_corrente
from ..email_uscita import accoda_email
from ..models import (
    STATI_PRENOTAZIONE_ANNULLABILI,
    Cliente,
    Prenotazione,
    Utente,
    Veicolo,
)
from ..schemas import PrenotazioneIn, PrenotazioneOut
from ..services.tariffe import tariffa_veicolo_per_periodo

router = APIRouter(prefix="/prenotazioni", tags=["prenotazioni"])


def _data_leggibile(data) -> str:
    return data.strftime("%d/%m/%Y alle %H:%M")


@router.post("", response_model=PrenotazioneOut, status_code=201)
def crea(
    dati: PrenotazioneIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    if utente.ruolo == "ceo":
        raise HTTPException(403, "Il CEO ha accesso in sola lettura")
    if utente.ruolo == "cliente":
        cliente_id = utente.cliente_id  # un cliente prenota solo per se stesso
    elif dati.cliente_id is not None:
        cliente_id = dati.cliente_id
    else:
        raise HTTPException(422, "cliente_id obbligatorio per operatori e admin")

    # blocca la riga del veicolo: due richieste simultanee sullo stesso mezzo si accodano
    veicolo = db.scalar(
        select(Veicolo).where(Veicolo.id == dati.veicolo_id).with_for_update()
    )
    if veicolo is None:
        raise HTTPException(404, "Veicolo non trovato")
    if db.get(Cliente, cliente_id) is None:
        raise HTTPException(404, "Cliente non trovato")
    if veicolo_bloccato_per_stato(db, veicolo):
        raise HTTPException(409, "Veicolo non noleggiabile")
    if db.scalar(select(ha_sovrapposizioni(veicolo.id, dati.inizio, dati.fine))):
        raise HTTPException(409, "Veicolo gia prenotato nel periodo richiesto")
    if db.scalar(select(ha_impegni_pianificati(veicolo.id, dati.inizio, dati.fine))):
        raise HTTPException(409, "Veicolo in manutenzione o in trasferimento nel periodo richiesto")

    tariffa = tariffa_veicolo_per_periodo(db, veicolo, dati.inizio, dati.fine)
    if dati.km_illimitati and (
        tariffa is None or tariffa.supplemento_km_illimitati_giorno_eur is None
    ):
        raise HTTPException(422, "Supplemento km illimitati non disponibile per il periodo")
    if dati.assistenza_stradale and (
        tariffa is None or tariffa.assistenza_stradale_giorno_eur is None
    ):
        raise HTTPException(422, "Assistenza stradale non disponibile per il periodo")

    # Calcola il numero di giorni a scatti di 24 ore arrotondati per eccesso
    giorni = max(1, math.ceil((dati.fine - dati.inizio).total_seconds() / 86400))

    # Calcola supplementi
    supplemento_km = 0
    if dati.km_illimitati and tariffa and tariffa.supplemento_km_illimitati_giorno_eur:
        supplemento_km = float(tariffa.supplemento_km_illimitati_giorno_eur) * giorni

    supplemento_assistenza = 0
    if dati.assistenza_stradale and tariffa and tariffa.assistenza_stradale_giorno_eur:
        supplemento_assistenza = float(tariffa.assistenza_stradale_giorno_eur) * giorni

    prenotazione = Prenotazione(
        veicolo_id=veicolo.id,
        veicolo=veicolo,
        cliente_id=cliente_id,
        sede_ritiro_id=veicolo.sede_id,
        sede_riconsegna_id=veicolo.sede_id,
        inizio=dati.inizio,
        fine=dati.fine,
        stato="confermata",
        assistenza_stradale=dati.assistenza_stradale,
        km_illimitati=dati.km_illimitati,
        extra_servizi_eur=supplemento_km + supplemento_assistenza,
    )
    db.add(prenotazione)
    db.flush()
    cliente = db.get(Cliente, cliente_id)
    if not cliente.email.endswith("@anonimo.invalid"):
        accoda_email(
            db,
            destinatario=cliente.email,
            oggetto=f"Prenotazione BR-{prenotazione.id:06d} confermata",
            corpo=(
                f"La prenotazione per il veicolo {veicolo.targa} è stata confermata. "
                f"Periodo: {_data_leggibile(dati.inizio)} - {_data_leggibile(dati.fine)}."
            ),
        )
    db.commit()
    return db.scalar(
        select(Prenotazione)
        .where(Prenotazione.id == prenotazione.id)
        .options(selectinload(Prenotazione.veicolo))
    )


@router.get("", response_model=list[PrenotazioneOut])
def elenco(
    cliente_id: int | None = None,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    query = (
        select(Prenotazione)
        .options(selectinload(Prenotazione.veicolo))
        .order_by(Prenotazione.inizio.desc())
    )
    if utente.ruolo == "cliente":
        query = query.where(Prenotazione.cliente_id == utente.cliente_id)  # solo le proprie
    elif cliente_id is not None:
        query = query.where(Prenotazione.cliente_id == cliente_id)
    return list(db.scalars(query))


@router.post("/{prenotazione_id}/annulla", response_model=PrenotazioneOut)
def annulla(
    prenotazione_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(utente_corrente),
):
    if utente.ruolo != "cliente":
        raise HTTPException(403, "Solo i clienti possono annullare le proprie prenotazioni")

    prenotazione = db.scalar(
        select(Prenotazione)
        .where(
            Prenotazione.id == prenotazione_id,
            Prenotazione.cliente_id == utente.cliente_id,
        )
        .options(selectinload(Prenotazione.veicolo))
    )
    if prenotazione is None:
        raise HTTPException(404, "Prenotazione non trovata")
    if prenotazione.stato not in STATI_PRENOTAZIONE_ANNULLABILI:
        raise HTTPException(409, "La prenotazione non è annullabile nello stato attuale")

    prenotazione.stato = "annullata"
    db.commit()
    return db.scalar(
        select(Prenotazione)
        .where(Prenotazione.id == prenotazione_id)
        .options(selectinload(Prenotazione.veicolo))
    )
