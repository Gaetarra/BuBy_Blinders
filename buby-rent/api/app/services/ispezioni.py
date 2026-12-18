from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    Foto,
    Ispezione,
    Prenotazione,
    Segnalazione,
    Utente,
    Veicolo,
    STATI_ATTIVI,
)
from ..schemas import IspezioneIn
from .classificatore import classifica_segnalazione_in_sessione


def _risolvi_foto(
    db: Session, utente: Utente, foto_id: int | None, veicolo: Veicolo
) -> int | None:
    """Valida la foto allegata all'ispezione (backlog §9.5: prima foto_url
    era accettata dal contratto e scartata dal servizio).

    Regole: la foto deve esistere; chi la allega deve essere l'uploadante,
    un admin, oppure la foto deve essere della sede del veicolo. Le foto
    caricate dai clienti (sede NULL) non sono allegabili da operatori.
    """
    if foto_id is None:
        return None
    foto = db.get(Foto, foto_id)
    if foto is None:
        raise ValueError("Foto non trovata")
    if foto.caricata_da_id == utente.id:
        return foto.id
    if utente.ruolo == "admin":
        return foto.id
    if foto.sede_id is not None and foto.sede_id == veicolo.sede_id:
        return foto.id
    raise ValueError("Foto non autorizzata per questa sede")


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def lista_ispezioni(db: Session, utente: Utente, prenotazione_id: int) -> list[Ispezione]:
    prenotazione = db.get(Prenotazione, prenotazione_id)
    if prenotazione is None:
        raise ValueError("Prenotazione non trovata")
    veicolo = db.get(Veicolo, prenotazione.veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    return list(
        db.query(Ispezione)
        .filter(Ispezione.prenotazione_id == prenotazione_id)
        .order_by(Ispezione.creato_il.desc())
    )


def checkin_prenotazione(
    db: Session,
    utente: Utente,
    prenotazione_id: int,
    dati: IspezioneIn,
) -> Prenotazione:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    prenotazione = db.get(Prenotazione, prenotazione_id)
    if prenotazione is None:
        raise ValueError("Prenotazione non trovata")
    veicolo = db.get(Veicolo, prenotazione.veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    if prenotazione.stato not in {"richiesta", "confermata"}:
        raise ValueError("La prenotazione non e in uno stato idoneo al check-in")
    if veicolo.stato in {"noleggiato", "in_manutenzione", "danneggiato", "in_trasferimento"}:
        raise ValueError("Il veicolo non e disponibile per il check-in")
    if any(
        ispezione.fase == "ritiro"
        for ispezione in db.scalars(
            select(Ispezione).where(Ispezione.prenotazione_id == prenotazione.id)
        )
    ):
        raise ValueError("Il check-in e gia stato registrato")
    if dati.km is not None and dati.km < veicolo.km:
        raise ValueError("I km del ritiro non possono essere inferiori a quelli registrati")

    prenotazione.stato = "in_corso"
    veicolo.stato = "noleggiato"
    if dati.km is not None:
        veicolo.km = dati.km
    db.add(
        Ispezione(
            prenotazione_id=prenotazione.id,
            fase="ritiro",
            km=dati.km,
            carburante=dati.carburante,
            batteria=dati.batteria,
            foto_id=_risolvi_foto(db, utente, dati.foto_id, veicolo),
            note=dati.note,
        )
    )
    db.commit()
    db.refresh(prenotazione)
    # Carica esplicitamente la relazione veicolo per la risposta PrenotazioneOut
    prenotazione.veicolo = db.get(Veicolo, prenotazione.veicolo_id)
    return prenotazione


def checkout_prenotazione(
    db: Session,
    utente: Utente,
    prenotazione_id: int,
    dati: IspezioneIn,
) -> Prenotazione:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    prenotazione = db.get(Prenotazione, prenotazione_id)
    if prenotazione is None:
        raise ValueError("Prenotazione non trovata")
    veicolo = db.get(Veicolo, prenotazione.veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    if prenotazione.stato != "in_corso":
        raise ValueError("La prenotazione non e in corso")
    if dati.km is not None and dati.km < veicolo.km:
        raise ValueError("I km della riconsegna non possono diminuire")
    if db.scalar(
        select(Ispezione.id).where(
            Ispezione.prenotazione_id == prenotazione.id,
            Ispezione.fase == "riconsegna",
        )
    ):
        raise ValueError("Il check-out e gia stato registrato")

    prenotazione.stato = "conclusa"
    veicolo.stato = "danneggiato" if dati.danni_rilevati else "disponibile"
    if dati.km is not None:
        veicolo.km = dati.km
    db.add(
        Ispezione(
            prenotazione_id=prenotazione.id,
            fase="riconsegna",
            km=dati.km,
            carburante=dati.carburante,
            batteria=dati.batteria,
            foto_id=_risolvi_foto(db, utente, dati.foto_id, veicolo),
            note=dati.note,
        )
    )
    if dati.danni_rilevati:
        segnalazione = Segnalazione(
            veicolo_id=veicolo.id,
            cliente_id=prenotazione.cliente_id,
            canale="nota_tecnico",
            categoria="danno",
            testo=dati.note or "Danno rilevato al check-out",
            creato_il=_adesso(),
        )
        db.add(segnalazione)
        db.flush()
        classifica_segnalazione_in_sessione(
            db,
            segnalazione,
            mittente_tipo="tecnico",
            canale="nota_tecnico",
        )
    db.commit()
    db.refresh(prenotazione)
    prenotazione.veicolo = db.get(Veicolo, prenotazione.veicolo_id)
    return prenotazione