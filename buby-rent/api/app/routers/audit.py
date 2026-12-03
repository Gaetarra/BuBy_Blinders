"""Audit nominativo degli accessi ai dati personali (sola consultazione admin)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import richiedi_ruoli
from ..models import Utente
from ..schemas import AccessLogOut
from ..services import audit

router = APIRouter(prefix="/admin/audit", tags=["admin"])


@router.get("", response_model=list[AccessLogOut])
def elenco_accessi(
    utente_id: int | None = Query(default=None, description="Filtra per utente"),
    azione: str | None = Query(default=None, description="Filtra per azione"),
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("admin")),
):
    """Elenco degli accessi ai dati personali registrati nell'audit log (solo admin).

    Le voci non contengono dati personali: solo utente, azione, oggetto (id) e quando.
    """
    return [AccessLogOut.model_validate(a) for a in audit.elenco_accessi(db, utente_id, azione, limit)]