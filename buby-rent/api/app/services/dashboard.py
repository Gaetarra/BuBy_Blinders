from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select, true
from sqlalchemy.orm import Session, selectinload

from ..models import (
    STATI_ATTIVI,
    STATI_MANUTENZIONE,
    STATI_PRENOTAZIONE,
    STATI_TRASFERIMENTO,
    STATI_VEICOLO,
    ClassificazioneSegnalazione,
    Cliente,
    ComunicazioneInterna,
    Ispezione,
    Manutenzione,
    Prenotazione,
    Segnalazione,
    Sede,
    Trasferimento,
    Utente,
    Veicolo,
)
from .segnalazioni import _filtro_ricerca


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _controlla_sede(utente: Utente, veicolo: Veicolo):
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise ValueError("Puoi gestire solo i veicoli della tua sede")


def _risolvi_sede_dashboard(utente: Utente, sede_id: int | None) -> int | None:
    """Applica il perimetro di sede per le viste dashboard:
    - operatore: solo la propria sede (403 se ne chiede un'altra)
    - admin: sede_id obbligatorio
    - ceo: sede_id facoltativo (None = tutte le sedi)
    """
    if utente.ruolo not in ("operatore", "admin", "ceo"):
        raise ValueError("Permessi insufficienti")
    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise ValueError("Operatore senza sede assegnata")
        if sede_id is not None and sede_id != utente.sede_id:
            raise ValueError("Puoi consultare solo i dati della tua sede")
        return utente.sede_id
    if utente.ruolo == "admin" and sede_id is None:
        raise ValueError("sede_id obbligatorio per admin")
    return sede_id


def elenco_operatori(db: Session, utente: Utente) -> list[Utente]:
    if utente.ruolo not in ("admin", "ceo"):
        raise ValueError("Permessi insufficienti")
    return list(db.scalars(select(Utente).where(Utente.ruolo == "operatore").order_by(Utente.id)))


def elenco_sedi(db: Session, utente: Utente) -> list[Sede]:
    if utente.ruolo not in ("operatore", "admin", "ceo"):
        raise ValueError("Permessi insufficienti")
    query = select(Sede).order_by(Sede.id)
    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise ValueError("Operatore senza sede assegnata")
        query = query.where(Sede.id == utente.sede_id)
    return list(db.scalars(query))


def dashboard_comunicazioni(db: Session, utente: Utente) -> list[ComunicazioneInterna]:
    if utente.ruolo not in ("operatore", "admin", "ceo"):
        raise ValueError("Permessi insufficienti")
    query = select(ComunicazioneInterna).order_by(ComunicazioneInterna.creato_il.desc())
    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise ValueError("Operatore senza sede assegnata")
        query = query.where(
            or_(
                ComunicazioneInterna.sede_id == utente.sede_id,
                ComunicazioneInterna.sede_id.is_(None),
            )
        )
    return list(db.scalars(query))


def crea_comunicazione(
    db: Session,
    utente: Utente,
    testo: str,
    sede_id: int | None = None,
    veicolo_id: int | None = None,
    assegnato_a_id: int | None = None,
) -> ComunicazioneInterna:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    if veicolo_id is not None:
        veicolo = db.get(Veicolo, veicolo_id)
        if veicolo is None:
            raise ValueError("Veicolo non trovato")
        if utente.ruolo == "operatore" and veicolo.sede_id != utente.sede_id:
            raise ValueError("Puoi usare solo veicoli della tua sede")
        if sede_id is not None and sede_id != veicolo.sede_id:
            raise ValueError("La sede non corrisponde al veicolo")
        sede_id = veicolo.sede_id

    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise ValueError("Operatore senza sede assegnata")
        if sede_id is not None and sede_id != utente.sede_id:
            raise ValueError("Puoi creare comunicazioni solo per la tua sede")
        sede_id = utente.sede_id
        if assegnato_a_id not in (None, utente.id):
            raise ValueError("Puoi assegnare la comunicazione solo a te stesso")

    assegnato = None
    if assegnato_a_id is not None:
        assegnato = db.get(Utente, assegnato_a_id)
        if assegnato is None or assegnato.ruolo != "operatore":
            raise ValueError("L'assegnatario deve essere un operatore")
        if sede_id is not None and assegnato.sede_id != sede_id:
            raise ValueError("L'assegnatario non appartiene alla sede")

    comunicazione = ComunicazioneInterna(
        sede_id=sede_id,
        veicolo_id=veicolo_id,
        testo=testo.strip(),
        creato_da_id=utente.id,
        assegnato_a_id=assegnato_a_id,
    )
    db.add(comunicazione)
    db.commit()
    db.refresh(comunicazione)
    return comunicazione


def assegna_comunicazione(
    db: Session,
    utente: Utente,
    comunicazione_id: int,
    assegnato_a_id: int | None = None,
) -> ComunicazioneInterna:
    if utente.ruolo not in ("operatore", "admin"):
        raise ValueError("Permessi insufficienti")

    comunicazione = db.get(ComunicazioneInterna, comunicazione_id)
    if comunicazione is None:
        raise ValueError("Comunicazione non trovata")
    if utente.ruolo == "operatore" and comunicazione.sede_id not in (None, utente.sede_id):
        raise ValueError("Puoi gestire solo le comunicazioni della tua sede")

    if assegnato_a_id is not None:
        assegnato = db.get(Utente, assegnato_a_id)
        if assegnato is None or assegnato.ruolo != "operatore":
            raise ValueError("L'assegnatario deve essere un operatore")
        if comunicazione.sede_id is not None and assegnato.sede_id != comunicazione.sede_id:
            raise ValueError("L'assegnatario non appartiene alla sede")

    comunicazione.assegnato_a_id = assegnato_a_id
    comunicazione.stato = "presa_in_carico" if assegnato_a_id is not None else "aperta"
    db.commit()
    db.refresh(comunicazione)
    return comunicazione


def dashboard_fermi(db: Session, utente: Utente, sede_id: int | None = None) -> list[dict]:
    sede_id = _risolvi_sede_dashboard(utente, sede_id)

    veicoli = list(
        db.scalars(
            select(Veicolo)
            .where(
                true() if sede_id is None else Veicolo.sede_id == sede_id,
                Veicolo.stato.in_(("in_manutenzione", "danneggiato")),
            )
            .order_by(Veicolo.id)
        )
    )

    fermi = []
    adesso = _adesso()
    for veicolo in veicoli:
        manutenzione = db.scalar(
            select(Manutenzione)
            .where(Manutenzione.veicolo_id == veicolo.id)
            .order_by(Manutenzione.inizio.desc().nullslast())
        )
        segnalazione = db.scalar(
            select(Segnalazione)
            .where(Segnalazione.veicolo_id == veicolo.id)
            .order_by(Segnalazione.creato_il.desc())
        )
        date_fermo = [
            data
            for data in (
                manutenzione.inizio if manutenzione else None,
                segnalazione.creato_il if segnalazione else None,
            )
            if data is not None
        ]
        ultimo_aggiornamento = max(date_fermo, default=adesso)
        giorni_fermo = max(0, (adesso - ultimo_aggiornamento).days)
        priorita = (100 if veicolo.stato == "danneggiato" else 50) + min(giorni_fermo, 30)
        fermi.append(
            {
                "veicolo": veicolo,
                "priorita": priorita,
                "giorni_fermo": giorni_fermo,
                "motivo": (
                    "Danno segnalato" if veicolo.stato == "danneggiato" else "Manutenzione necessaria"
                ),
            }
        )
    return sorted(fermi, key=lambda fermo: (-fermo["priorita"], -fermo["giorni_fermo"]))


def elenco_clienti(db: Session, utente: Utente) -> list[int]:
    if utente.ruolo not in ("operatore", "admin", "ceo"):
        raise ValueError("Permessi insufficienti")
    return list(db.scalars(select(Cliente.id).order_by(Cliente.id)))


def dashboard_flotta(
    db: Session,
    utente: Utente,
    sede_id: int | None = None,
    stato_veicolo: str | None = None,
    stato_prenotazione: str | None = None,
) -> dict:
    sede_id = _risolvi_sede_dashboard(utente, sede_id)

    if stato_veicolo is not None and stato_veicolo not in STATI_VEICOLO:
        raise ValueError("stato_veicolo non valido")
    if stato_prenotazione is not None and stato_prenotazione not in STATI_PRENOTAZIONE:
        raise ValueError("stato_prenotazione non valido")

    conteggi = dict(
        db.execute(
            select(Veicolo.stato, func.count(Veicolo.id))
            .where(true() if sede_id is None else Veicolo.sede_id == sede_id)
            .group_by(Veicolo.stato)
        ).all()
    )

    veicoli_query = select(Veicolo).where(true() if sede_id is None else Veicolo.sede_id == sede_id)
    if stato_veicolo:
        veicoli_query = veicoli_query.where(Veicolo.stato == stato_veicolo)

    prenotazioni_query = (
        select(Prenotazione)
        .options(selectinload(Prenotazione.veicolo))
        .join(Veicolo, Veicolo.id == Prenotazione.veicolo_id)
        .where(true() if sede_id is None else Veicolo.sede_id == sede_id)
    )
    if stato_prenotazione:
        prenotazioni_query = prenotazioni_query.where(Prenotazione.stato == stato_prenotazione)
    else:
        prenotazioni_query = prenotazioni_query.where(Prenotazione.stato.in_(STATI_ATTIVI))

    return {
        "sede_id": sede_id,
        "veicoli_totali": sum(conteggi.values()),
        "veicoli_per_stato": {stato: conteggi.get(stato, 0) for stato in STATI_VEICOLO},
        "veicoli": list(db.scalars(veicoli_query.order_by(Veicolo.id))),
        "prenotazioni": list(db.scalars(prenotazioni_query.order_by(Prenotazione.inizio.desc()))),
    }


def dashboard_prenotazioni(
    db: Session,
    utente: Utente,
    sede_id: int | None = None,
    stato: str | None = None,
    limit: int = 50,
) -> list[Prenotazione]:
    sede_id = _risolvi_sede_dashboard(utente, sede_id)
    if stato is not None and stato not in STATI_PRENOTAZIONE:
        raise ValueError("stato non valido")

    query = (
        select(Prenotazione)
        .options(selectinload(Prenotazione.veicolo))
        .join(Veicolo, Veicolo.id == Prenotazione.veicolo_id)
        .where(true() if sede_id is None else Veicolo.sede_id == sede_id)
    )
    if stato is not None:
        query = query.where(Prenotazione.stato == stato)
    return list(
        db.scalars(
            query.order_by(Prenotazione.inizio.desc(), Prenotazione.id.desc()).limit(limit)
        )
    )


def dashboard_manutenzioni(
    db: Session,
    utente: Utente,
    sede_id: int | None = None,
    stato: str | None = None,
    limit: int = 100,
) -> list[Manutenzione]:
    sede_id = _risolvi_sede_dashboard(utente, sede_id)
    if stato is not None and stato not in STATI_MANUTENZIONE:
        raise ValueError("stato non valido")

    query = (
        select(Manutenzione)
        .options(selectinload(Manutenzione.veicolo))
        .join(Veicolo, Veicolo.id == Manutenzione.veicolo_id)
        .where(true() if sede_id is None else Veicolo.sede_id == sede_id)
    )
    if stato is not None:
        query = query.where(Manutenzione.stato == stato)
    return list(
        db.scalars(
            query.order_by(Manutenzione.inizio.desc().nullslast(), Manutenzione.id.desc()).limit(limit)
        )
    )


def dashboard_trasferimenti(
    db: Session,
    utente: Utente,
    sede_id: int | None = None,
    stato: str | None = None,
    limit: int = 100,
) -> list[Trasferimento]:
    sede_id = _risolvi_sede_dashboard(utente, sede_id)
    if stato is not None and stato not in STATI_TRASFERIMENTO:
        raise ValueError("stato non valido")

    query = select(Trasferimento).options(selectinload(Trasferimento.veicolo))
    if sede_id is not None:
        query = query.where(
            or_(
                Trasferimento.sede_origine_id == sede_id,
                Trasferimento.sede_destinazione_id == sede_id,
            )
        )
    if stato is not None:
        query = query.where(Trasferimento.stato == stato)
    return list(
        db.scalars(
            query.order_by(Trasferimento.inizio.desc().nullslast(), Trasferimento.id.desc()).limit(limit)
        )
    )


def dashboard_segnalazioni(
    db: Session,
    utente: Utente,
    sede_id: int | None = None,
    ricerca: str | None = None,
    categoria: str | None = None,
    solo_pending: bool = False,
    limit: int = 50,
) -> list[dict]:
    """Elenco segnalazioni per sede con ricerca testuale (FTS su PG) e classificazione ML."""
    sede_id = _risolvi_sede_dashboard(utente, sede_id)

    query = (
        db.query(Segnalazione, ClassificazioneSegnalazione)
        .options(selectinload(Segnalazione.veicolo), selectinload(Segnalazione.foto))
        .outerjoin(Veicolo, Veicolo.id == Segnalazione.veicolo_id)
        .outerjoin(
            ClassificazioneSegnalazione,
            ClassificazioneSegnalazione.segnalazione_id == Segnalazione.id,
        )
    )
    if sede_id is not None:
        query = query.filter(Veicolo.sede_id == sede_id)
    if categoria:
        query = query.filter(Segnalazione.categoria == categoria.strip())
    if ricerca and ricerca.strip():
        query = _filtro_ricerca(db, query, ricerca.strip())
    if solo_pending:
        query = query.filter(
            ClassificazioneSegnalazione.id.is_not(None),
            ClassificazioneSegnalazione.validato_il.is_(None),
        ).order_by(
            ClassificazioneSegnalazione.confidence_score.asc(),
            Segnalazione.id.desc(),
        )
    else:
        query = query.order_by(
            Segnalazione.creato_il.desc().nullslast(),
            Segnalazione.id.desc(),
        )

    righe = query.limit(limit).all()
    return [
        {
            "id": seg.id,
            "veicolo_id": seg.veicolo_id,
            "veicolo": seg.veicolo,
            "cliente_id": seg.cliente_id,
            "categoria": seg.categoria,
            "oggetto": seg.oggetto,
            "canale": seg.canale,
            "testo": seg.testo,
            "creato_il": seg.creato_il,
            "foto_ids": seg.foto_ids,
            "classificazione": classif,
        }
        for seg, classif in righe
    ]