from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..availability import veicoli_disponibili
from ..database import get_db
from ..deps import richiedi_ruoli
from ..models import Manutenzione, Sede, Utente, Veicolo
from ..schemas import SedeOut, StatoIn, VeicoloDisponibileOut, VeicoloOut
from ..services.tariffe import tariffe_veicoli_per_periodo

router = APIRouter(prefix="/veicoli", tags=["veicoli"])


@router.get("/sedi", response_model=list[SedeOut])
def sedi_noleggio(
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("cliente", "operatore", "admin", "ceo")),
):
    query = select(Sede).order_by(Sede.nome)
    if utente.ruolo == "operatore":
        if utente.sede_id is None:
            raise HTTPException(403, "Operatore senza sede assegnata")
        query = query.where(Sede.id == utente.sede_id)
    return list(db.scalars(query))


@router.get("/disponibili", response_model=list[VeicoloDisponibileOut])
def disponibili(
    sede_id: int,
    da: datetime,
    a: datetime = Query(..., description="Fine del periodo"),
    tipo: str | None = None,
    db: Session = Depends(get_db),
):
    """Ricerca pubblica: non richiede login."""
    veicoli = veicoli_disponibili(db, sede_id, da, a, tipo)
    tariffe = tariffe_veicoli_per_periodo(db, veicoli, da, a)
    risultati = []
    for veicolo in veicoli:
        tariffa = tariffe.get(veicolo.id)
        prezzo_giornaliero = float(tariffa.tariffa_giorno_eur) if tariffa and tariffa.tariffa_giorno_eur is not None else None
        prezzo_settimanale = float(tariffa.tariffa_settimana_eur) if tariffa and tariffa.tariffa_settimana_eur is not None else None
        sconto = tariffa.sconto_durata_3gg_pct > 0 if tariffa else False
        risultato = VeicoloDisponibileOut.model_validate(veicolo).model_copy(
            update={
                "supplemento_km_illimitati_giorno_eur": (
                    float(tariffa.supplemento_km_illimitati_giorno_eur)
                    if tariffa
                    and tariffa.supplemento_km_illimitati_giorno_eur is not None
                    else None
                ),
                "assistenza_stradale_giorno_eur": (
                    float(tariffa.assistenza_stradale_giorno_eur)
                    if tariffa
                    and tariffa.assistenza_stradale_giorno_eur is not None
                    else None
                ),
                "prezzo_giornaliero": prezzo_giornaliero,
                "prezzo_settimanale": prezzo_settimanale,
                "sconto": sconto,
            }
        )
        risultati.append(risultato)
    return risultati


@router.patch("/{veicolo_id}/stato", response_model=VeicoloOut)
def cambia_stato(
    veicolo_id: int,
    dati: StatoIn,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise HTTPException(404, "Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise HTTPException(403, "Puoi gestire solo i veicoli della tua sede")
    veicolo.stato = dati.stato
    db.commit()
    db.refresh(veicolo)
    return veicolo


@router.post("/{veicolo_id}/rientro-servizio", response_model=VeicoloOut)
def rientro_servizio(
    veicolo_id: int,
    db: Session = Depends(get_db),
    utente: Utente = Depends(richiedi_ruoli("operatore", "admin")),
):
    veicolo = db.get(Veicolo, veicolo_id)
    if veicolo is None:
        raise HTTPException(404, "Veicolo non trovato")
    if utente.ruolo == "operatore" and utente.sede_id != veicolo.sede_id:
        raise HTTPException(403, "Puoi gestire solo i veicoli della tua sede")
    veicolo.stato = "disponibile"
    manutenzioni = db.query(Manutenzione).filter(
        Manutenzione.veicolo_id == veicolo_id,
        Manutenzione.stato.in_(("programmata", "in_corso")),
    )
    for manutenzione in manutenzioni:
        manutenzione.stato = "completata"
        manutenzione.fine = datetime.now()
    db.commit()
    db.refresh(veicolo)
    return veicolo
