from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Cliente, Utente
from ..schemas import UtenteAdminIn
from ..security import hash_password
from ..crypto import blind_index


def elenco_utenti(db: Session) -> list[Utente]:
    return list(db.scalars(select(Utente).order_by(Utente.id)))


def crea_utente(db: Session, dati: UtenteAdminIn) -> Utente:
    indice = blind_index(dati.email)
    esiste = db.scalar(select(Utente.id).where(Utente.email_idx == indice)) or db.scalar(
        select(Cliente.id).where(Cliente.email_idx == indice)
    )
    if esiste:
        raise ValueError("Email gia registrata")

    cliente_id = dati.cliente_id
    if dati.ruolo == "cliente":
        if cliente_id is None:
            # Crea un nuovo cliente se non esiste
            if not dati.email or not dati.password:
                raise ValueError("Email e password obbligatori per creare un cliente")
            cliente = Cliente(tipo="privato", nome="Da completare", email=dati.email)
            db.add(cliente)
            db.flush()
            cliente_id = cliente.id

    utente = Utente(
        email=dati.email,
        password_hash=hash_password(dati.password),
        ruolo=dati.ruolo,
        cliente_id=cliente_id,
        sede_id=dati.sede_id if dati.ruolo == "operatore" else None,
    )
    db.add(utente)
    db.commit()
    db.refresh(utente)
    return utente


def aggiorna_utente(db: Session, utente_id: int, dati: UtenteAdminIn) -> Utente:
    utente = db.get(Utente, utente_id)
    if utente is None:
        raise ValueError("Utente non trovato")

    # Verifica email duplicata (escluso l'utente corrente)
    indice = blind_index(dati.email)
    esiste = db.scalar(
        select(Utente.id).where(Utente.email_idx == indice, Utente.id != utente_id)
    ) or db.scalar(select(Cliente.id).where(Cliente.email_idx == indice))
    if esiste:
        raise ValueError("Email gia registrata")

    utente.email = dati.email
    utente.password_hash = hash_password(dati.password)
    utente.ruolo = dati.ruolo
    utente.sede_id = dati.sede_id if dati.ruolo == "operatore" else None
    utente.cliente_id = dati.cliente_id if dati.ruolo == "cliente" else None

    db.commit()
    db.refresh(utente)
    return utente


def elimina_utente(db: Session, utente_id: int) -> None:
    utente = db.get(Utente, utente_id)
    if utente is None:
        raise ValueError("Utente non trovato")
    db.delete(utente)
    db.commit()