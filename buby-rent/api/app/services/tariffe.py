from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models import Tariffa, Veicolo


def tariffe_veicoli_per_periodo(
    db: Session, veicoli: Sequence[Veicolo], inizio: datetime, fine: datetime
) -> dict[int, Tariffa]:
    """Restituisce le tariffe valide per i veicoli nel periodo specificato.
    
    Usa la FK tariffa_id per caricare direttamente la tariffa associata,
    verificando che sia attiva e valida per il periodo richiesto.
    """
    if not veicoli:
        return {}

    # Estrae i tariffa_id unici dei veicoli che ne hanno uno
    tariffa_ids = {v.tariffa_id for v in veicoli if v.tariffa_id is not None}
    if not tariffa_ids:
        return {}

    ultimo_giorno = (fine - timedelta(microseconds=1)).date()
    tariffe = db.scalars(
        select(Tariffa).where(
            Tariffa.id.in_(tariffa_ids),
            Tariffa.attiva.is_(True),
            Tariffa.valido_dal <= inizio.date(),
            Tariffa.valido_al >= ultimo_giorno,
        )
    )
    tariffe_per_id = {t.id: t for t in tariffe}

    risultato: dict[int, Tariffa] = {}
    for veicolo in veicoli:
        if veicolo.tariffa_id and veicolo.tariffa_id in tariffe_per_id:
            risultato[veicolo.id] = tariffe_per_id[veicolo.tariffa_id]
    return risultato


def tariffa_veicolo_per_periodo(
    db: Session, veicolo: Veicolo, inizio: datetime, fine: datetime
) -> Tariffa | None:
    return tariffe_veicoli_per_periodo(db, [veicolo], inizio, fine).get(veicolo.id)
