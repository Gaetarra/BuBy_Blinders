"""TOTP (RFC 6238) e recovery code monouso per MFA (backlog §9.7).

Implementato con la stdlib per non aggiungere dipendenze: HMAC-SHA1, 6 cifre,
step 30 secondi, tolleranza ±1 step per lo sfasamento degli orologi. Il
segreto TOTP viaggia cifrato nel DB (``StringaCifrata``) ed è incluso in
``rotate_keys.CAMPI_CIFRATI``; i recovery code sono memorizzati solo come
hash bcrypt e ogni codice si usa una sola volta.
"""

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time

PASSI = 30
CIFRE = 6
FINISTRA = 1  # ±1 step (30 s) di tolleranza per clock skew
RECOVERY_DEFAULT = 8


def nuovo_secret() -> str:
    """Segreto Base32 (20 byte casuali), senza padding."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def otpauth_uri(secret: str, etichetta: str) -> str:
    """URI otpauth:// per le app authenticator (QR a cura del client)."""
    from urllib.parse import quote

    return (
        f"otpauth://totp/{quote(f'Buby Rent {etichetta}')}"
        f"?secret={secret}&issuer=Buby-Rent&algorithm=SHA1&digits={CIFRE}&period={PASSI}"
    )


def _codice(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    tronco = (
        ((digest[offset] & 0x7F) << 24)
        | ((digest[offset + 1] & 0xFF) << 16)
        | ((digest[offset + 2] & 0xFF) << 8)
        | (digest[offset + 3] & 0xFF)
    )
    return str(tronco % 10**CIFRE).zfill(CIFRE)


def codice_attuale(secret: str, adesso: float | None = None) -> str:
    """Codice TOTP valido nell'istante corrente (test e diagnostica)."""
    istante = adesso if adesso is not None else time.time()
    return _codice(secret, int(istante // PASSI))


def codice_valido(secret: str, codice: str, adesso: float | None = None) -> bool:
    """True se il codice è valido nella finestra corrente ± FINISTRA step."""
    istante = adesso if adesso is not None else time.time()
    corrente = int(istante // PASSI)
    pulito = (codice or "").strip().replace(" ", "")
    return any(
        hmac.compare_digest(_codice(secret, corrente + delta), pulito)
        for delta in range(-FINISTRA, FINISTRA + 1)
    )


def nuovi_recovery_codici(quanti: int = RECOVERY_DEFAULT) -> tuple[list[str], list[str]]:
    """Restituisce (codici in chiaro, hash bcrypt): in chiaro vanno mostrati una volta."""
    from ..security import hash_password

    codici = [f"{secrets.token_hex(4)}-{secrets.token_hex(4)}" for _ in range(quanti)]
    return codici, [hash_password(c) for c in codici]


def verifica_recovery(mfa_recovery_json: str | None, codice: str) -> tuple[bool, str | None]:
    """Verifica un recovery code; se valido lo consuma e restituisce il JSON aggiornato."""
    from ..security import verify_password

    if not mfa_recovery_json:
        return False, None
    try:
        hashes = json.loads(mfa_recovery_json)
    except ValueError:
        return False, None
    if not isinstance(hashes, list):
        return False, None
    pulito = (codice or "").strip()
    for posizione, hash_ in enumerate(hashes):
        if verify_password(pulito, hash_):
            hashes.pop(posizione)
            return True, json.dumps(hashes)
    return False, mfa_recovery_json