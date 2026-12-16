from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models import Trasferimento, Utente, Veicolo
from ..schemas import TrasferimentoIn


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def lista_trasferimenti(db: Session, utente: Utente, veicolo_id: int) -> list[Trasferimento]:
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    return list(
        db.query(Trasferimento)
        .filter(Trasferimento.veicolo_id == veicolo_id)
        .order_by(Trasferimento.inizio.desc().nullslast())
    )


def crea_trasferimento(
    db: Session,
    utente: Utente,
    veicolo_id: int,
    dati: TrasferimentoIn,
) -> Trasferimento:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    if veicolo.sede_id == dati.sede_destinazione_id:
        raise ValueError("La sede di destinazione deve essere diversa da quella di origine")

    inizio = dati.inizio or _adesso()
    if dati.fine is not None and dati.fine < inizio:
        raise ValueError("La data di fine deve essere successiva all'inizio")

    trasferimento = Trasferimento(
        veicolo_id=veicolo_id,
        sede_origine_id=veicolo.sede_id,
        sede_destinazione_id=dati.sede_destinazione_id,
        inizio=inizio,
        fine=dati.fine,
        stato=dati.stato,
        note=dati.note.strip() if dati.note else None,
    )
    veicolo.stato = "in_trasferimento"
    db.add(trasferimento)
    db.commit()
    db.refresh(trasferimento)
    return trasferimento


def aggiorna_trasferimento(
    db: Session,
    utente: Utente,
    trasferimento_id: int,
    stato: str,
) -> Trasferimento:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    if stato not in {"programmato", "in_corso", "completato", "annullato"}:
        raise ValueError("stato non valido")

    trasferimento = db.get(Trasferimento, trasferimento_id)
    if trasferimento is None:
        raise ValueError("Trasferimento non trovato")
    veicolo = db.get(Veicolo, trasferimento.veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")

    trasferimento.stato = stato
    if stato == "completato":
        veicolo.sede_id = trasferimento.sede_destinazione_id
        veicolo.stato = "disponibile"
        trasferimento.fine = trasferimento.fine or _adesso()
    elif stato == "annullato":
        veicolo.stato = "disponibile"
    db.commit()
    db.refresh(trasferimento)
    return trasferimento