from sqlalchemy.orm import Session

from ..models import Segnalazione, Utente, Veicolo
from ..schemas import SegnalazioneIn


def lista_segnalazioni(db: Session, utente: Utente, veicolo_id: int) -> list[Segnalazione]:
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    return list(
        db.query(Segnalazione)
        .filter(Segnalazione.veicolo_id == veicolo_id)
        .order_by(Segnalazione.creato_il.desc())
    )


def crea_segnalazione(
    db: Session,
    utente: Utente,
    veicolo_id: int,
    dati: SegnalazioneIn,
) -> Segnalazione:
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    elif utente.ruolo == "cliente" and utente.cliente_id is None:
        raise ValueError("Solo i clienti possono aprire segnalazioni")

    segnalazione = Segnalazione(
        veicolo_id=veicolo_id,
        cliente_id=utente.cliente_id if utente.ruolo == "cliente" else None,
        categoria=dati.categoria.strip(),
        testo=dati.testo.strip(),
    )
    db.add(segnalazione)
    db.commit()
    db.refresh(segnalazione)
    return segnalazione