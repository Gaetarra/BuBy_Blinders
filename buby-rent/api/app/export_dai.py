"""Export pseudonimizzato verso il team DAI (backlog §9.3).

Produce CSV senza nomi ed email e con i testi liberi ripuliti dagli
identificatori (email, telefoni, codici fiscali, IBAN): il team analisi
riceve ``cliente_id`` al posto delle anagrafiche e nessun dato personale
lascia l'API. I testi liberatori restano leggibili dai modelli (non sono
cifrati), a differenza dei campi cifrati che non sarebbero analizzabili.

Limite dichiarato: la ripulitura usa espressioni regolari su pattern noti
(email/telefoni/CF/IBAN); nomi di persona scritti in testo libero non sono
riconoscibili e vanno evitati in fase di inserimento (vedi DOCUMENTAZIONE).

Uso: docker compose exec api python -m app.export_dai --out-dir /tmp/dai_export
"""

import argparse
import csv
import re
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Prenotazione, Segnalazione, Sede, Veicolo

RIMOSSO = "[rimosso]"

_PATTERNS_PERSONALI = (
    re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),  # email
    re.compile(r"\bIT\d{2}[A-Z0-9]{10,27}\b"),  # IBAN
    re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b"),  # codice fiscale
    re.compile(r"(?:\+39[\s.-]?)?3\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b"),  # mobile IT (10 cifre)
    re.compile(r"(?:\+39[\s.-]?)?0\d{2,4}[\s.-]?\d{6,8}\b"),  # fisso IT
)


def sana_testo(testo: str | None) -> str:
    """Sostituisce email, telefoni, CF e IBAN con ``[rimosso]``."""
    pulito = testo or ""
    for pattern in _PATTERNS_PERSONALI:
        pulito = pattern.sub(RIMOSSO, pulito)
    return pulito


def esporta(db: Session, out_dir: Path) -> dict[str, int]:
    """Scrive i CSV pseudonimizzati in ``out_dir`` e restituisce i conteggi."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nomi_sedi = {s.id: s.nome for s in db.scalars(select(Sede))}
    targhe = {v.id: v.targa for v in db.scalars(select(Veicolo))}

    conteggi: dict[str, int] = {}

    percorso_prenotazioni = out_dir / "prenotazioni_pseudonimizzate.csv"
    with percorso_prenotazioni.open("w", newline="", encoding="utf-8") as file:
        scrittore = csv.writer(file)
        scrittore.writerow(
            [
                "prenotazione_id", "cliente_id", "targa",
                "sede_ritiro", "sede_riconsegna",
                "inizio", "fine", "stato", "canale", "formula_tariffa",
            ]
        )
        for p in db.scalars(select(Prenotazione).order_by(Prenotazione.id)):
            scrittore.writerow(
                [
                    p.id, p.cliente_id, targhe.get(p.veicolo_id),
                    nomi_sedi.get(p.sede_ritiro_id), nomi_sedi.get(p.sede_riconsegna_id),
                    p.inizio.isoformat() if p.inizio else "",
                    p.fine.isoformat() if p.fine else "",
                    p.stato, p.canale, p.formula_tariffa or "",
                ]
            )
            conteggi["prenotazioni"] = conteggi.get("prenotazioni", 0) + 1

    percorso_segnalazioni = out_dir / "segnalazioni_pseudonimizzate.csv"
    with percorso_segnalazioni.open("w", newline="", encoding="utf-8") as file:
        scrittore = csv.writer(file)
        scrittore.writerow(
            ["segnalazione_id", "cliente_id", "targa", "categoria", "testo_pseudonimizzato", "creato_il"]
        )
        for s in db.scalars(select(Segnalazione).order_by(Segnalazione.id)):
            scrittore.writerow(
                [
                    s.id, s.cliente_id, targhe.get(s.veicolo_id) if s.veicolo_id else "",
                    s.categoria, sana_testo(s.testo),
                    s.creato_il.isoformat() if s.creato_il else "",
                ]
            )
            conteggi["segnalazioni"] = conteggi.get("segnalazioni", 0) + 1

    return conteggi


def main() -> None:
    parser = argparse.ArgumentParser(description="Export pseudonimizzato per il team DAI")
    parser.add_argument("--out-dir", default="dai_export", help="cartella di destinazione dei CSV")
    args = parser.parse_args()

    with SessionLocal() as db:
        conteggi = esporta(db, Path(args.out_dir))
    for nome, valore in conteggi.items():
        print(f"{nome:<16} {valore}")
    print(f"scritti in {args.out_dir}")
    sys.exit(0)


if __name__ == "__main__":
    main()