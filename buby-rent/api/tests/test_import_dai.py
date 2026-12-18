from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.import_dai import importa_cartella
from app.models import (
    ClassificazioneSegnalazione,
    Manutenzione,
    Prenotazione,
    PrevisionePrezzo,
    Segnalazione,
    Tariffa,
    Veicolo,
)
from app.schemas import ClassificazioneSegnalazioneOut, PrevisionePrezzoOut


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


def test_importa_veicoli_arricchisce_metadati_da_flotta_e_aggiorna_esistenti(db, tmp_path):
    export_app = tmp_path / "export_app"
    export_app.mkdir()
    _scrivi_cartella(export_app)

    # Primo import senza flotta_con_tariffe: i metadati restano vuoti
    importa_cartella(db, tmp_path)
    auto = db.scalar(select(Veicolo).where(Veicolo.targa == "TEST001"))
    assert auto.marca is None

    # Secondo import con flotta_con_tariffe: completa i metadati senza duplicare
    cartella_flotte = tmp_path / "files"
    cartella_flotte.mkdir()
    (cartella_flotte / "flotta_con_tariffe.csv").write_text(
        "id_veicolo,tipo_mezzo,tipologia,marca,modello,alimentazione,targa,codice_asset,"
        "anno_immatricolazione,km_iniziali,posti,id_sede,codice_tariffa,stato\n"
        "TOR-01,auto,Utilitaria,Fiat,Panda 1.0 Hybrid,Ibrido,TEST001,,2025,800,5,TOR,UTI,disponibile\n"
        "EB-ALB-001,e-bike,E-bike MTB,Thok,E-K2,Elettrico (pedalata assistita),,EB001,2025,10,1,ALB,BMT,disponibile\n",
        encoding="utf-8",
    )
    esiti = importa_cartella(db, tmp_path)
    assert esiti[0].importate == 0

    db.refresh(auto)
    ebike = db.scalar(select(Veicolo).where(Veicolo.targa == "EB001"))
    assert auto.codice_veicolo == "TOR-01"
    assert auto.marca == "Fiat"
    assert auto.modello == "Panda 1.0 Hybrid"
    assert auto.tipologia == "Utilitaria"
    assert auto.alimentazione == "Ibrido"
    assert auto.posti == 5
    assert auto.anno_immatricolazione == 2025
    assert auto.km_iniziali == 800
    assert ebike.codice_asset == "EB001"
    assert ebike.marca == "Thok"
    assert ebike.modello == "E-K2"
    assert ebike.posti == 1


def test_importa_tariffe_assegna_foto_tipologia_default_e_rispetta_valore_esplicito(
    db, tmp_path
):
    export_app = tmp_path / "export_app"
    export_app.mkdir()
    _scrivi_cartella(export_app)
    (export_app / "tariffe.csv").write_text(
        "codice_tariffa,tipo_veicolo,categoria_tariffaria,sede,"
        "tariffa_giorno_eur,valido_dal,valido_al,attiva,foto_tipologia_url\n"
        "UTI,auto,Utilitaria,,35.00,2026-01-01,2027-12-31,true,\n"
        "BTR,ebike,E-bike city/trekking,,40.00,2026-01-01,2027-12-31,true,\n"
        "SUV,auto,SUV 4x4,,95.00,2026-01-01,2027-12-31,true,/custom/suv.webp\n",
        encoding="utf-8",
    )

    importa_cartella(db, tmp_path)
    per_codice = {
        t.codice_tariffa: t.foto_tipologia_url
        for t in db.scalars(select(Tariffa)).all()
    }
    assert per_codice["UTI"] == "/foto-tipologie/utilitaria.webp"
    assert per_codice["BTR"] == "/foto-tipologie/e-bike-city-trekking.webp"
    assert per_codice["SUV"] == "/custom/suv.webp"


def test_segnalazioni_classificate_si_importano_automaticamente_con_metadati(db, tmp_path):
    (tmp_path / "veicoli.csv").write_text(VEICOLI, encoding="utf-8")
    (tmp_path / "prenotazioni.csv").write_text(
        "codice_esterno,email_cliente,nome_cliente,targa,inizio,fine,stato\n"
        "NOL-TOR-00001,cliente@example.test,Cliente Uno,TEST001,2026-11-10 09:00,2026-11-12 09:00,conclusa\n",
        encoding="utf-8",
    )
    (tmp_path / "segnalazioni.csv").write_text(
        "codice_esterno,codice_prenotazione,canale,email_mittente,oggetto,testo,ricevuta_il,targa,categoria,urgenza,sintesi,targa_estratta\n"
        "COM-TOR-00001,NOL-TOR-00001,email,cliente@example.test,Graffio paraurti,Trovato graffio su TEST001,2026-11-11 10:00,TEST001,danno,alta,Graffio su paraurti anteriore.,TEST001\n",
        encoding="utf-8",
    )

    esiti = importa_cartella(db, tmp_path)
    esito_seg = next(e for e in esiti if e.tipo == "segnalazioni")
    assert esito_seg.importate == 1
    assert esito_seg.nota == ""

    seg = db.scalars(select(Segnalazione)).one()
    pren = db.scalars(select(Prenotazione)).one()
    assert seg.codice_esterno == "COM-TOR-00001"
    assert seg.canale == "email"
    assert seg.oggetto == "Graffio paraurti"
    assert seg.categoria == "danno"
    assert seg.prenotazione_id == pren.id

    # Idempotenza
    esiti_2 = importa_cartella(db, tmp_path)
    assert next(e for e in esiti_2 if e.tipo == "segnalazioni").importate == 0
    assert len(db.scalars(select(Segnalazione)).all()) == 1


def test_importa_manutenzioni_storiche_e_in_corso_idempotente(db, tmp_path):
    (tmp_path / "veicoli.csv").write_text(VEICOLI, encoding="utf-8")
    (tmp_path / "prenotazioni.csv").write_text(
        "codice_esterno,email_cliente,nome_cliente,targa,inizio,fine,stato\n"
        "NOL-TOR-00001,cliente@example.test,Cliente Uno,TEST001,2026-11-10 09:00,2026-11-12 09:00,conclusa\n",
        encoding="utf-8",
    )
    (tmp_path / "manutenzioni.csv").write_text(
        "codice_esterno,targa,codice_veicolo,codice_prenotazione_origine,tipo_intervento,officina,descrizione,stato,inizio,fine,km_veicolo,costo_eur,addebitato_cliente\n"
        "INT-TOR-0001,TEST001,TOR-01,NOL-TOR-00001,carrozzeria,Carrozzeria Alfa,Riparazione sportello,completata,2026-11-12,2026-11-15,1200,450.50,true\n"
        "INT-ALB-0002,EB001,ALB-01,,bici,Cicli Alba,Sostituzione batteria,in_corso,2026-11-14,,15,120.00,false\n",
        encoding="utf-8",
    )

    esiti = importa_cartella(db, tmp_path)
    esito_man = next(e for e in esiti if e.tipo == "manutenzioni")
    assert esito_man.importate == 2
    assert esito_man.saltate == 0

    manutenzioni = {m.codice_esterno: m for m in db.scalars(select(Manutenzione)).all()}
    pren = db.scalars(select(Prenotazione)).one()
    assert manutenzioni["INT-TOR-0001"].stato == "completata"
    assert manutenzioni["INT-TOR-0001"].prenotazione_origine_id == pren.id
    assert float(manutenzioni["INT-TOR-0001"].costo_eur) == 450.5
    assert manutenzioni["INT-TOR-0001"].addebitato_cliente is True
    assert manutenzioni["INT-ALB-0002"].stato == "in_corso"
    assert manutenzioni["INT-ALB-0002"].fine is None

    # Veicolo con manutenzione in corso passa a in_manutenzione; quello completato resta disponibile
    assert db.scalar(select(Veicolo).where(Veicolo.targa == "TEST001")).stato == "disponibile"
    assert db.scalar(select(Veicolo).where(Veicolo.targa == "EB001")).stato == "in_manutenzione"

    # Idempotenza
    esiti_2 = importa_cartella(db, tmp_path)
    assert next(e for e in esiti_2 if e.tipo == "manutenzioni").importate == 0
    assert len(db.scalars(select(Manutenzione)).all()) == 2


def test_importa_analytics_classificazioni_e_previsioni_prezzo_idempotente(db, tmp_path):
    (tmp_path / "veicoli.csv").write_text(VEICOLI, encoding="utf-8")
    (tmp_path / "prenotazioni.csv").write_text(PRENOTAZIONI, encoding="utf-8")
    (tmp_path / "segnalazioni.csv").write_text(
        "codice_esterno,canale,email_mittente,oggetto,testo,ricevuta_il,targa,categoria,urgenza,sintesi,targa_estratta\n"
        "COM-TOR-00001,email,cliente@example.test,Guasto,Motore rumoroso su TEST001,2026-11-11 10:00,TEST001,guasto,alta,Motore rumoroso.,TEST001\n",
        encoding="utf-8",
    )
    (tmp_path / "classificazioni_segnalazioni.csv").write_text(
        "codice_esterno,categoria,categoria_dettagliata,urgenza,confidence,modello,sintesi,targa_estratta\n"
        "COM-TOR-00001,guasto,guasto_meccanico,alta,0.9412,tfidf_logreg_v1,Motore rumoroso.,TEST001\n",
        encoding="utf-8",
    )
    (tmp_path / "previsioni_prezzo.csv").write_text(
        "sede,id_sede,veicolo_tipo,data_inizio,data_fine,prezzo_giornaliero,prezzo_settimanale,confidence,modello,noleggi_previsti,fattore_domanda\n"
        "Torino Lingotto,TOR,auto,2026-11-09T00:00:00,2026-11-15T23:59:59,49.50,295.00,0.88,ridge_pricing_v1,34.2,1.02\n",
        encoding="utf-8",
    )

    esiti = importa_cartella(db, tmp_path, includi_analytics=True)
    by_tipo = {e.tipo: e for e in esiti}
    assert by_tipo["classificazioni_segnalazioni"].importate == 1
    assert by_tipo["classificazioni_segnalazioni"].saltate == 0
    assert by_tipo["previsioni_prezzo"].importate == 1
    assert by_tipo["previsioni_prezzo"].saltate == 0

    cl = db.scalars(select(ClassificazioneSegnalazione)).one()
    cl_out = ClassificazioneSegnalazioneOut.model_validate(cl)
    assert cl_out.categoria_prevista == "guasto"
    assert cl_out.urgenza_prevista == "alta"
    assert cl_out.modello_utilizzato == "tfidf_logreg_v1"
    assert cl_out.features_estratte["categoria_dettagliata"] == "guasto_meccanico"

    pp = db.scalars(select(PrevisionePrezzo)).one()
    pp_out = PrevisionePrezzoOut.model_validate(pp)
    assert pp_out.prezzo_giornaliero_previsto == 49.5
    assert pp_out.modello_utilizzato == "ridge_pricing_v1"
    assert pp_out.features_input["noleggi_previsti"] == "34.2"

    # Rilancio idempotente (nessun duplicato)
    importa_cartella(db, tmp_path, includi_analytics=True)
    assert len(db.scalars(select(ClassificazioneSegnalazione)).all()) == 1
    assert len(db.scalars(select(PrevisionePrezzo)).all()) == 1
