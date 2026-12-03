"""Audit nominativo degli accessi ai dati personali (GDPR art. 32: tracciabilità).

Regole:
- Si registra CHI (utente e ruolo) ha fatto COSA (azione) su QUALE oggetto (solo id).
- NON si scrivono mai nei log i dati personali letti (nome, email, testo cifrato).
- La scrittura non deve mai interrompere la richiesta: errori ignorati in silenzio.
"""

from fastapi import Request
from sqlalchemy.orm import Session

from ..models import AccessLog, Utente


def registra_accesso(
    db: Session,
    utente: Utente,
    azione: str,
    oggetto: str | None = None,
    dettaglio: str | None = None,
    request: Request | None = None,
) -> None:
    """Registra un accesso a dati personali. Idempotente di fatto, fallisce in silenzio."""
    try:
        ip = None
        user_agent = None
        if request is not None:
            ip = request.client.host if request.client else None
            user_agent = (request.headers.get("user-agent") or "")[:255]
        db.add(
            AccessLog(
                utente_id=utente.id,
                ruolo=utente.ruolo,
                azione=azione[:50],
                oggetto=oggetto[:120] if oggetto else None,
                dettaglio=dettaglio[:255] if dettaglio else None,
                ip=ip,
                user_agent=user_agent,
            )
        )
        db.commit()
    except Exception:  # noqa: BLE001 - l'audit non deve rompere la richiesta
        db.rollback()


# Azioni standard (costanti per evitare typo)
LETTURA_CLIENTI = "lettura_clienti"
EXPORT_GDPR = "export_gdpr"
RETTIFICA_GDPR = "rettifica_gdpr"
CANCELLAZIONE_GDPR = "cancellazione_gdpr"
LETTURA_DATO_CIFRATO = "lettura_dato_cifrato"
UPLOAD_FOTO = "upload_foto"
LETTURA_FOTO = "lettura_foto"


def elenco_accessi(
    db: Session,
    utente_id: int | None = None,
    azione: str | None = None,
    limit: int = 100,
) -> list[AccessLog]:
    """Consulta l'audit log (solo admin). Filtri opzionali per utente e azione."""
    from sqlalchemy import select

    query = select(AccessLog).order_by(AccessLog.creato_il.desc()).limit(limit)
    if utente_id is not None:
        query = query.where(AccessLog.utente_id == utente_id)
    if azione:
        query = query.where(AccessLog.azione == azione)
    return list(db.scalars(query))