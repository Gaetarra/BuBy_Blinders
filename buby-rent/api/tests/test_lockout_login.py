"""Blocco provvisorio dopo tentativi di login falliti (backlog §9.7).

Il contatore vive in Redis (chiave con blind index, TTL 15 minuti): dopo
LIMITE_TENTATIVI_LOGIN errori il login risponde 423 anche con password
corretta; un accesso riuscito azzera il contatore.
"""

import asyncio

import app.security as security_module
from app.crypto import blind_index
from app.routers.auth import LIMITE_TENTATIVI_LOGIN, _chiave_login

CREDENZIALI_CORRETTE = {
    "username": "operatore@example.test",
    "password": "operator-test-password",
}
CREDENZIALI_SBAGLIATE = {
    "username": "operatore@example.test",
    "password": "sbagliata",
}


async def _rimuovi_chiave(username: str) -> None:
    redis = await security_module.get_redis()
    await redis.delete(_chiave_login(username))


async def _valore_chiave(username: str):
    redis = await security_module.get_redis()
    return await redis.get(_chiave_login(username))


def test_blocco_dopo_il_limite_di_tentativi(client):
    for _ in range(LIMITE_TENTATIVI_LOGIN):
        assert client.post("/auth/login", data=CREDENZIALI_SBAGLIATE).status_code == 401

    bloccato = client.post("/auth/login", data=CREDENZIALI_CORRETTE)
    assert bloccato.status_code == 423
    assert "roppi tentativi" in bloccato.json()["detail"].lower()

    # alla scadenza del TTL (simulata qui rimuovendo la chiave) il login riparte
    asyncio.run(_rimuovi_chiave(CREDENZIALI_CORRETTE["username"]))
    assert client.post("/auth/login", data=CREDENZIALI_CORRETTE).status_code == 200


def test_accesso_corretto_azzera_il_contatore(client):
    for _ in range(LIMITE_TENTATIVI_LOGIN - 2):
        assert client.post("/auth/login", data=CREDENZIALI_SBAGLIATE).status_code == 401

    assert client.post("/auth/login", data=CREDENZIALI_CORRETTE).status_code == 200
    assert asyncio.run(_valore_chiave(CREDENZIALI_CORRETTE["username"])) is None

    # ricomincia da zero: restano 2 tentativi liberi prima del blocco
    for _ in range(LIMITE_TENTATIVI_LOGIN - 2):
        assert client.post("/auth/login", data=CREDENZIALI_SBAGLIATE).status_code == 401
    assert client.post("/auth/login", data=CREDENZIALI_CORRETTE).status_code == 200


def test_la_chiave_non_contiene_l_email_in_chiaro(client):
    client.post("/auth/login", data=CREDENZIALI_SBAGLIATE)

    async def _chiavi() -> list:
        redis = await security_module.get_redis()
        return await redis.keys("buby:login_fail:*")

    chiavi = asyncio.run(_chiavi())
    assert len(chiavi) == 1
    assert CREDENZIALI_SBAGLIATE["username"] not in chiavi[0]
    assert blind_index(CREDENZIALI_SBAGLIATE["username"]) in chiavi[0]