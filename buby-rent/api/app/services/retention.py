"""Job di retention: limitazione della conservazione (GDPR art. 5, princ. 1 lett. e).

Azioni automatiche idempotenti:
1. Email in coda inviate da RETENTION_EMAIL_INVII_GG: cancellate (contengono dati cifrati).
2. Clienti anonimizzati da RETENTION_CLIENTI_GG dopo l'ultimo noleggio: email/nome azzerati
   se non già anonimi. Le prenotazioni restano (obbligo contabile, art. 17.3.b).
3. Foto orfane (metadato senza file o viceversa) più vecchie di RETENTION_FOTO_GG: rimosse.
4. Audit log oltre RETENTION_AUDIT_GG: ruotato (conservato come prova di conformità).

Uso: docker compose exec api python -m app.retention   (o job schedulato nel worker)
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import AccessLog, Cliente, EmailDaInviare, Foto, Prenotazione, STATI_ATTIVI
from . import uploads

DEFAULT_EMAIL_INVII_GG = 90
DEFAULT_CLIENTI_GG = 365 * 2  # 2 anni dall'ultimo noleggio
DEFAULT_FOTO_GG = 365 * 3
DEFAULT_AUDIT_GG = 365 * 5


def _adesso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def pulisci_email_inviate(db: Session, giorni: int) -> int:
    """Cancella le email già inviate più vecchie di `giorni` giorni."""
    limite = _adesso() - timedelta(days=giorni)
    inviate = list(
        db.scalars(
            select(EmailDaInviare).where(
                EmailDaInviare.stato == "inviata",
                EmailDaInviare.inviata_il.is_not(None),
                EmailDaInviare.inviata_il < limite,
            )
        )
    )
    for email in inviate:
        db.delete(email)
    db.commit()
    return len(inviate)


def anonimizza_clienti_inattivi(db: Session, giorni: int) -> int:
    """Anonimizza i clienti senza prenotazioni attive e senza noleggi recenti.

    Un cliente è "inattivo" se non ha prenotazioni attive E l'ultima prenotazione
    conclusa è più vecchia di `giorni` giorni. Nome → "Cliente archiviato",
    email → valore anonimo; prenotazioni e segnalazioni restano collegate (id only).
    """
    limite = _adesso() - timedelta(days=giorni)
    clienti = list(db.scalars(select(Cliente).where(Cliente.anonimizzato_il.is_(None))))
    anonimizzati = 0
    for cliente in clienti:
        attive = db.scalar(
            select(Prenotazione.id)
            .where(Prenotazione.cliente_id == cliente.id, Prenotazione.stato.in_(STATI_ATTIVI))
            .limit(1)
        )
        if attive:
            continue
        ultima = db.scalar(
            select(Prenotazione.fine)
            .where(Prenotazione.cliente_id == cliente.id, Prenotazione.stato == "conclusa")
            .order_by(Prenotazione.fine.desc())
            .limit(1)
        )
        if ultima is not None and ultima > limite:
            continue
        cliente.nome = "Cliente archiviato"
        cliente.email = f"archiviato-{cliente.id}@anonimo.invalid"
        cliente.anonimizzato_il = _adesso()
        anonimizzati += 1
    db.commit()
    return anonimizzati


def pulisci_foto_orfane(db: Session, giorni: int) -> int:
    """Rimuove foto senza file (S3 o disco) e file senza metadati più vecchie di `giorni`."""
    limite = _adesso() - timedelta(days=giorni)
    rimosse = 0
    foto_vecchie = list(db.scalars(select(Foto).where(Foto.creato_il < limite)))
    for foto in foto_vecchie:
        if not uploads.file_disponibile(foto.nome_file):
            db.delete(foto)  # metadato senza file
            rimosse += 1
    db.commit()

    if uploads.storage_s3():
        # Oggetti nel bucket senza metadato (upload interrotti, residui)
        nomi_db = {f.nome_file for f in db.scalars(select(Foto)).all()}
        rimosse += uploads.purga_oggetti_orfani(nomi_db, limite)
    elif uploads.cartella_upload.is_dir():
        # File su disco senza metadati (scartati da upload interrotti)
        nomi_db = {f.nome_file for f in db.scalars(select(Foto)).all()}
        for file in uploads.cartella_upload.iterdir():
            if file.is_file() and file.name not in nomi_db:
                if file.stat().st_mtime < limite.timestamp():
                    file.unlink(missing_ok=True)
                    rimosse += 1
    return rimosse


def ruota_audit_log(db: Session, giorni: int) -> int:
    """Elimina le voci di audit più vecchie di `giorni` (rotazione, non cancellazione totale)."""
    limite = _adesso() - timedelta(days=giorni)
    vecchie = list(db.scalars(select(AccessLog).where(AccessLog.creato_il < limite)))
    for voce in vecchie:
        db.delete(voce)
    db.commit()
    return len(vecchie)


def esegui_retention(
    db: Session,
    email_gg: int = DEFAULT_EMAIL_INVII_GG,
    clienti_gg: int = DEFAULT_CLIENTI_GG,
    foto_gg: int = DEFAULT_FOTO_GG,
    audit_gg: int = DEFAULT_AUDIT_GG,
) -> dict[str, int]:
    """Esegue tutte le azioni di retention e restituisce il report."""
    return {
        "email_inviate_cancellate": pulisci_email_inviate(db, email_gg),
        "clienti_anonimizzati": anonimizza_clienti_inattivi(db, clienti_gg),
        "foto_rimosse": pulisci_foto_orfane(db, foto_gg),
        "audit_rotato": ruota_audit_log(db, audit_gg),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Job di retention GDPR (limitazione conservazione)")
    parser.add_argument("--email-gg", type=int, default=DEFAULT_EMAIL_INVII_GG, help="giorni di conservazione email inviate")
    parser.add_argument("--clienti-gg", type=int, default=DEFAULT_CLIENTI_GG, help="giorni dall'ultimo noleggio prima dell'anonimizzazione")
    parser.add_argument("--foto-gg", type=int, default=DEFAULT_FOTO_GG, help="giorni di conservazione foto")
    parser.add_argument("--audit-gg", type=int, default=DEFAULT_AUDIT_GG, help="giorni di conservazione audit log")
    args = parser.parse_args()

    with SessionLocal() as db:
        report = esegui_retention(db, args.email_gg, args.clienti_gg, args.foto_gg, args.audit_gg)
    for chiave, valore in report.items():
        print(f"{chiave:<28} {valore}")
    sys.exit(0)


if __name__ == "__main__":
    main()