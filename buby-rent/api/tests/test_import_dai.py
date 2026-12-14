from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.import_dai import importa_cartella
from app.models import Prenotazione, Segnalazione, Sede, Tariffa, Veicolo
from app.seed import carica_modelli_demo, carica_tariffe_demo


VEICOLI = """sede,citta,tipo,targa,stato,km
Torino Lingotto,Torino,auto,TEST001,disponibile,1000
Alba,Alba,ebike,EB001,disponibile,10
"""

PRENOTAZIONI = """email_cliente,nome_cliente,targa,inizio,fine,stato
cliente@example.test,Cliente Uno,TEST001,2026-11-10 09:00,2026-11-12 09:00,conclusa
"""

SEGNALAZIONI = """email_mittente,oggetto,testo,ricevuta_il,targa,categoria,urgenza,sintesi,targa_estratta
cliente@example.test,Guasto,Non parte,2026-11-11 10:00,TEST001,,,,
"""


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False)
    with sessions() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def _scrivi_cartella(cartella: Path) -> Path:
    (cartella / "veicoli.csv").write_text(VEICOLI, encoding="utf-8")
    (cartella / "prenotazioni.csv").write_text(PRENOTAZIONI, encoding="utf-8")
    (cartella / "segnalazioni.csv").write_text(SEGNALAZIONI, encoding="utf-8")
    return cartella


def test_tariffe_demo_solo_sui_mock_e_versione_attiva(db, tmp_path):
    from datetime import date, timedelta

    oggi = date.today()
    file = tmp_path / "tariffe.csv"
    file.write_text(
        "codice_tariffa,tipo_veicolo,categoria_tariffaria,valido_dal,valido_al,attiva,tariffa_giorno_eur\n"
        f"UTI,auto,Utilitaria,{oggi-timedelta(days=365)},{oggi-timedelta(days=1)},false,30\n"
        f"UTI,auto,Utilitaria,{oggi},{oggi+timedelta(days=365)},true,35\n"
    )
    db.add(Sede(id=37, codice="TOR", nome="Torino Lingotto", citta="Torino"))
    db.flush()
    mock = Veicolo(sede_id=37, tipo="auto", targa="TO-3701", km=0)
    importato = Veicolo(sede_id=37, tipo="auto", targa="TESTDAI", km=0)
    db.add_all([mock, importato])
    db.commit()
    carica_tariffe_demo(db, file)
    tariffa_id = mock.tariffa_id
    tariffa = db.get(Tariffa, tariffa_id)
    assert tariffa.attiva
    assert tariffa.tariffa_giorno_eur == 35
    assert importato.tariffa_id is None
    carica_tariffe_demo(db, file)
    assert mock.tariffa_id == tariffa_id
    assert len(db.scalars(select(Tariffa)).all()) == 2


def test_modelli_demo_rispettano_sede_tariffa_e_dati_esistenti(db, tmp_path):
    from datetime import date

    file = tmp_path / "flotta.csv"
    file.write_text(
        "tipo_mezzo,id_sede,codice_tariffa,marca,modello\n"
        "auto,ALB,UTI,Marca Altra,Utilitaria Altra\n"
        "auto,TOR,UTI,Marca Torino,Utilitaria Torino\n"
        "auto,TOR,SUV,Marca SUV,Modello SUV\n"
    )
    db.add(Sede(id=37, codice="TOR", nome="Torino Lingotto", citta="Torino"))
    tariffa = Tariffa(codice_tariffa="UTI", tipo_veicolo="auto",
                     categoria_tariffaria="Utilitaria", sede="",
                     tariffa_giorno_eur=35,
                     valido_dal=date(2026, 1, 1), valido_al=date(2027, 12, 31))
    db.add(tariffa)
    db.flush()
    mock = Veicolo(sede_id=37, tipo="auto", targa="TO-3701", km=0, tariffa_id=tariffa.id)
    compilato = Veicolo(sede_id=37, tipo="auto", targa="TO-3702", km=0,
                        tariffa_id=tariffa.id, marca="Marca Esistente", modello="Modello Esistente")
    importato = Veicolo(sede_id=37, tipo="auto", targa="TESTDAI", km=0, tariffa_id=tariffa.id)
    db.add_all([mock, compilato, importato])
    db.commit()
    carica_modelli_demo(db, file)
    assert (mock.marca, mock.modello) == ("Marca Torino", "Utilitaria Torino")
    assert (compilato.marca, compilato.modello) == ("Marca Esistente", "Modello Esistente")
    assert importato.modello is None
    carica_modelli_demo(db, file)
    assert mock.modello == "Utilitaria Torino"
    # Una sede senza modelli locali usa lo stesso tipo e tariffa del catalogo.
    sede = db.get(Sede, 37)
    sede.codice = "BAR"
    mock.marca = mock.modello = None
    db.commit()
    carica_modelli_demo(db, file)
    assert mock.modello == "Utilitaria Altra"


def test_importa_veicoli_e_prenotazioni_e_salta_segnalazioni_senza_classificazione(
    db, tmp_path
):
    esiti = importa_cartella(db, _scrivi_cartella(tmp_path))

    assert [esito.tipo for esito in esiti] == ["veicoli", "prenotazioni", "segnalazioni"]
    assert esiti[0].importate == 2
    assert esiti[1].importate == 1
    assert esiti[2].importate == 0
    assert "saltate" in esiti[2].nota
    assert len(db.scalars(select(Veicolo)).all()) == 2
    assert len(db.scalars(select(Prenotazione)).all()) == 1
    assert db.scalars(select(Segnalazione)).all() == []


def test_importa_cartella_e_rilanciabile(db, tmp_path):
    cartella = _scrivi_cartella(tmp_path)
    importa_cartella(db, cartella)
    esiti = importa_cartella(db, cartella)

    assert esiti[0].importate == 0
    assert esiti[1].importate == 0
    assert len(db.scalars(select(Veicolo)).all()) == 2
    assert len(db.scalars(select(Prenotazione)).all()) == 1


def test_segnalazioni_si_importano_solo_su_richiesta_e_segnalano_la_categoria_vuota(
    db, tmp_path
):
    esiti = importa_cartella(db, _scrivi_cartella(tmp_path), includi_segnalazioni=True)

    assert esiti[2].importate == 1
    assert "guasto" in esiti[2].nota
    segnalazione = db.scalars(select(Segnalazione)).one()
    assert segnalazione.categoria == "guasto"


def test_file_mancante_negli_obbligatori_solleva_errore(db, tmp_path):
    (tmp_path / "veicoli.csv").write_text(VEICOLI, encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="prenotazioni.csv"):
        importa_cartella(db, tmp_path)


def test_importa_tariffe_e_associa_il_codice_al_veicolo(db, tmp_path):
    export_app = tmp_path / "export_app"
    export_app.mkdir()
    _scrivi_cartella(export_app)
    (export_app / "tariffe.csv").write_text(
        "codice_tariffa,tipo_veicolo,categoria_tariffaria,sede,"
        "tariffa_giorno_eur,supplemento_km_illimitati_giorno_eur,valido_dal,valido_al,attiva\n"
        "UTI,auto,Utilitaria,,35.00,10.00,2026-01-01,2027-12-31,true\n"
        "BTR,ebike,E-bike city/trekking,,25.00,,2026-01-01,2027-12-31,true\n",
        encoding="utf-8",
    )
    cartella_flotte = tmp_path / "files"
    cartella_flotte.mkdir()
    (cartella_flotte / "flotta_con_tariffe.csv").write_text(
        "targa,codice_asset,codice_tariffa\nTEST001,,UTI\n,EB001,BTR\n",
        encoding="utf-8",
    )

    esiti = importa_cartella(db, tmp_path)
    veicolo = db.scalar(select(Veicolo).where(Veicolo.targa == "TEST001"))
    ebike = db.scalar(select(Veicolo).where(Veicolo.targa == "EB001"))
    tariffe = db.scalars(select(Tariffa).order_by(Tariffa.codice_tariffa)).all()

    assert [esito.tipo for esito in esiti] == [
        "veicoli",
        "tariffe",
        "prenotazioni",
        "segnalazioni",
    ]
    assert veicolo.tariffa_id is not None
    assert ebike.tariffa_id is not None
    assert tariffe[0].supplemento_km_illimitati_giorno_eur is None
    assert tariffe[1].supplemento_km_illimitati_giorno_eur == 10.0
    importa_cartella(db, tmp_path)
    assert len(db.scalars(select(Tariffa)).all()) == 2


def test_prenotazione_in_corso_imposta_veicolo_noleggiato(db, tmp_path):
    (tmp_path / "veicoli.csv").write_text(VEICOLI, encoding="utf-8")
    (tmp_path / "prenotazioni.csv").write_text(
        "email_cliente,nome_cliente,targa,inizio,fine,stato\n"
        "cliente@example.test,Cliente Uno,TEST001,2026-11-10 09:00,2026-11-12 09:00,in_corso\n",
        encoding="utf-8",
    )
    importa_cartella(db, tmp_path)
    veicolo = db.scalar(select(Veicolo).where(Veicolo.targa == "TEST001"))
    assert veicolo.stato == "noleggiato"


def test_importa_veicoli_preferisce_tariffa_attiva_e_specifica_per_sede(db, tmp_path):
    export_app = tmp_path / "export_app"
    export_app.mkdir()
    _scrivi_cartella(export_app)
    (export_app / "tariffe.csv").write_text(
        "codice_tariffa,tipo_veicolo,categoria_tariffaria,sede,"
        "tariffa_giorno_eur,valido_dal,valido_al,attiva\n"
        "UTI,auto,Utilitaria,,30.00,2025-11-01,2026-11-30,false\n"
        "UTI,auto,Utilitaria,,35.00,2026-12-01,2027-12-31,true\n"
        "BTR,ebike,E-bike,,25.00,2025-11-01,2026-11-30,false\n"
        "BTR,ebike,E-bike,,40.00,2026-12-01,2027-12-31,true\n"
        "BTR,ebike,E-bike,Alba,45.00,2026-12-01,2027-12-31,true\n",
        encoding="utf-8",
    )
    cartella_flotte = tmp_path / "files"
    cartella_flotte.mkdir()
    (cartella_flotte / "flotta_con_tariffe.csv").write_text(
        "targa,codice_asset,codice_tariffa\nTEST001,,UTI\n,EB001,BTR\n",
        encoding="utf-8",
    )

    importa_cartella(db, tmp_path)
    auto = db.scalar(select(Veicolo).where(Veicolo.targa == "TEST001"))
    ebike = db.scalar(select(Veicolo).where(Veicolo.targa == "EB001"))
    tariffa_auto = db.get(Tariffa, auto.tariffa_id)
    tariffa_ebike = db.get(Tariffa, ebike.tariffa_id)

    assert tariffa_auto.attiva is True
    assert float(tariffa_auto.tariffa_giorno_eur) == 35.0
    assert tariffa_ebike.attiva is True
    assert tariffa_ebike.sede == "Alba"
    assert float(tariffa_ebike.tariffa_giorno_eur) == 45.0
