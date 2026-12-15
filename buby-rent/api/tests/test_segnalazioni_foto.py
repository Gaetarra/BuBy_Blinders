"""Link segnalazione ↔ foto (upload nel wizard) e storico area cliente.

Copre: allegato foto_ids in creazione, ownership (un cliente non allega foto
di altri), endpoint GET /clienti/segnalazioni riservato al ruolo cliente e
visibilità delle foto lato operatore.
"""

import io

from fastapi.testclient import TestClient
from PIL import Image

from tests.conftest import login


def _jpeg() -> bytes:
    img = Image.new("RGB", (32, 32), color=(120, 40, 40))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG")
    return buffer.getvalue()


def _carica_foto(client: TestClient, token: str, nome: str = "danno.jpg") -> int:
    risposta = client.post(
        "/foto",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": (nome, io.BytesIO(_jpeg()), "image/jpeg")},
    )
    assert risposta.status_code == 201, risposta.text
    return risposta.json()["id"]


def test_cliente_allega_le_sue_foto_alla_segnalazione(client: TestClient):
    token = login(client, "cliente@example.test", "customer-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    ids = [_carica_foto(client, token, f"danno{i}.jpg") for i in range(2)]

    creata = client.post(
        "/veicoli/1/segnalazioni",
        headers=headers,
        json={"categoria": "danno", "testo": "Graffio portiera anteriore", "foto_ids": ids},
    )
    assert creata.status_code == 201, creata.text
    dati = creata.json()
    assert sorted(dati["foto_ids"]) == sorted(ids)

    # Lo storico cliente espone le segnalazioni con le foto allegate
    storico = client.get("/clienti/segnalazioni", headers=headers)
    assert storico.status_code == 200
    voci = storico.json()
    assert any(v["id"] == dati["id"] and sorted(v["foto_ids"]) == sorted(ids) for v in voci)

    # L'operatore della sede vede la segnalazione con le foto
    token_op = login(client, "operatore@example.test", "operator-test-password")
    elenco = client.get(
        "/veicoli/1/segnalazioni", headers={"Authorization": f"Bearer {token_op}"}
    )
    assert elenco.status_code == 200
    assert any(v["id"] == dati["id"] for v in elenco.json())


def test_un_cliente_non_allega_foto_di_altro(client: TestClient):
    token_uno = login(client, "cliente@example.test", "customer-test-password")
    foto_id = _carica_foto(client, token_uno)

    registrazione = client.post(
        "/auth/register",
        json={
            "nome": "Secondo Cliente",
            "email": "secondo-foto@example.test",
            "password": "password123",
            "tipo": "privato",
            "accetta_privacy": True,
        },
    )
    assert registrazione.status_code == 201
    token_due = login(client, "secondo-foto@example.test", "password123")

    negata = client.post(
        "/veicoli/1/segnalazioni",
        headers={"Authorization": f"Bearer {token_due}"},
        json={"categoria": "danno", "testo": "Prova", "foto_ids": [foto_id]},
    )
    assert negata.status_code == 403


def test_storico_clienti_riservato_al_ruolo_cliente(client: TestClient):
    token_op = login(client, "operatore@example.test", "operator-test-password")
    risponsa = client.get(
        "/clienti/segnalazioni", headers={"Authorization": f"Bearer {token_op}"}
    )
    assert risponsa.status_code == 403
    senza_token = client.get("/clienti/segnalazioni")
    assert senza_token.status_code == 401


def test_foto_inferiore_a_massimo(client: TestClient):
    token = login(client, "cliente@example.test", "customer-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    ids = [_carica_foto(client, token, f"f{i}.jpg") for i in range(6)]
    troppa = client.post(
        "/veicoli/1/segnalazioni",
        headers=headers,
        json={"categoria": "danno", "testo": "Prova", "foto_ids": ids},
    )
    assert troppa.status_code == 422  # max_length=5 sullo schema