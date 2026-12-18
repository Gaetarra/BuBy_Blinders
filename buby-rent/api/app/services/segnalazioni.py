from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..models import Foto, Segnalazione, Utente, Veicolo
from ..schemas import SegnalazioneIn
from .classificatore import classifica_segnalazione_in_sessione


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _filtro_ricerca(db: Session, query, ricerca: str):
    """Filtro testuale: full-text PostgreSQL (tsvector 'italian'), fallback ILIKE.

    Su PostgreSQL usa l'indice GIN su ``testo_tsv`` (colonna generata dalla
    migrazione c3f8a1d2e4b7); su SQLite (test) degrada a ``ILIKE``.
    """
    if db.get_bind().dialect.name == "postgresql":
        return query.filter(
            text("testo_tsv @@ plainto_tsquery('italian', :ricerca)").bindparams(ricerca=ricerca)
        )
    return query.filter(Segnalazione.testo.ilike(f"%{ricerca}%"))


def lista_segnalazioni(
    db: Session, utente: Utente, veicolo_id: int, ricerca: str | None = None
) -> list[Segnalazione]:
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise ValueError("Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")
    query = db.query(Segnalazione).filter(Segnalazione.veicolo_id == veicolo_id)
    if ricerca:
        query = _filtro_ricerca(db, query, ricerca.strip())
    return list(query.order_by(Segnalazione.creato_il.desc()))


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

    foto: list[Foto] = []
    for foto_id in dati.foto_ids:
        foto_obj = db.get(Foto, foto_id)
        if foto_obj is None:
            raise ValueError("Foto non trovata")
        # Un cliente può allegare solo le foto che ha caricato lui stesso
        if utente.ruolo == "cliente" and foto_obj.caricata_da_id != utente.id:
            raise ValueError("Foto non autorizzata")
        if foto_obj not in foto:
            foto.append(foto_obj)

    # Nel dataset DAI di addestramento `nota_operatore` copre solo notifiche ZTL/multe,
    # mentre i report flotta/danni/guasti dello staff usano `tecnico`/`nota_tecnico`.
    mittente_tipo = "cliente" if utente.ruolo == "cliente" else "tecnico"
    canale = "modulo_web" if utente.ruolo == "cliente" else "nota_tecnico"
    segnalazione = Segnalazione(
        veicolo_id=veicolo_id,
        cliente_id=utente.cliente_id if utente.ruolo == "cliente" else None,
        canale=canale,
        categoria=dati.categoria.strip(),
        testo=dati.testo.strip(),
        creato_il=_adesso(),
        foto=foto,
    )
    db.add(segnalazione)
    db.flush()
    classifica_segnalazione_in_sessione(
        db,
        segnalazione,
        mittente_tipo=mittente_tipo,
        canale=canale,
    )
    db.commit()
    db.refresh(segnalazione)
    return segnalazione