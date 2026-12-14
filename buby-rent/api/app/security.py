from datetime import datetime, timedelta, timezone
import secrets

import bcrypt
import jwt
import redis.asyncio as redis

from .config import settings


_redis: redis.Redis | None = None


async def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.redis_url, encoding="utf-8", decode_responses=True)
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None


def _bytes(password: str) -> bytes:
    return password.encode("utf-8")[:72]  # limite di bcrypt


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bytes(password), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_bytes(password), password_hash.encode())
    except ValueError:
        return False


def crea_token(utente_id: int, ruolo: str) -> str:
    adesso = datetime.now(timezone.utc)
    jti = secrets.token_urlsafe(16)
    payload = {
        "sub": str(utente_id),
        "ruolo": ruolo,
        "iat": adesso,
        "exp": adesso + timedelta(minutes=settings.access_token_minutes),
        "jti": jti,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def leggi_token(token: str) -> dict:
    """Solleva jwt.PyJWTError se il token e scaduto, alterato o malformato."""
    return jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub"]},
    )


# --- Refresh token in Redis ---

REFRESH_TOKEN_PREFIX = "refresh:"
BLACKLIST_PREFIX = "blacklist:"
REFRESH_TOKEN_TTL_DAYS = 30  # durata refresh token


def _refresh_key(utente_id: int, token: str) -> str:
    return f"{REFRESH_TOKEN_PREFIX}{utente_id}:{token}"


def _blacklist_key(jti: str) -> str:
    return f"{BLACKLIST_PREFIX}{jti}"


async def salva_refresh_token(utente_id: int, token: str) -> None:
    """Salva il refresh token in Redis con TTL."""
    r = await get_redis()
    await r.set(_refresh_key(utente_id, token), "", ex=REFRESH_TOKEN_TTL_DAYS * 86400)


async def verifica_refresh_token(utente_id: int, token: str) -> bool:
    """Verifica se il refresh token esiste in Redis."""
    r = await get_redis()
    return await r.exists(_refresh_key(utente_id, token)) == 1


async def revoca_refresh_token(utente_id: int, token: str) -> None:
    """Revoca (elimina) un refresh token specifico."""
    r = await get_redis()
    await r.delete(_refresh_key(utente_id, token))


async def revoca_tutti_refresh_token(utente_id: int) -> None:
    """Revoca tutti i refresh token di un utente (es. cambio password)."""
    r = await get_redis()
    keys = await r.keys(f"{REFRESH_TOKEN_PREFIX}{utente_id}:*")
    if keys:
        await r.delete(*keys)


async def aggiungi_blacklist(jti: str, ttl_seconds: int) -> None:
    """Aggiunge un access token alla blacklist (logout, revoca)."""
    r = await get_redis()
    await r.set(_blacklist_key(jti), "", ex=ttl_seconds)


async def in_blacklist(jti: str) -> bool:
    """Verifica se un access token è nella blacklist."""
    r = await get_redis()
    return await r.exists(_blacklist_key(jti)) == 1


async def genera_refresh_token() -> str:
    """Genera un refresh token opaco (32 byte, 43 caratteri URL-safe)."""
    return secrets.token_urlsafe(32)


HASH_FINTO = hash_password("password-finta")  # per tempi di risposta simili nel login
