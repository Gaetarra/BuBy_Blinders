"""Partizioni mensili di ``access_log`` (Sprint 2 roadmap scalabilità).

Il worker chiama ``assecura_partizioni_access_log`` una volta al giorno e
all'avvio: crea le partizioni del mese corrente e del successivo se non
esistono (naming ``access_log_YYYYMM``, allineato alla migrazione
``d4e5f6a7b8c9``). Su SQLite (test) è un no-op che restituisce 0.

Se il mese è già coperto dalla partizione ``access_log_default`` la creazione
viene saltata: la DEFAULT è il rete di sicurezza, non va contendata.
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

log = logging.getLogger("buby.partizioni")


def _mese_corrente(adesso: datetime) -> datetime:
    return adesso.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def assecura_partizioni_access_log(db: Session, mesi_forward: int = 1) -> int:
    """Crea le partizioni mensili mancanti per access_log. Restituisce quante ne ha create."""
    if db.get_bind().dialect.name != "postgresql":
        return 0

    adesso = datetime.now(timezone.utc).replace(tzinfo=None)
    base = _mese_corrente(adesso)
    create = 0
    for offset in range(mesi_forward + 1):
        mese = base + timedelta(days=32 * offset)
        mese = _mese_corrente(mese)
        fine = _mese_corrente(mese + timedelta(days=32))
        nome = f"access_log_{mese.strftime('%Y%m')}"
        gia_presente = db.scalar(
            text("SELECT 1 FROM pg_class WHERE relname = :nome"), {"nome": nome}
        )
        if gia_presente:
            continue
        try:
            db.execute(
                text(
                    f"CREATE TABLE IF NOT EXISTS {nome} PARTITION OF access_log "
                    "FOR VALUES FROM (:da) TO (:a)"
                ),
                {"da": mese, "a": fine},
            )
            create += 1
        except Exception as errore:  # noqa: BLE001 - es. mese già coperto dalla DEFAULT
            db.rollback()
            log.warning("partizione %s non creata: %s", nome, type(errore).__name__)
    db.commit()
    return create