"""Export pseudonimizzato verso DAI (backlog §9.3).

Verifica che i CSV prodotti non contengano email, telefoni, codici fiscali
o IBAN né le anagrafiche, e che i testi liberi restino leggibili dal team
analisi (sono testo in chiaro, non cifrato).
"""

import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.export_dai import esporta, sana_testo
from app.models import Cliente, Prenotazione, Segnalazione, Sede, Veicolo

TESTO_CON_DATI = (
    "Scrivimi a mario.rossi@example.com o al 333 123 4567 (miao@posta.it). "
    "CF RSSMRA80A01H501U, IBAN IT60X0503400000000000123456. Graffio alla portiera."
)


def _db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine)


def test_sana_testo_rimuove_identificatori():
    pulito = sana_testo(TESTO_CON_DATI)
    assert "@" not in pulito
    assert "333" not in pulito.replace("[rimosso]", "")
    assert "RSSMRA80A01H501U" not in pulito
    assert "IT60X0503400000000000123456" not in pulito
    # il testo libero resta leggibile dal team analisi
    assert "Graffio alla portiera" in pulito
    assert pulito.count("[rimosso]") >= 5


def test_export_non_contiene_anagrafiche_ni_testi(tmp_path: Path):
    engine, sessione = _db()
    with sessione() as db:
        db.add(Sede(id=1, codice="TOR", nome="Torino Lingotto", citta="Torino"))
        db.add(Cliente(id=1, tipo="privato", nome="Mario Rossi", email="mario.rossi@example.com"))
        db.add(Veicolo(id=1, sede_id=1, tipo="auto", targa="TO001AA", stato="disponibile"))
        db.flush()
        db.add(
            Prenotazione(
                id=10, veicolo_id=1, cliente_id=1,
                sede_ritiro_id=1, sede_riconsegna_id=1,
                inizio=datetime(2027, 1, 10), fine=datetime(2027, 1, 15),
                stato="conclusa",
            )
        )
        db.add(
            Segnalazione(id=20, veicolo_id=1, cliente_id=1, categoria="danno", testo=TESTO_CON_DATI)
        )
        db.commit()

        conteggi = esporta(db, tmp_path)
        assert conteggi == {"prenotazioni": 1, "segnalazioni": 1}

        prenotazioni = list(csv.reader((tmp_path / "prenotazioni_pseudonimizzate.csv").open()))
        segnalazioni = list(csv.reader((tmp_path / "segnalazioni_pseudonimizzate.csv").open()))

    corpus = "".join(",".join(riga) for riga in prenotazioni + segnalazioni)
    assert "mario" not in corpus.lower()
    assert "example.com" not in corpus
    assert "333" not in corpus
    assert "RSSMRA80A01H501U" not in corpus
    # il cliente resta tracciabile solo via id, la targa è dato operativo
    assert "1" in prenotazioni[1]
    assert "TO001AA" in corpus
    assert "Graffio alla portiera" in corpus
    engine.dispose()