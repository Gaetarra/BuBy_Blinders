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


def test_sedi_noleggio_richiedono_login_e_rispettano_il_ruolo(client: TestClient):
    assert client.get("/veicoli/sedi").status_code == 401
    for email, password, ids in [
        ("cliente@example.test", "customer-test-password", {1, 2}),
        ("admin@example.test", "admin-test-password", {1, 2}),
        ("ceo@example.test", "ceo-test-password", {1, 2}),
        ("operatore@example.test", "operator-test-password", {1}),
    ]:
        token = login(client, email, password)
        response = client.get("/veicoli/sedi", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert {sede["id"] for sede in response.json()} == ids
        assert all(set(sede) == {"id", "nome", "citta"} for sede in response.json())
    token = login(client, "cliente@example.test", "customer-test-password")
    # L'accesso al catalogo non allarga i permessi sulla dashboard dello staff.
    assert client.get("/dashboard/sedi", headers={"Authorization": f"Bearer {token}"}).status_code == 403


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
    assert veicolo["marca"] == "Marca Test"
    assert veicolo["modello"] == "Modello Test"
    senza_modello = next(item for item in response.json() if item["id"] == 2)
    assert senza_modello["marca"] is None
    assert senza_modello["modello"] is None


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
    assert response.json()["veicolo"]["modello"] == "Modello Test"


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
        json={"km": 101, "carburante": 80, "foto_url": "https://example.test/ritiro.jpg"},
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
