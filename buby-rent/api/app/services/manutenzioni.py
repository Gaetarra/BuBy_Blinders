from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..models import Manutenzione, Utente, Veicolo
from ..schemas import ManutenzioneIn


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def lista_manutenzioni(db: Session, utente: Utente, veicolo_id: int) -> list[Manutenzione]:
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    return list(
        db.query(Manutenzione)
        .filter(Manutenzione.veicolo_id == veicolo_id)
        .order_by(Manutenzione.inizio.desc().nullslast())
    )


def crea_manutenzione(
    db: Session,
    utente: Utente,
    veicolo_id: int,
    dati: ManutenzioneIn,
) -> Manutenzione:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")

    inizio = dati.inizio or _adesso()
    if dati.fine is not None and dati.fine < inizio:
        raise ValueError("La data di fine deve essere successiva all'inizio")

    manutenzione = Manutenzione(
        veicolo_id=veicolo_id,
        descrizione=dati.descrizione.strip(),
        stato=dati.stato,
        inizio=inizio,
        fine=dati.fine,
    )
    if dati.stato in {"programmata", "in_corso"}:
        veicolo.stato = "in_manutenzione"
    db.add(manutenzione)
    db.commit()
    db.refresh(manutenzione)
    return manutenzione