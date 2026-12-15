"""Sprint 4 (roadmap scalabilità): ricerca testuale sulle segnalazioni.

I test girano su SQLite: verificano il fallback ``ILIKE`` del filtro ``?q=``.
Il percorso full-text PostgreSQL (tsvector 'italian' + GIN) è verificato a
mano su PostgreSQL reale (vedi DOCUMENTAZIONE.md); qui conta la semantica:
solo le segnalazioni del veicolo richiesto e solo con testo corrispondente.
"""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image  # noqa: F401

from tests.conftest import login


@pytest.fixture
def veicolo_segnalato(client: TestClient):
    token = login(client, "operatore@example.test", "operator-test-password")
    headers = {"Authorization": f"Bearer {token}"}

    for testo in (
        "Graffio profundo sulla portiera anteriore sinistra",
        "Pneumatici anteriori molto consumati, da sostituire",
        "Lucidaio posteriore spento",
    ):
        risposta = client.post(
            "/veicoli/1/segnalazioni",
            headers=headers,
            json={"categoria": "danno", "testo": testo},
        )
        assert risposta.status_code == 201, risposta.text
    return headers


def test_ricerca_per_testo_filtra_le_segnalazioni(client: TestClient, veicolo_segnalato):
    headers = veicolo_segnalato

    graffi = client.get("/veicoli/1/segnalazioni?q=graffio", headers=headers)
    assert graffi.status_code == 200
    assert len(graffi.json()) == 1
    assert "Graffio" in graffi.json()[0]["testo"]

    pneumatici = client.get("/veicoli/1/segnalazioni?q=pneumatic", headers=headers)
    assert len(pneumatici.json()) == 1

    nessuna = client.get("/veicoli/1/segnalazioni?q=inesistente", headers=headers)
    assert nessuna.status_code == 200
    assert nessuna.json() == []

    tutte = client.get("/veicoli/1/segnalazioni", headers=headers)
    assert len(tutte.json()) == 3


def test_ricerca_rispetta_la_sede_dell_operatore(client: TestClient, veicolo_segnalato):
    # Il veicolo 2 è di sede 1 ma l'operatore di sede 2 non deve vederlo;
    # qui verifichiamo che q non buchi lo scoping per sede/veicolo.
    token = login(client, "operatore@example.test", "operator-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    fuori_sede = client.get(
        "/veicoli/3/segnalazioni?q=pneumatic", headers=headers
    )
    assert fuori_sede.status_code == 403


def test_ricerca_con_caratteri_speciali_non_rompe(client: TestClient, veicolo_segnalato):
    headers = veicolo_segnalato
    risposta = client.get("/veicoli/1/segnalazioni?q=100%25", headers=headers)
    assert risposta.status_code == 200
    assert risposta.json() == []