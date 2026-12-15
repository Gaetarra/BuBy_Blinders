"""Foto nelle ispezioni di check-in/check-out (backlog §9.5).

Prima del fix il contratto accettava ``foto_url`` ma il servizio la scartava:
ora le ispezioni conservano ``foto_id`` con validazione di proprietà/sede.
"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login

FOTO = (b"\xff\xd8\xff\xe0fake-jpeg", "image/jpeg")


def _periodo() -> tuple[str, str]:
    inizio = (datetime.now() + timedelta(days=1)).replace(microsecond=0)
    return inizio.isoformat(), (inizio + timedelta(days=3)).isoformat()


def _foto(client: TestClient, token: str) -> int:
    risposta = client.post(
        "/foto",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("ispezione.jpg", __import__("io").BytesIO(FOTO[0]), FOTO[1])},
    )
    assert risposta.status_code == 201, risposta.text
    return risposta.json()["id"]


def _prenotazione(client: TestClient, token: str) -> int:
    inizio, fine = _periodo()
    risposta = client.post(
        "/prenotazioni",
        headers={"Authorization": f"Bearer {token}"},
        json={"veicolo_id": 1, "cliente_id": 1, "inizio": inizio, "fine": fine},
    )
    assert risposta.status_code == 201, risposta.text
    return risposta.json()["id"]


def test_checkin_e_checkout_persistono_foto_id(client: TestClient):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    prenotazione = _prenotazione(client, token)
    foto_ritiro = _foto(client, token)
    foto_riconsegna = _foto(client, token)

    checkin = client.post(
        f"/prenotazioni/{prenotazione}/checkin",
        headers=headers,
        json={"km": 101, "carburante": 80, "foto_id": foto_ritiro},
    )
    assert checkin.status_code == 200, checkin.text
    assert checkin.json()["stato"] == "in_corso"

    checkout = client.post(
        f"/prenotazioni/{prenotazione}/checkout",
        headers=headers,
        json={"km": 140, "carburante": 60, "foto_id": foto_riconsegna},
    )
    assert checkout.status_code == 200, checkout.text
    assert checkout.json()["stato"] == "conclusa"

    ispezioni = client.get(f"/prenotazioni/{prenotazione}/ispezioni", headers=headers)
    assert ispezioni.status_code == 200
    fasi = {i["fase"]: i for i in ispezioni.json()}
    assert fasi["ritiro"]["foto_id"] == foto_ritiro
    assert fasi["riconsegna"]["foto_id"] == foto_riconsegna


def test_ispezione_senza_foto_rimane_valida(client: TestClient):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    prenotazione = _prenotazione(client, token)
    checkin = client.post(
        f"/prenotazioni/{prenotazione}/checkin", headers=headers, json={"km": 101}
    )
    assert checkin.status_code == 200
    ispezioni = client.get(f"/prenotazioni/{prenotazione}/ispezioni", headers=headers)
    assert ispezioni.json()[0]["foto_id"] is None


def test_operatore_non_allega_foto_di_un_cliente(client: TestClient):
    token_admin = login(client, "admin@example.test", "admin-test-password")
    prenotazione = _prenotazione(client, token_admin)
    token_cliente = login(client, "cliente@example.test", "customer-test-password")
    foto_cliente = _foto(client, token_cliente)

    token_operatore = login(client, "operatore@example.test", "operator-test-password")
    negata = client.post(
        f"/prenotazioni/{prenotazione}/checkin",
        headers={"Authorization": f"Bearer {token_operatore}"},
        json={"km": 101, "foto_id": foto_cliente},
    )
    assert negata.status_code == 403

    # la foto dell'operatore (sede 1, come il veicolo) è invece ammessa
    foto_operatore = _foto(client, token_operatore)
    ok = client.post(
        f"/prenotazioni/{prenotazione}/checkin",
        headers={"Authorization": f"Bearer {token_operatore}"},
        json={"km": 101, "foto_id": foto_operatore},
    )
    assert ok.status_code == 200, ok.text


def test_foto_inesistente_rifiutata_con_422(client: TestClient):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    prenotazione = _prenotazione(client, token)
    risposta = client.post(
        f"/prenotazioni/{prenotazione}/checkin",
        headers=headers,
        json={"km": 101, "foto_id": 9999},
    )
    assert risposta.status_code == 422