"""MFA TOTP per operatori/admin/CEO (backlog §9.7).

Copre: setup+enable con codice TOTP reale, login a due fattori con challenge
one-shot, recovery code monouso, disattivazione con password, divieto per i
clienti e finestra di tolleranza del TOTP.
"""

from fastapi.testclient import TestClient

from app.services import mfa as mfa_service
from tests.conftest import login

OPERATORE = ("operatore@example.test", "operator-test-password")


def _attiva_mfa(client: TestClient, token: str) -> tuple[dict, dict]:
    headers = {"Authorization": f"Bearer {token}"}
    setup = client.post("/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200, setup.text
    enable = client.post(
        "/auth/mfa/enable",
        headers=headers,
        json={"code": mfa_service.codice_attuale(setup.json()["secret"])},
    )
    assert enable.status_code == 200, enable.text
    return setup.json(), enable.json()


def _challenge(client: TestClient) -> str:
    risposta = client.post(
        "/auth/login", data={"username": OPERATORE[0], "password": OPERATORE[1]}
    )
    corpo = risposta.json()
    assert corpo.get("mfa_required") is True
    return corpo["challenge"]


def test_setup_enable_e_login_a_due_fattori(client: TestClient):
    token = login(client, *OPERATORE)
    setup, enable = _attiva_mfa(client, token)
    assert setup["otpauth_uri"].startswith("otpauth://totp/")
    assert setup["secret"]
    assert len(enable["recovery_codes"]) == 8

    challenge = _challenge(client)
    # codice sbagliato rifiutato e challenge consumata (one-shot)
    errata = client.post(
        "/auth/login/mfa", json={"challenge": challenge, "code": "000000"}
    )
    assert errata.status_code == 401
    riutilizzata = client.post(
        "/auth/login/mfa",
        json={"challenge": challenge, "code": mfa_service.codice_attuale(setup["secret"])},
    )
    assert riutilizzata.status_code == 401

    # nuova challenge + codice corretto → token
    ok = client.post(
        "/auth/login/mfa",
        json={"challenge": _challenge(client), "code": mfa_service.codice_attuale(setup["secret"])},
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"] and ok.json()["refresh_token"]


def test_recovery_code_monouso(client: TestClient):
    token = login(client, *OPERATORE)
    _setup, enable = _attiva_mfa(client, token)
    recovery = enable["recovery_codes"][0]

    ok = client.post(
        "/auth/login/mfa", json={"challenge": _challenge(client), "code": recovery}
    )
    assert ok.status_code == 200

    riusato = client.post(
        "/auth/login/mfa", json={"challenge": _challenge(client), "code": recovery}
    )
    assert riusato.status_code == 401


def test_disattivazione_richiende_password_corretta(client: TestClient):
    token = login(client, *OPERATORE)
    _attiva_mfa(client, token)
    headers = {"Authorization": f"Bearer {token}"}

    sbagliata = client.post("/auth/mfa/disable", headers=headers, json={"password": "sbagliata"})
    assert sbagliata.status_code == 401

    assert client.post("/auth/mfa/disable", headers=headers, json={"password": OPERATORE[1]}).status_code == 204

    # dopo la disattivazione il login torna a un solo fattore
    risposta = client.post("/auth/login", data={"username": OPERATORE[0], "password": OPERATORE[1]})
    assert "access_token" in risposta.json()
    assert risposta.json().get("mfa_required") is not True


def test_clienti_non_possono_attivare_mfa(client: TestClient):
    token = login(client, "cliente@example.test", "customer-test-password")
    risposta = client.post(
        "/auth/mfa/setup", headers={"Authorization": f"Bearer {token}"}
    )
    assert risposta.status_code == 403


def test_finestra_di_tolleranza_del_totp():
    secret = mfa_service.nuovo_secret()
    t0 = 1_800_000_000
    code = mfa_service.codice_attuale(secret, t0)
    assert mfa_service.codice_valido(secret, code, t0)
    assert mfa_service.codice_valido(secret, code, t0 + 29)
    assert mfa_service.codice_valido(secret, code, t0 + 30)  # finestra +1 step
    altro = mfa_service.codice_attuale(secret, t0 + 90)
    if altro != code:  # collisione a 1e-6: non fallire il test per sfortuna
        assert not mfa_service.codice_valido(secret, code, t0 + 90)
    assert not mfa_service.codice_valido(secret, "123456", t0) or mfa_service.codice_attuale(secret, t0) == "123456"