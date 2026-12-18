"""Worker per la coda email e il job di retention GDPR.

Avvio: ``python -m app.worker``.

La retention (limitazione della conservazione, GDPR art. 5) viene eseguita una
volta al giorno; la finestra oraria è configurabile con RETENTION_HOUR (default 3).
"""

from datetime import datetime, timezone
from email.message import EmailMessage
import logging
import os
import smtplib
import time

from sqlalchemy import select

from .config import settings
from .database import SessionLocal
from .models import EmailDaInviare
from .services import partizioni
from .services.retention import esegui_retention

log = logging.getLogger("buby.worker")

RETENTION_HOUR = int(os.getenv("RETENTION_HOUR") or "3")


def _adesso():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def invia_coda() -> None:
    with SessionLocal() as db:
        messaggi = list(
            db.scalars(
                select(EmailDaInviare)
                .where(
                    EmailDaInviare.stato == "da_inviare",
                    EmailDaInviare.tentativi < 5,
                )
                .order_by(EmailDaInviare.id)
                .limit(20)
            )
        )
        for messaggio in messaggi:
            messaggio.tentativi += 1
            try:
                contenuto = EmailMessage()
                contenuto["From"] = settings.mail_from
                contenuto["To"] = messaggio.destinatario
                contenuto["Subject"] = messaggio.oggetto
                contenuto.set_content(messaggio.corpo or "")
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
                    if settings.smtp_starttls:
                        smtp.starttls()
                    if settings.smtp_user:
                        smtp.login(settings.smtp_user, settings.smtp_password)
                    smtp.send_message(contenuto)
                messaggio.stato = "inviata"
                messaggio.inviata_il = _adesso()
                messaggio.corpo = None
            except (OSError, smtplib.SMTPException) as errore:
                messaggio.errore = type(errore).__name__
                if messaggio.tentativi >= 5:
                    messaggio.stato = "errore"
            db.commit()


_ultima_giornata_retention = ""


def esegui_retention_se_scaduta() -> None:
    """Esegue la retention una volta al giorno, nell'ora configurata."""
    global _ultima_giornata_retention
    adesso = _adesso()
    oggi = adesso.strftime("%Y-%m-%d")
    if adesso.hour != RETENTION_HOUR or oggi == _ultima_giornata_retention:
        return
    with SessionLocal() as db:
        from .models import AccessLog

        ultima = db.scalar(
            select(AccessLog.creato_il)
            .where(AccessLog.azione == "job_retention")
            .order_by(AccessLog.creato_il.desc())
            .limit(1)
        )
        if ultima is not None and ultima.date() == adesso.date():
            _ultima_giornata_retention = oggi
            return
        try:
            report = esegui_retention(db)
            log.info("retention completata: %s", report)
            db.add(
                AccessLog(
                    utente_id=None,
                    ruolo="sistema",
                    azione="job_retention",
                    dettaglio=str(report)[:255],
                    creato_il=adesso,
                )
            )
            db.commit()
            _ultima_giornata_retention = oggi
        except Exception as errore:  # noqa: BLE001
            db.rollback()
            log.warning("retention fallita: %s", type(errore).__name__)


_ultima_giornata_partizioni = ""


def assicurapartizioni_se_scadute() -> None:
    """Crea le partizioni mensili di access_log una volta al giorno (Sprint 2)."""
    global _ultima_giornata_partizioni
    oggi = _adesso().strftime("%Y-%m-%d")
    if oggi == _ultima_giornata_partizioni:
        return
    _ultima_giornata_partizioni = oggi
    with SessionLocal() as db:
        try:
            create = partizioni.assecura_partizioni_access_log(db)
            if create:
                log.info("partizioni access_log create: %s", create)
        except Exception as errore:  # noqa: BLE001
            db.rollback()
            log.warning("errore ciclo partizioni: %s", type(errore).__name__)


def main() -> None:
    log.info("worker avviato")
    while True:
        invia_coda()
        try:
            esegui_retention_se_scaduta()
        except Exception as errore:  # noqa: BLE001
            log.warning("errore ciclo retention: %s", type(errore).__name__)
        try:
            assicurapartizioni_se_scadute()
        except Exception as errore:  # noqa: BLE001
            log.warning("errore ciclo partizioni: %s", type(errore).__name__)
        time.sleep(settings.poll_seconds)


if __name__ == "__main__":
    main()
