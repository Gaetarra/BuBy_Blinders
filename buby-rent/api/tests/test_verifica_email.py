"""Verifica email alla registrazione (backlog §9.6).

Il token vive in Redis (chiave ``buby:verify:<token>``, TTL 24h) e viaggia
nel link della mail in coda. Qui il token si legge dal Redis finto del
fixture: niente email reali, niente log con dati personali.
"""

import asyncio

import app.security as security_module
from fastapi.testclient import TestClient

PREFIX = "buby:verify:"


async def _chiavi() -> list[str]:
    redis = await security_module.get_redis()
    return sorted(await redis.keys(f"{PREFIX}*"))


async def _token_corrente() -> str:
    chiavi = await _chiavi()
    assert chiavi, "nessun token di verifica in Redis"
    return chiavi[-1][len(PREFIX):]


def test_registrazione_manda_link_e_verifica_one_shot(client: TestClient):
    registrazione = client.post(
        "/auth/register",
        json={
            "nome": "Cliente Verifica",
            "email": "verifica@example.test",
            "password": "password123",
            "tipo": "privato",
            "accetta_privacy": True,
        },
    )
    assert registrazione.status_code == 201
    assert "email_verificata" in registrazione.json()
    assert registrazione.json()["email_verificata"] is False

    token = asyncio.run(_token_corrente())
    assert len(token) >= 16

    # la risposta di registrazione non espone mai il token
    assert token not in registrazione.text

    verifica = client.post("/auth/verifica-email", json={"token": token})
    assert verifica.status_code == 204

    token_login = client.post(
        "/auth/login",
        data={"username": "verifica@example.test", "password": "password123"},
    ).json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token_login}"})
    assert me.json()["email_verificata"] is True

    # one-shot: il secondo uso dello stesso token fallisce
    assert client.post("/auth/verifica-email", json={"token": token}).status_code == 404


def test_link_html_dalla_mail(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "nome": "Cliente Link",
            "email": "link@example.test",
            "password": "password123",
            "tipo": "privato",
            "accetta_privacy": True,
        },
    )
    token = asyncio.run(_token_corrente())
    risposta = client.get(f"/auth/verifica-email/{token}")
    assert risposta.status_code == 200
    assert "Email verificata" in risposta.text
    # il link è monouso anche in forma GET
    assert client.get(f"/auth/verifica-email/{token}").status_code == 404


def test_resend_genera_un_token_nuovo(client: TestClient):
    client.post(
        "/auth/register",
        json={
            "nome": "Cliente Resend",
            "email": "resend@example.test",
            "password": "password123",
            "tipo": "privato",
            "accetta_privacy": True,
        },
    )
    prima = set(asyncio.run(_chiavi()))
    token_login = client.post(
        "/auth/login",
        data={"username": "resend@example.test", "password": "password123"},
    ).json()["access_token"]

    resend = client.post(
        "/auth/resend-verification",
        headers={"Authorization": f"Bearer {token_login}"},
    )
    assert resend.status_code == 204
    dopo = set(asyncio.run(_chiavi()))
    nuovi = dopo - prima
    assert len(nuovi) == 1
    secondo = nuovi.pop()[len(PREFIX):]
    assert secondo != prima.pop()[len(PREFIX):]

    # il vecchio token è ancora valido fino alla scadenza (non revocato dal resend)
    assert client.post("/auth/verifica-email", json={"token": secondo}).status_code == 204


def test_token_non_valido(client: TestClient):
    assert client.post("/auth/verifica-email", json={"token": "x" * 32}).status_code == 404
    assert client.get("/auth/verifica-email/invalido").status_code == 404


def test_link_della_mail_usa_public_url(client, monkeypatch):
    from app.config import settings
    from app.routers import auth as auth_router

    monkeypatch.setattr(settings, "public_url", "https://api.buby.example")
    catturate: dict = {}

    def fake_accoda(db, *, destinatario, oggetto, corpo):
        catturate.update(destinatario=destinatario, oggetto=oggetto, corpo=corpo)
        return None

    monkeypatch.setattr(auth_router, "accoda_email", fake_accoda)

    risposta = client.post(
        "/auth/register",
        json={
            "nome": "Cliente PublicUrl",
            "email": "publicurl@example.test",
            "password": "password123",
            "tipo": "privato",
            "accetta_privacy": True,
        },
    )
    assert risposta.status_code == 201
    assert catturate["destinatario"] == "publicurl@example.test"
    assert catturate["corpo"].count("https://api.buby.example/auth/verifica-email/") == 1
    # il corpo della mail contiene solo il link: nessun altro dato personale
    assert "publicurl@example.test" not in catturate["corpo"]