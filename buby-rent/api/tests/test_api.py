from datetime import datetime, timedelta
import os
from pathlib import Path

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.config import parse_cors_origins
from app.main import app


def test_cors_origins_are_configurable_and_explicit():
    assert parse_cors_origins(None) == ["http://localhost:3000"]
    assert parse_cors_origins(" https://app.lovable.dev/, http://localhost:3000 ") == [
        "https://app.lovable.dev",
        "http://localhost:3000",
    ]

    try:
        parse_cors_origins("*")
    except ValueError as error:
        assert "origini esplicite" in str(error)
    else:
        raise AssertionError("Wildcard CORS must be rejected")


def login(client: TestClient, email: str, password: str) -> str:
    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def _periodo():
    inizio = datetime.now().replace(microsecond=0) + timedelta(days=3)
    return inizio.isoformat(), (inizio + timedelta(days=1)).isoformat()


def test_health_and_request_logging(client: TestClient, caplog):
    response = client.get("/health?private_query=do-not-log")

    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    assert request_id
    assert "method=GET path=/health status_code=200" in caplog.text
    assert f"request_id={request_id}" in caplog.text
    assert "duration_ms=" in caplog.text
    assert "private_query" not in caplog.text


def test_error_logging_no_sensitive_data(client: TestClient):
    # Trigger a 500 error by calling an endpoint that will raise an exception
    # We'll test that 404 doesn't log as error
    client.get("/nonexistent")
    log_file = Path(os.environ["API_LOG_FILE"])
    log_content = log_file.read_text()
    # 404 should log as WARNING with error_type=-
    assert "error_type=-" in log_content
    assert "status_code=404" in log_content
    assert "sensitive exception message" not in log_content


def test_customer_booking_is_self_and_operator_must_select_customer(
    client: TestClient,
):
    inizio, fine = _periodo()
    customer_token = login(
        client, "cliente@example.test", "customer-test-password"
    )
    customer_booking = client.post(
        "/prenotazioni",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"veicolo_id": 1, "inizio": inizio, "fine": fine, "cliente_id": 2},
    )
    assert customer_booking.status_code == 201
    assert customer_booking.json()["cliente_id"] == 1

    operator_token = login(
        client, "operatore@example.test", "operator-test-password"
    )
    no_customer = client.post(
        "/prenotazioni",
        headers={"Authorization": f"Bearer {operator_token}"},
        json={"veicolo_id": 2, "inizio": inizio, "fine": fine},
    )
    assert no_customer.status_code == 422
    assert no_customer.json()["detail"] == "cliente_id obbligatorio per operatori e admin"

    client_ids = client.get(
        "/dashboard/clienti", headers={"Authorization": f"Bearer {operator_token}"}
    )
    assert client_ids.status_code == 200
    assert client_ids.json() == [{"id": 1}, {"id": 2}]

    operator_booking = client.post(
        "/prenotazioni",
        headers={"Authorization": f"Bearer {operator_token}"},
        json={
            "veicolo_id": 2,
            "cliente_id": 2,
            "inizio": inizio,
            "fine": fine,
        },
    )
    assert operator_booking.status_code == 201
    assert operator_booking.json()["cliente_id"] == 2


def test_booking_overlap_returns_conflict(client: TestClient):
    token = login(client, "admin@example.test", "admin-test-password")
    inizio, fine = _periodo()
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "veicolo_id": 1,
        "cliente_id": 1,
        "inizio": inizio,
        "fine": fine,
    }

    assert client.post("/prenotazioni", headers=headers, json=payload).status_code == 201
    conflict = client.post("/prenotazioni", headers=headers, json=payload)
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == "Veicolo gia prenotato nel periodo richiesto"


def test_available_vehicles_include_km_unlimited_supplement(client: TestClient):
    inizio, fine = _periodo()
    response = client.get(
        "/veicoli/disponibili",
        params={"sede_id": 1, "da": inizio, "a": fine},
    )

    assert response.status_code == 200
    veicolo = next(item for item in response.json() if item["id"] == 1)
    assert veicolo["supplemento_km_illimitati_giorno_eur"] == 10.0


def test_customer_booking_persists_tariffed_km_option(client: TestClient):
    token = login(client, "cliente@example.test", "customer-test-password")
    inizio, fine = _periodo()
    response = client.post(
        "/prenotazioni",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "veicolo_id": 1,
            "inizio": inizio,
            "fine": fine,
            "km_illimitati": True,
        },
    )

    assert response.status_code == 201
    assert response.json()["km_illimitati"] is True
    assert response.json()["assistenza_stradale"] is False


def test_booking_rejects_options_without_configured_tariff(client: TestClient):
    token = login(client, "cliente@example.test", "customer-test-password")
    inizio, fine = _periodo()
    headers = {"Authorization": f"Bearer {token}"}

    assistenza = client.post(
        "/prenotazioni",
        headers=headers,
        json={
            "veicolo_id": 1,
            "inizio": inizio,
            "fine": fine,
            "assistenza_stradale": True,
        },
    )
    km_senza_tariffa = client.post(
        "/prenotazioni",
        headers=headers,
        json={
            "veicolo_id": 2,
            "inizio": inizio,
            "fine": fine,
            "km_illimitati": True,
        },
    )

    assert assistenza.status_code == 422
    assert assistenza.json()["detail"] == "Assistenza stradale non disponibile per il periodo"
    assert km_senza_tariffa.status_code == 422
    assert km_senza_tariffa.json()["detail"] == (
        "Supplemento km illimitati non disponibile per il periodo"
    )


def test_customer_can_cancel_own_booking_and_responses_include_vehicle(client: TestClient):
    token = login(client, "cliente@example.test", "customer-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    inizio, fine = _periodo()
    created = client.post(
        "/prenotazioni",
        headers=headers,
        json={"veicolo_id": 1, "inizio": inizio, "fine": fine},
    )

    assert created.status_code == 201
    assert created.json()["veicolo"]["targa"] == "TEST001"
    prenotazione_id = created.json()["id"]

    cancelled = client.post(
        f"/prenotazioni/{prenotazione_id}/annulla",
        headers=headers,
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["stato"] == "annullata"
    assert cancelled.json()["veicolo"]["tipo"] == "auto"

    elenco = client.get("/prenotazioni", headers=headers)
    assert elenco.status_code == 200
    assert elenco.json()[0]["veicolo"]["sede_id"] == 1
    assert elenco.json()[0]["stato"] == "annullata"

    duplicate = client.post(
        f"/prenotazioni/{prenotazione_id}/annulla",
        headers=headers,
    )
    assert duplicate.status_code == 409


def test_customer_cannot_cancel_another_customers_booking(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    inizio, fine = _periodo()
    created = client.post(
        "/prenotazioni",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "veicolo_id": 2,
            "cliente_id": 2,
            "inizio": inizio,
            "fine": fine,
        },
    )
    assert created.status_code == 201

    customer_token = login(
        client, "cliente@example.test", "customer-test-password"
    )
    not_owned = client.post(
        f"/prenotazioni/{created.json()['id']}/annulla",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert not_owned.status_code == 404

    staff_attempt = client.post(
        f"/prenotazioni/{created.json()['id']}/annulla",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert staff_attempt.status_code == 403


def test_customer_can_read_price_forecasts_without_forecast_data(client: TestClient):
    customer_token = login(
        client, "cliente@example.test", "customer-test-password"
    )
    headers = {"Authorization": f"Bearer {customer_token}"}
    params = {
        "sede_id": 1,
        "veicolo_tipo": "ebike",
        "data_inizio": "2026-12-11T00:00:00",
        "data_fine": "2026-12-13T23:59:00",
    }

    missing = client.get(
        "/analytics/previsioni/miglior-prezzo",
        params=params,
        headers=headers,
    )
    assert missing.status_code == 200
    assert missing.json() is None

    admin_token = login(client, "admin@example.test", "admin-test-password")
    created = client.post(
        "/analytics/previsioni",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            **params,
            "prezzo_giornaliero_previsto": 35,
            "prezzo_settimanale_previsto": 210,
            "confidence_score": 0.95,
        },
    )
    assert created.status_code == 201

    forecast = client.get(
        "/analytics/previsioni/miglior-prezzo",
        params=params,
        headers=headers,
    )
    assert forecast.status_code == 200
    assert forecast.json()["prezzo_giornaliero_previsto"] == 35


def test_customer_cannot_access_dashboard_and_operator_is_sede_scoped(
    client: TestClient,
):
    customer_token = login(
        client, "cliente@example.test", "customer-test-password"
    )
    denied = client.get(
        "/dashboard/flotta?sede_id=1",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert denied.status_code == 403

    operator_token = login(
        client, "operatore@example.test", "operator-test-password"
    )
    dashboard = client.get(
        "/dashboard/flotta",
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert dashboard.status_code == 200
    assert dashboard.json()["sede_id"] == 1
    assert dashboard.json()["veicoli_totali"] == 2

    other_branch = client.get(
        "/dashboard/flotta?sede_id=2",
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert other_branch.status_code == 403


def test_sedi_endpoint_returns_only_own_sede_to_operator(client: TestClient):
    operator_token = login(
        client, "operatore@example.test", "operator-test-password"
    )
    sedi_operatore = client.get(
        "/dashboard/sedi",
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert sedi_operatore.status_code == 200
    assert [sede["id"] for sede in sedi_operatore.json()] == [1]

    ceo_token = login(client, "ceo@example.test", "ceo-test-password")
    sedi_ceo = client.get(
        "/dashboard/sedi",
        headers={"Authorization": f"Bearer {ceo_token}"},
    )
    assert sedi_ceo.status_code == 200
    assert [sede["id"] for sede in sedi_ceo.json()] == [1, 2]

    customer_token = login(
        client, "cliente@example.test", "customer-test-password"
    )
    negato = client.get(
        "/dashboard/sedi",
        headers={"Authorization": f"Bearer {customer_token}"},
    )
    assert negato.status_code == 403


def test_checkin_checkout_updates_vehicle_and_records_damage(client: TestClient):
    token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {token}"}
    inizio, fine = _periodo()
    booking = client.post(
        "/prenotazioni",
        headers=headers,
        json={
            "veicolo_id": 1,
            "cliente_id": 1,
            "inizio": inizio,
            "fine": fine,
        },
    )
    assert booking.status_code == 201
    booking_id = booking.json()["id"]

    checkin = client.post(
        f"/prenotazioni/{booking_id}/checkin",
        headers=headers,
        json={"km": 101, "carburante": 80},
    )
    assert checkin.status_code == 200
    assert checkin.json()["stato"] == "in_corso"

    duplicate_checkin = client.post(
        f"/prenotazioni/{booking_id}/checkin",
        headers=headers,
        json={"km": 101},
    )
    assert duplicate_checkin.status_code == 409

    checkout = client.post(
        f"/prenotazioni/{booking_id}/checkout",
        headers=headers,
        json={
            "km": 110,
            "carburante": 60,
            "danni_rilevati": True,
            "note": "Danno al paraurti",
        },
    )
    assert checkout.status_code == 200
    assert checkout.json()["stato"] == "conclusa"

    inspections = client.get(
        f"/prenotazioni/{booking_id}/ispezioni", headers=headers
    )
    assert inspections.status_code == 200
    assert {inspection["fase"] for inspection in inspections.json()} == {
        "ritiro",
        "riconsegna",
    }

    reports = client.get("/veicoli/1/segnalazioni", headers=headers)
    assert reports.status_code == 200
    assert reports.json()[0]["categoria"] == "danno"
    assert reports.json()[0]["cliente_id"] == 1

    vehicle = client.get("/veicoli/disponibili", params={
        "sede_id": 1,
        "da": inizio,
        "a": fine,
    })
    assert vehicle.status_code == 200
    assert all(item["id"] != 1 for item in vehicle.json())


def test_internal_communications_roles_and_sede_scope(client: TestClient):
    operator_token = login(
        client, "operatore@example.test", "operator-test-password"
    )
    operator_headers = {"Authorization": f"Bearer {operator_token}"}

    created = client.post(
        "/dashboard/comunicazioni",
        headers=operator_headers,
        json={"testo": "Nota operatore", "veicolo_id": 1},
    )
    assert created.status_code == 201
    assert created.json()["sede_id"] == 1

    denied = client.post(
        "/dashboard/comunicazioni",
        headers=operator_headers,
        json={"testo": "Veicolo di un'altra sede", "veicolo_id": 3},
    )
    assert denied.status_code == 403

    admin_token = login(client, "admin@example.test", "admin-test-password")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    other = client.post(
        "/dashboard/comunicazioni",
        headers=admin_headers,
        json={"testo": "Nota altra sede", "veicolo_id": 3},
    )
    assert other.status_code == 201

    unassigned = client.post(
        "/dashboard/comunicazioni",
        headers=admin_headers,
        json={"testo": "Nota non smistata"},
    )
    assert unassigned.status_code == 201
    assert unassigned.json()["sede_id"] is None

    operator_listing = client.get(
        "/dashboard/comunicazioni", headers=operator_headers
    )
    assert operator_listing.status_code == 200
    testi = {item["testo"] for item in operator_listing.json()}
    assert "Nota operatore" in testi
    assert "Nota non smistata" in testi
    assert "Nota altra sede" not in testi

    denied_patch = client.patch(
        f"/dashboard/comunicazioni/{other.json()['id']}/assegnazione",
        headers=operator_headers,
        params={"assegnato_a_id": 2},
    )
    assert denied_patch.status_code == 403

    taken = client.patch(
        f"/dashboard/comunicazioni/{created.json()['id']}/assegnazione",
        headers=operator_headers,
        params={"assegnato_a_id": 2},
    )
    assert taken.status_code == 200
    assert taken.json()["assegnato_a_id"] == 2

    ceo_token = login(client, "ceo@example.test", "ceo-test-password")
    ceo_headers = {"Authorization": f"Bearer {ceo_token}"}
    assert (
        client.get("/dashboard/comunicazioni", headers=ceo_headers).status_code == 200
    )
    assert (
        client.post(
            "/dashboard/comunicazioni",
            headers=ceo_headers,
            json={"testo": "Nota del CEO"},
        ).status_code
        == 403
    )


def test_fermi_endpoint_shows_maintenance_and_damaged_vehicles(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {admin_token}"}
    fermi = client.get("/dashboard/fermi?sede_id=1", headers=headers)
    assert fermi.status_code == 200
    assert isinstance(fermi.json(), list)


def test_operator_creation_endpoint(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {admin_token}"}

    response = client.post(
        "/admin/utenti",
        headers=headers,
        json={
            "email": "nuovo.operatore@example.test",
            "password": "password123",
            "ruolo": "operatore",
            "sede_id": 1,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["ruolo"] == "operatore"
    assert data["sede_id"] == 1

    # Test duplicate email
    duplicate = client.post(
        "/admin/utenti",
        headers=headers,
        json={
            "email": "nuovo.operatore@example.test",
            "password": "password123",
            "ruolo": "operatore",
            "sede_id": 1,
        },
    )
    assert duplicate.status_code == 409

    # Test update
    utente_id = data["id"]
    update = client.put(
        f"/admin/utenti/{utente_id}",
        headers=headers,
        json={
            "email": "aggiornato@example.test",
            "password": "nuovapassword",
            "ruolo": "operatore",
            "sede_id": 2,
        },
    )
    assert update.status_code == 200
    assert update.json()["email"] == "aggiornato@example.test"
    assert update.json()["sede_id"] == 2

    # Test delete
    delete = client.delete(f"/admin/utenti/{utente_id}", headers=headers)
    assert delete.status_code == 204

    # Verify deleted
    not_found = client.get("/admin/utenti", headers=headers)
    assert all(u["id"] != utente_id for u in not_found.json())


def test_maintenance_workflow(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Create maintenance
    manutenzione = client.post(
        "/veicoli/1/manutenzioni",
        headers=headers,
        json={"descrizione": "Tagliando", "stato": "programmata"},
    )
    assert manutenzione.status_code == 201
    assert manutenzione.json()["veicolo_id"] == 1

    # Vehicle should be in_manutenzione
    veicolo = client.get("/veicoli/disponibili", params={"sede_id": 1, "da": _periodo()[0], "a": _periodo()[1]})
    assert all(v["id"] != 1 for v in veicolo.json())


def test_transfer_workflow(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Create transfer
    trasferimento = client.post(
        "/veicoli/1/trasferimenti",
        headers=headers,
        json={"sede_destinazione_id": 2, "stato": "programmato"},
    )
    assert trasferimento.status_code == 201
    assert trasferimento.json()["veicolo_id"] == 1

    # Complete transfer
    transfer_id = trasferimento.json()["id"]
    completa = client.patch(
        f"/trasferimenti/{transfer_id}/stato",
        headers=headers,
        params={"stato": "completato"},
    )
    assert completa.status_code == 200
    assert completa.json()["stato"] == "completato"

    # Vehicle should now be at sede 2
    veicoli_sede2 = client.get("/dashboard/flotta?sede_id=2", headers=headers)
    assert any(v["id"] == 1 for v in veicoli_sede2.json()["veicoli"])


def test_noleggiato_e_prenotato_senza_rientro_futuro_sono_bloccati(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    customer_token = login(client, "cliente@example.test", "customer-test-password")
    customer_headers = {"Authorization": f"Bearer {customer_token}"}
    inizio, fine = _periodo()

    assert (
        client.patch(
            "/veicoli/1/stato", headers=admin_headers, json={"stato": "noleggiato"}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            "/veicoli/2/stato", headers=admin_headers, json={"stato": "prenotato"}
        ).status_code
        == 200
    )

    disponibili = client.get(
        "/veicoli/disponibili", params={"sede_id": 1, "da": inizio, "a": fine}
    )
    assert disponibili.status_code == 200
    assert disponibili.json() == []

    for veicolo_id in (1, 2):
        tentativo = client.post(
            "/prenotazioni",
            headers=customer_headers,
            json={"veicolo_id": veicolo_id, "inizio": inizio, "fine": fine},
        )
        assert tentativo.status_code == 409
        assert tentativo.json()["detail"] == "Veicolo non noleggiabile"


def test_noleggiato_con_rientro_futuro_certo_e_prenotabile_dopo_la_fine(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    customer_token = login(client, "cliente@example.test", "customer-test-password")
    customer_headers = {"Authorization": f"Bearer {customer_token}"}

    adesso = datetime.now().replace(microsecond=0)
    inizio_attuale = (adesso + timedelta(hours=2)).isoformat()
    fine_attuale = (adesso + timedelta(days=2)).isoformat()

    pren = client.post(
        "/prenotazioni",
        headers=admin_headers,
        json={
            "veicolo_id": 1,
            "cliente_id": 1,
            "inizio": inizio_attuale,
            "fine": fine_attuale,
        },
    )
    assert pren.status_code == 201
    assert (
        client.post(
            f"/prenotazioni/{pren.json()['id']}/checkin",
            headers=admin_headers,
            json={"km": 100},
        ).status_code
        == 200
    )

    # Durante il noleggio in_corso: non disponibile
    sovrapposto = client.get(
        "/veicoli/disponibili",
        params={
            "sede_id": 1,
            "da": (adesso + timedelta(days=1)).isoformat(),
            "a": (adesso + timedelta(days=3)).isoformat(),
        },
    )
    assert sovrapposto.status_code == 200
    assert all(v["id"] != 1 for v in sovrapposto.json())

    # Dopo la fine certa del noleggio in_corso: disponibile e prenotabile
    dopo_inizio = (adesso + timedelta(days=3)).isoformat()
    dopo_fine = (adesso + timedelta(days=4)).isoformat()
    futuro = client.get(
        "/veicoli/disponibili",
        params={"sede_id": 1, "da": dopo_inizio, "a": dopo_fine},
    )
    assert futuro.status_code == 200
    assert any(v["id"] == 1 for v in futuro.json())

    nuova = client.post(
        "/prenotazioni",
        headers=customer_headers,
        json={"veicolo_id": 1, "inizio": dopo_inizio, "fine": dopo_fine},
    )
    assert nuova.status_code == 201


def test_noleggio_in_corso_scaduto_blocca_fino_al_checkout(client: TestClient):
    from app.database import get_db
    from app.models import Prenotazione, Veicolo

    admin_token = login(client, "admin@example.test", "admin-test-password")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    customer_token = login(client, "cliente@example.test", "customer-test-password")
    customer_headers = {"Authorization": f"Bearer {customer_token}"}

    adesso = datetime.now().replace(microsecond=0)
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        veicolo = db.get(Veicolo, 1)
        veicolo.stato = "noleggiato"
        pren = Prenotazione(
            veicolo_id=1,
            cliente_id=1,
            sede_ritiro_id=1,
            sede_riconsegna_id=1,
            inizio=adesso - timedelta(days=5),
            fine=adesso - timedelta(days=2),
            stato="in_corso",
        )
        db.add(pren)
        db.commit()
        pren_id = pren.id
    finally:
        db_gen.close()

    inizio, fine = _periodo()
    bloccati = client.get(
        "/veicoli/disponibili", params={"sede_id": 1, "da": inizio, "a": fine}
    )
    assert bloccati.status_code == 200
    assert all(v["id"] != 1 for v in bloccati.json())

    rifiutata = client.post(
        "/prenotazioni",
        headers=customer_headers,
        json={"veicolo_id": 1, "inizio": inizio, "fine": fine},
    )
    assert rifiutata.status_code == 409
    assert rifiutata.json()["detail"] == "Veicolo non noleggiabile"

    # Dopo il check-out il veicolo torna disponibile
    checkout = client.post(
        f"/prenotazioni/{pren_id}/checkout",
        headers=admin_headers,
        json={"km": 120},
    )
    assert checkout.status_code == 200

    liberi = client.get(
        "/veicoli/disponibili", params={"sede_id": 1, "da": inizio, "a": fine}
    )
    assert liberi.status_code == 200
    assert any(v["id"] == 1 for v in liberi.json())


def test_prenotato_con_prenotazione_futura_segue_il_calendario(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    adesso = datetime.now().replace(microsecond=0)

    inizio_pren = (adesso + timedelta(days=2)).isoformat()
    fine_pren = (adesso + timedelta(days=3)).isoformat()
    assert (
        client.post(
            "/prenotazioni",
            headers=admin_headers,
            json={
                "veicolo_id": 1,
                "cliente_id": 1,
                "inizio": inizio_pren,
                "fine": fine_pren,
            },
        ).status_code
        == 201
    )
    assert (
        client.patch(
            "/veicoli/1/stato", headers=admin_headers, json={"stato": "prenotato"}
        ).status_code
        == 200
    )

    occupato = client.get(
        "/veicoli/disponibili",
        params={"sede_id": 1, "da": inizio_pren, "a": fine_pren},
    )
    assert all(v["id"] != 1 for v in occupato.json())

    libero = client.get(
        "/veicoli/disponibili",
        params={
            "sede_id": 1,
            "da": (adesso + timedelta(days=5)).isoformat(),
            "a": (adesso + timedelta(days=6)).isoformat(),
        },
    )
    assert any(v["id"] == 1 for v in libero.json())


def test_disponibili_valida_intervallo_e_giorni_extra_ceil_con_orari(client: TestClient):
    from app.database import get_db
    from app.models import Prenotazione

    customer_token = login(client, "cliente@example.test", "customer-test-password")
    headers = {"Authorization": f"Bearer {customer_token}"}

    invalido = client.get(
        "/veicoli/disponibili",
        params={
            "sede_id": 1,
            "da": "2026-12-20T18:00:00",
            "a": "2026-12-20T09:00:00",
        },
    )
    assert invalido.status_code == 422

    # 1 giorno e 9 ore (33h) -> 2 giorni a scatti di 24h -> 2 * 10€ = 20€
    created = client.post(
        "/prenotazioni",
        headers=headers,
        json={
            "veicolo_id": 1,
            "inizio": "2026-12-20T09:00:00",
            "fine": "2026-12-21T18:00:00",
            "km_illimitati": True,
        },
    )
    assert created.status_code == 201
    pren_id = created.json()["id"]

    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        pren = db.get(Prenotazione, pren_id)
        assert float(pren.extra_servizi_eur) == 20.0
    finally:
        db_gen.close()


def test_disponibili_restituisce_foto_tipologia_default_anche_se_null_in_db(
    client: TestClient,
):
    from app.database import get_db
    from app.models import Tariffa

    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        tariffa = db.query(Tariffa).filter(Tariffa.codice_tariffa == "UTI").first()
        assert tariffa is not None
        tariffa.foto_tipologia_url = None
        db.commit()
    finally:
        db_gen.close()

    resp = client.get(
        "/veicoli/disponibili",
        params={
            "sede_id": 1,
            "da": "2026-12-20T09:00:00",
            "a": "2026-12-21T18:00:00",
        },
    )
    assert resp.status_code == 200
    veicolo = next(v for v in resp.json() if v["id"] == 1)
    assert veicolo["foto_tipologia_url"] == "/foto-tipologie/utilitaria.webp"


def test_dashboard_prenotazioni_manutenzioni_trasferimenti_permessi_e_filtri(
    client: TestClient,
):
    cliente_headers = {
        "Authorization": f"Bearer {login(client, 'cliente@example.test', 'customer-test-password')}"
    }
    operatore_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }
    admin_headers = {
        "Authorization": f"Bearer {login(client, 'admin@example.test', 'admin-test-password')}"
    }
    ceo_headers = {
        "Authorization": f"Bearer {login(client, 'ceo@example.test', 'ceo-test-password')}"
    }

    endpoints = (
        "/dashboard/prenotazioni",
        "/dashboard/manutenzioni",
        "/dashboard/trasferimenti",
    )
    for ep in endpoints:
        assert client.get(ep, headers=cliente_headers).status_code == 403
        assert client.get(ep, headers=admin_headers).status_code == 403
        assert client.get(f"{ep}?sede_id=2", headers=operatore_headers).status_code == 403
        assert client.get(f"{ep}?sede_id=1&stato=stato_inesistente", headers=admin_headers).status_code == 422

    # Validazione fine < inizio in creazione manutenzione e trasferimento
    assert (
        client.post(
            "/veicoli/1/manutenzioni",
            headers=admin_headers,
            json={
                "descrizione": "Controllo freni",
                "inizio": "2026-12-22T10:00:00",
                "fine": "2026-12-21T10:00:00",
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/veicoli/1/trasferimenti",
            headers=admin_headers,
            json={
                "sede_destinazione_id": 2,
                "inizio": "2026-12-22T10:00:00",
                "fine": "2026-12-21T10:00:00",
            },
        ).status_code
        == 422
    )

    # Crea prenotazione, manutenzione e trasferimento nella sede 1
    inizio, fine = _periodo()
    pren = client.post(
        "/prenotazioni",
        headers=cliente_headers,
        json={"veicolo_id": 1, "inizio": inizio, "fine": fine},
    )
    assert pren.status_code == 201
    pren_id = pren.json()["id"]
    assert client.post(f"/prenotazioni/{pren_id}/annulla", headers=cliente_headers).status_code == 200

    manut = client.post(
        "/veicoli/1/manutenzioni",
        headers=admin_headers,
        json={"descrizione": "Cambio gomme", "stato": "programmata"},
    )
    assert manut.status_code == 201

    trasf = client.post(
        "/veicoli/2/trasferimenti",
        headers=admin_headers,
        json={"sede_destinazione_id": 2, "stato": "programmato", "note": "Picco weekend"},
    )
    assert trasf.status_code == 201

    # Admin con sede_id=1 vede prenotazione annullata (con filtro e senza), manutenzione e trasferimento
    pren_tutte = client.get("/dashboard/prenotazioni?sede_id=1", headers=admin_headers)
    assert pren_tutte.status_code == 200
    assert any(p["id"] == pren_id and p["veicolo"]["targa"] == "TEST001" for p in pren_tutte.json())

    pren_annullate = client.get("/dashboard/prenotazioni?sede_id=1&stato=annullata", headers=admin_headers)
    assert pren_annullate.status_code == 200
    assert [p["id"] for p in pren_annullate.json()] == [pren_id]

    manut_sede1 = client.get("/dashboard/manutenzioni?sede_id=1", headers=admin_headers)
    assert manut_sede1.status_code == 200
    assert len(manut_sede1.json()) == 1
    assert manut_sede1.json()[0]["descrizione"] == "Cambio gomme"
    assert manut_sede1.json()[0]["veicolo"]["targa"] == "TEST001"

    # Il trasferimento 1 -> 2 è visibile sia dalla sede di origine (1) che da quella di destinazione (2)
    trasf_sede1 = client.get("/dashboard/trasferimenti?sede_id=1", headers=admin_headers)
    trasf_sede2 = client.get("/dashboard/trasferimenti?sede_id=2", headers=admin_headers)
    assert trasf_sede1.status_code == 200 and len(trasf_sede1.json()) == 1
    assert trasf_sede2.status_code == 200 and len(trasf_sede2.json()) == 1
    assert trasf_sede2.json()[0]["veicolo"]["id"] == 2

    # Operatore vede automaticamente la propria sede, CEO vede globalmente senza sede_id
    assert len(client.get("/dashboard/manutenzioni", headers=operatore_headers).json()) == 1
    assert len(client.get("/dashboard/trasferimenti", headers=ceo_headers).json()) == 1
    assert any(p["id"] == pren_id for p in client.get("/dashboard/prenotazioni", headers=ceo_headers).json())


def test_classificazioni_pending_lookup_e_validazione(client: TestClient):
    admin_token = login(client, "admin@example.test", "admin-test-password")
    operatore_token = login(client, "operatore@example.test", "operator-test-password")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    operatore_headers = {"Authorization": f"Bearer {operatore_token}"}

    seg = client.post(
        "/veicoli/1/segnalazioni",
        headers=operatore_headers,
        json={"categoria": "danno", "testo": "Graffio paraurti anteriore"},
    )
    assert seg.status_code == 201
    seg_id = seg.json()["id"]

    created = client.post(
        "/analytics/classificazioni",
        headers=admin_headers,
        json={
            "segnalazione_id": seg_id,
            "categoria_prevista": "danno",
            "urgenza_prevista": "alta",
            "confidence_score": 0.91,
            "modello_utilizzato": "tfidf_logreg_v1",
            "features_estratte": {"categoria_dettagliata": "danno_carrozzeria"},
        },
    )
    assert created.status_code == 201
    assert created.json()["features_estratte"] == {"categoria_dettagliata": "danno_carrozzeria"}

    # /pending non viene intercettato da /{segnalazione_id}
    pending = client.get("/analytics/classificazioni/pending", headers=operatore_headers)
    assert pending.status_code == 200
    assert [c["segnalazione_id"] for c in pending.json()] == [seg_id]

    detail = client.get(f"/analytics/classificazioni/{seg_id}", headers=operatore_headers)
    assert detail.status_code == 200
    assert detail.json()["categoria_prevista"] == "danno"

    validated = client.patch(
        f"/analytics/classificazioni/{seg_id}/valida",
        headers=operatore_headers,
        json={"categoria_reale": "danno", "urgenza_reale": "media"},
    )
    assert validated.status_code == 200
    assert validated.json()["categoria_reale"] == "danno"
    assert validated.json()["urgenza_prevista"] == "media"
    assert client.get("/analytics/classificazioni/pending", headers=operatore_headers).json() == []


def test_proroga_prenotazione_cliente_conflitti_e_permessi(client: TestClient):
    from app.database import get_db
    from app.models import EmailDaInviare, Prenotazione, Tariffa

    cliente_headers = {
        "Authorization": f"Bearer {login(client, 'cliente@example.test', 'customer-test-password')}"
    }
    operatore_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }
    admin_headers = {
        "Authorization": f"Bearer {login(client, 'admin@example.test', 'admin-test-password')}"
    }
    ceo_headers = {
        "Authorization": f"Bearer {login(client, 'ceo@example.test', 'ceo-test-password')}"
    }

    # Registra un secondo cliente per verificare isolamento 404
    reg = client.post(
        "/auth/register",
        json={
            "nome": "Altro Cliente",
            "email": "altro.proroga@example.test",
            "password": "password1234",
            "tipo": "privato",
            "accetta_privacy": True,
        },
    )
    assert reg.status_code == 201
    altro_headers = {
        "Authorization": f"Bearer {login(client, 'altro.proroga@example.test', 'password1234')}"
    }

    # Imposta supplemento km_illimitati per verificare il ricalcolo
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        t = db.query(Tariffa).filter(Tariffa.codice_tariffa == "UTI").first()
        if t:
            t.supplemento_km_illimitati_giorno_eur = 10
            db.commit()
    finally:
        db_gen.close()

    # Prenotazione confermata di 2 giorni su veicolo 1 (sede 1)
    created = client.post(
        "/prenotazioni",
        headers=cliente_headers,
        json={
            "veicolo_id": 1,
            "inizio": "2027-02-10T09:00:00",
            "fine": "2027-02-12T09:00:00",
            "km_illimitati": True,
        },
    )
    assert created.status_code == 201
    pren_id = created.json()["id"]

    # Seconda prenotazione sullo stesso veicolo dal 15 al 17 febbraio
    seconda = client.post(
        "/prenotazioni",
        headers=altro_headers,
        json={
            "veicolo_id": 1,
            "inizio": "2027-02-15T09:00:00",
            "fine": "2027-02-17T09:00:00",
        },
    )
    assert seconda.status_code == 201

    # Nuova fine non successiva -> 422
    assert (
        client.post(
            f"/prenotazioni/{pren_id}/proroga",
            headers=cliente_headers,
            json={"nuova_fine": "2027-02-12T09:00:00"},
        ).status_code
        == 422
    )
    # Conflitto con la seconda prenotazione -> 409
    assert (
        client.post(
            f"/prenotazioni/{pren_id}/proroga",
            headers=cliente_headers,
            json={"nuova_fine": "2027-02-16T09:00:00"},
        ).status_code
        == 409
    )
    # Altro cliente -> 404 (non rivela l'esistenza)
    assert (
        client.post(
            f"/prenotazioni/{pren_id}/proroga",
            headers=altro_headers,
            json={"nuova_fine": "2027-02-14T09:00:00"},
        ).status_code
        == 404
    )
    # CEO -> 403 sola lettura
    assert (
        client.post(
            f"/prenotazioni/{pren_id}/proroga",
            headers=ceo_headers,
            json={"nuova_fine": "2027-02-14T09:00:00"},
        ).status_code
        == 403
    )

    # Proroga valida fino al 14 febbraio (+2 giorni -> 4 giorni * 10€ = 40€) + email accodata
    ok = client.post(
        f"/prenotazioni/{pren_id}/proroga",
        headers=cliente_headers,
        json={"nuova_fine": "2027-02-14T09:00:00"},
    )
    assert ok.status_code == 200
    assert ok.json()["fine"].startswith("2027-02-14T09:00:00")

    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        pren = db.get(Prenotazione, pren_id)
        assert float(pren.extra_servizi_eur) == 40.0
        email = (
            db.query(EmailDaInviare)
            .order_by(EmailDaInviare.id.desc())
            .first()
        )
        assert email is not None and "prorogata" in email.oggetto
    finally:
        db_gen.close()

    # Check-in -> in_corso: proroga ancora ammessa se libera, bloccata se c'è manutenzione pianificata
    assert (
        client.post(
            f"/prenotazioni/{pren_id}/checkin",
            headers=operatore_headers,
            json={"km": 120, "carburante": 90},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/veicoli/1/manutenzioni",
            headers=admin_headers,
            json={
                "descrizione": "Tagliando programmato",
                "stato": "programmata",
                "inizio": "2027-02-14T12:00:00",
                "fine": "2027-02-15T08:00:00",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/prenotazioni/{pren_id}/proroga",
            headers=cliente_headers,
            json={"nuova_fine": "2027-02-14T18:00:00"},
        ).status_code
        == 409
    )

    # Prenotazione annullata -> non prorogabile (409)
    terza = client.post(
        "/prenotazioni",
        headers=cliente_headers,
        json={
            "veicolo_id": 2,
            "inizio": "2027-03-01T09:00:00",
            "fine": "2027-03-02T09:00:00",
        },
    )
    assert terza.status_code == 201
    terza_id = terza.json()["id"]
    assert client.post(f"/prenotazioni/{terza_id}/annulla", headers=cliente_headers).status_code == 200
    assert (
        client.post(
            f"/prenotazioni/{terza_id}/proroga",
            headers=cliente_headers,
            json={"nuova_fine": "2027-03-04T09:00:00"},
        ).status_code
        == 409
    )


def test_dashboard_segnalazioni_ricerca_validazione_e_permessi(client: TestClient):
    cliente_headers = {
        "Authorization": f"Bearer {login(client, 'cliente@example.test', 'customer-test-password')}"
    }
    operatore_headers = {
        "Authorization": f"Bearer {login(client, 'operatore@example.test', 'operator-test-password')}"
    }
    admin_headers = {
        "Authorization": f"Bearer {login(client, 'admin@example.test', 'admin-test-password')}"
    }
    ceo_headers = {
        "Authorization": f"Bearer {login(client, 'ceo@example.test', 'ceo-test-password')}"
    }

    # Permessi base
    assert client.get("/dashboard/segnalazioni", headers=cliente_headers).status_code == 403
    assert client.get("/dashboard/segnalazioni", headers=admin_headers).status_code == 403
    assert client.get("/dashboard/segnalazioni?sede_id=2", headers=operatore_headers).status_code == 403

    # Crea segnalazione su sede 1 (veicolo 1) e su sede 2 (veicolo 3)
    s1 = client.post(
        "/veicoli/1/segnalazioni",
        headers=admin_headers,
        json={"categoria": "guasto", "testo": "Batteria scarica durante il tragitto"},
    )
    s2 = client.post(
        "/veicoli/3/segnalazioni",
        headers=admin_headers,
        json={"categoria": "danno", "testo": "Specchietto sinistro incrinato"},
    )
    assert s1.status_code == 201 and s2.status_code == 201
    s1_id, s2_id = s1.json()["id"], s2.json()["id"]

    # Aggiunge classificazioni ML per entrambe
    for sid, cat, urg, conf in ((s1_id, "guasto", "alta", 0.42), (s2_id, "danno", "media", 0.93)):
        r = client.post(
            "/analytics/classificazioni",
            headers=admin_headers,
            json={
                "segnalazione_id": sid,
                "categoria_prevista": cat,
                "urgenza_prevista": urg,
                "confidence_score": conf,
                "modello_utilizzato": "tfidf_logreg_v1",
                "features_estratte": {"sintesi": f"Sintesi {sid}"},
            },
        )
        assert r.status_code == 201

    # Operatore sede 1 vede solo s1 (sia in /dashboard/segnalazioni sia in /analytics/classificazioni/pending)
    op_list = client.get("/dashboard/segnalazioni", headers=operatore_headers)
    assert op_list.status_code == 200
    assert [r["id"] for r in op_list.json()] == [s1_id]
    assert op_list.json()[0]["classificazione"]["confidence_score"] == 0.42
    assert [c["segnalazione_id"] for c in client.get("/analytics/classificazioni/pending", headers=operatore_headers).json()] == [s1_id]

    # Operatore sede 1 non può validare la segnalazione di sede 2 -> 403
    assert (
        client.patch(
            f"/analytics/classificazioni/{s2_id}/valida",
            headers=operatore_headers,
            json={"categoria_reale": "danno"},
        ).status_code
        == 403
    )

    # Ricerca testuale ?q= e filtro solo_pending + vista globale CEO
    ricerca = client.get("/dashboard/segnalazioni?q=Batteria", headers=ceo_headers)
    assert ricerca.status_code == 200
    assert [r["id"] for r in ricerca.json()] == [s1_id]

    pending_ceo = client.get("/dashboard/segnalazioni?solo_pending=true", headers=ceo_headers)
    assert pending_ceo.status_code == 200
    assert [r["id"] for r in pending_ceo.json()] == [s1_id, s2_id]  # ordinate per confidence crescente

    # Validazione aggiorna anche categoria sulla segnalazione e la toglie da solo_pending
    val = client.patch(
        f"/analytics/classificazioni/{s1_id}/valida",
        headers=operatore_headers,
        json={"categoria_reale": "danno", "urgenza_reale": "media"},
    )
    assert val.status_code == 200
    assert client.get("/dashboard/segnalazioni?solo_pending=true", headers=operatore_headers).json() == []
    aggiornata = client.get("/dashboard/segnalazioni?categoria=danno", headers=operatore_headers).json()
    assert [r["id"] for r in aggiornata] == [s1_id]


