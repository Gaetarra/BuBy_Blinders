"""Disponibilità con manutenzioni e trasferimenti pianificati (backlog §9.2).

Un veicolo con intervento ``programmata``/``in_corso`` o trasferimento
``programmato``/``in_corso`` nel periodo non è prenotabile, anche se il suo
stato anagrafico è ``disponibile``. Livello service (tutti gli stati, finestre
a scadenza aperta) e livello API (GET /veicoli/disponibili, POST /prenotazioni).
"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.availability import veicoli_disponibili
from app.database import Base
from app.models import Manutenzione, Sede, Trasferimento, Veicolo
from tests.conftest import login

INIZIO = datetime(2027, 2, 10, 9, 0)
FINE = datetime(2027, 2, 20, 18, 0)


def _db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine)


def _flotta(db) -> None:
    db.add(Sede(id=1, codice="TOR", nome="Torino Lingotto", citta="Torino"))
    db.add(Sede(id=2, codice="STR", nome="Stresa", citta="Stresa"))
    db.flush()
    db.add(Veicolo(id=1, sede_id=1, tipo="auto", targa="T1", stato="disponibile"))
    db.add(Veicolo(id=2, sede_id=1, tipo="auto", targa="T2", stato="disponibile"))
    db.flush()


def test_manutenzione_pianificata_blocca_solo_il_periodo_e_solo_quel_veicolo():
    engine, sessione = _db()
    with sessione() as db:
        _flotta(db)
        db.add(
            Manutenzione(
                veicolo_id=1,
                descrizione="Tagliando",
                stato="programmata",
                inizio=INIZIO + timedelta(days=2),
                fine=INIZIO + timedelta(days=5),
            )
        )
        db.commit()

        ids = [v.id for v in veicoli_disponibili(db, 1, INIZIO, FINE)]
        assert ids == [2]

        # fuori dal periodo pianificato: disponibile di nuovo
        ids = [v.id for v in veicoli_disponibili(db, 1, datetime(2027, 3, 1), datetime(2027, 3, 5))]
        assert ids == [1, 2]

        # completata/annullata non bloccano
        for stato in ("completata", "annullata"):
            db.query(Manutenzione).update({"stato": stato})
            db.commit()
            ids = [v.id for v in veicoli_disponibili(db, 1, INIZIO, FINE)]
            assert ids == [1, 2]
    engine.dispose()


def test_manutenzione_a_scadenza_aperta_blocca_da_ora_in_poi():
    engine, sessione = _db()
    with sessione() as db:
        _flotta(db)
        db.add(
            Manutenzione(
                veicolo_id=1,
                descrizione="Riparazione in attesa di pezzi",
                stato="in_corso",
                inizio=datetime(2026, 12, 1),
                fine=None,
            )
        )
        db.commit()
        ids = [v.id for v in veicoli_disponibili(db, 1, datetime(2027, 1, 5), datetime(2027, 1, 9))]
        assert ids == [2]
    engine.dispose()


def test_trasferimento_pianificato_blocca_il_periodo():
    engine, sessione = _db()
    with sessione() as db:
        _flotta(db)
        db.add(
            Trasferimento(
                veicolo_id=1,
                sede_origine_id=1,
                sede_destinazione_id=2,
                stato="programmato",
                inizio=INIZIO + timedelta(days=1),
                fine=INIZIO + timedelta(days=3),
            )
        )
        db.commit()
        ids = [v.id for v in veicoli_disponibili(db, 1, INIZIO, FINE)]
        assert ids == [2]

        db.query(Trasferimento).update({"stato": "completato"})
        db.commit()
        assert [v.id for v in veicoli_disponibili(db, 1, INIZIO, FINE)] == [1, 2]
    engine.dispose()


def test_api_disponibili_esclude_e_creazione_rifiuta_con_409(client: TestClient):
    token = login(client, "operatore@example.test", "operator-test-password")
    headers = {"Authorization": f"Bearer {token}"}

    creata = client.post(
        "/veicoli/1/manutenzioni",
        headers=headers,
        json={
            "descrizione": "Tagliando programmatico",
            "stato": "programmata",
            "inizio": "2027-02-12T09:00:00",
            "fine": "2027-02-15T18:00:00",
        },
    )
    assert creata.status_code == 201, creata.text

    # La creazione via API porta il veicolo in in_manutenzione (blocco per
    # stato); riportarlo disponibile simula il caso reale del backlog:
    # finestra pianificata futura su veicolo anagraficamente disponibile
    # (import DAI o rientro in servizio con intervento futuro ancora aperto).
    riavvio = client.patch(
        "/veicoli/1/stato", headers=headers, json={"stato": "disponibile"}
    )
    assert riavvio.status_code == 200, riavvio.text

    disponili = client.get(
        "/veicoli/disponibili",
        params={"sede_id": 1, "da": "2027-02-10T09:00:00", "a": "2027-02-20T18:00:00"},
    )
    assert disponili.status_code == 200
    targe = [v["targa"] for v in disponili.json()]
    assert "TEST001" not in targe
    assert "TEST002" in targe

    conflittuale = client.post(
        "/prenotazioni",
        headers=headers,
        json={
            "veicolo_id": 1,
            "cliente_id": 1,
            "inizio": "2027-02-13T09:00:00",
            "fine": "2027-02-18T18:00:00",
        },
    )
    assert conflittuale.status_code == 409
    assert "manutenzione" in conflittuale.json()["detail"].lower()

    # periodo fuori dalla finestra pianificata: la prenotazione passa
    ok = client.post(
        "/prenotazioni",
        headers=headers,
        json={
            "veicolo_id": 1,
            "cliente_id": 1,
            "inizio": "2027-03-01T09:00:00",
            "fine": "2027-03-05T18:00:00",
        },
    )
    assert ok.status_code == 201, ok.text